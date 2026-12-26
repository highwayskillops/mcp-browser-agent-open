"""Mutate one invariant at a time in normalized Compose data."""
import unittest

from scripts.check_runtime_config import check


def example():
    def service(network):
        return {
            "user": "10001:10001",
            "cap_drop": ["ALL"],
            "security_opt": ["no-new-privileges:true"],
            "networks": {network: None},
            "healthcheck": {"test": ["CMD", "healthcheck"]},
        }

    browser = service("default")
    browser["security_opt"].append("seccomp=./runtime/chromium-seccomp.json")
    browser["volumes"] = [
        {"type": "volume", "source": "personal", "target": "/data/profile"},
        {"type": "volume", "source": "rfb", "target": "/data/rfb"},
    ]
    viewer = service("gateway")
    viewer["volumes"] = [
        {"type": "volume", "source": "viewer_auth", "target": "/data/auth"},
        {"type": "volume", "source": "rfb", "target": "/data/rfb", "read_only": True},
    ]
    viewer["ports"] = [{"host_ip": "127.0.0.1", "target": 6080,
                        "published": "6080", "protocol": "tcp"}]
    return {
        "services": {"browser": browser, "viewer": viewer},
        "volumes": {key: {"name": "test_" + key} for key in ("personal", "viewer_auth", "rfb")},
        "networks": {key: {"name": "test_" + key} for key in ("default", "gateway")},
    }


class RuntimeConfigTests(unittest.TestCase):
    def test_valid_example(self):
        config = example()
        self.assertEqual(check(config), [])
        config["services"]["viewer"]["ports"][0]["published"] = "16080"
        self.assertEqual(check(config), [])
        del config["services"]["browser"]["networks"]
        self.assertEqual(check(config), [])

    def test_missing_service(self):
        for name in ("browser", "viewer"):
            with self.subTest(name=name):
                config = example()
                del config["services"][name]
                self.assertIn(f"Missing {name} service", check(config))

    def test_service_protections(self):
        for name in ("browser", "viewer"):
            for field, value, reason in (
                ("user", "0:1000", "non-root numeric UID:GID required"),
                ("user", "1000:0", "non-root numeric UID:GID required"),
                ("user", "user:group", "non-root numeric UID:GID required"),
                ("privileged", True, "privileged mode forbidden"),
                ("network_mode", "host", "network_mode forbidden"),
                ("pid", "host", "host PID forbidden"),
                ("ipc", "host", "host IPC forbidden"),
                ("cap_add", ["SYS_ADMIN"], "cap_add forbidden"),
                ("cap_drop", [], "cap_drop ALL required"),
                ("healthcheck", None, "enabled healthcheck required"),
                ("healthcheck", {"test": ["NONE"]}, "enabled healthcheck required"),
                ("healthcheck", {"test": ["CMD"]}, "enabled healthcheck required"),
                ("healthcheck", {"test": ["CMD", "true"], "disable": True},
                 "enabled healthcheck required"),
            ):
                with self.subTest(name=name, field=field, value=value):
                    config = example()
                    service = config["services"][name]
                    if value is None:
                        del service[field]
                    else:
                        service[field] = value
                    self.assertIn(f"{name}: {reason}", check(config))

    def test_no_new_privileges(self):
        for name in ("browser", "viewer"):
            for options in ([], ["no-new-privileges:false"],
                            ["no-new-privileges:true", "no-new-privileges=false"]):
                with self.subTest(name=name, options=options):
                    config = example()
                    config["services"][name]["security_opt"][:1] = options
                    self.assertIn(f"{name}: no-new-privileges required", check(config))

    def test_required_mounts(self):
        for name, index, target in (("browser", 0, "/data/profile"), ("viewer", 0, "/data/auth"),
                                    ("browser", 1, "/data/rfb"), ("viewer", 1, "/data/rfb")):
            for change in ("missing", "access", "wrong source", "duplicate", "undeclared"):
                with self.subTest(name=name, target=target, change=change):
                    config = example()
                    mounts = config["services"][name]["volumes"]
                    mount = mounts[index]
                    if change == "missing":
                        mounts.pop(index)
                    elif change == "access":
                        mount["read_only"] = not mount.get("read_only", False)
                    elif change == "wrong source":
                        config["volumes"]["other"] = {}
                        mount["source"] = "other"
                    elif change == "duplicate":
                        mounts.append(mount.copy())
                    else:
                        del config["volumes"][mount["source"]]
                    self.assertIn(f"{name}: invalid mount at {target}", check(config))

    def test_private_sources_cannot_be_remounted(self):
        for source, name in (("personal", "viewer"), ("viewer_auth", "browser"),
                             ("personal", "browser"), ("rfb", "viewer"),
                             ("personal", "other"), ("viewer_auth", "other"), ("rfb", "other")):
            with self.subTest(source=source, name=name):
                config = example()
                service = config["services"].setdefault(name, {"volumes": []})
                service["volumes"].append({"type": "volume", "source": source,
                                           "target": "/extra", "read_only": True})
                self.assertIn(f"Unauthorized use of {source} volume", check(config))

    def test_volume_alias(self):
        config = example()
        config["volumes"]["viewer_auth"]["name"] = "test_personal"
        self.assertIn("Protected volumes must be distinct", check(config))
        config = example()
        config["volumes"]["alias"] = {"name": "test_personal"}
        config["services"]["viewer"]["volumes"].append(
            {"type": "volume", "source": "alias", "target": "/extra"})
        self.assertIn("Unauthorized use of personal volume", check(config))

    def test_rejects_bind_mount_in_any_service(self):
        for mount in ({"type": "bind", "source": "/tmp", "target": "/extra"}, "/tmp:/extra"):
            with self.subTest(mount=mount):
                config = example()
                config["services"]["other"] = {"volumes": [mount]}
                self.assertIn("Bind or unnormalized mount forbidden", check(config))

    def test_reserved_paths_and_indirect_mounts(self):
        config = example()
        config["services"]["viewer"]["volumes"].append(
            {"type": "volume", "source": "extra", "target": "/data/profile"})
        self.assertIn("Reserved volume path on wrong service", check(config))
        config = example()
        config["services"]["viewer"]["volumes_from"] = ["browser"]
        self.assertIn("Inherited mounts forbidden", check(config))
        config = example()
        config["volumes"]["personal"]["driver_opts"] = {"type": "none", "o": "bind,rw"}
        self.assertIn("Bind or unnormalized mount forbidden", check(config))

    def test_network_separation(self):
        for change in ("implicit", "same", "also default", "alias"):
            with self.subTest(change=change):
                config = example()
                viewer = config["services"]["viewer"]
                if change == "implicit":
                    del viewer["networks"]
                elif change == "same":
                    viewer["networks"] = {"default": None}
                elif change == "also default":
                    viewer["networks"]["default"] = None
                else:
                    config["networks"]["gateway"]["name"] = "test_default"
                self.assertIn("Browser and viewer networks must be separate", check(config))

    def test_only_viewer_publishes_one_port(self):
        for name in ("browser", "other"):
            config = example()
            services = config["services"]
            services.setdefault(name, {})["ports"] = services["viewer"]["ports"].copy()
            self.assertIn("Only viewer may publish ports", check(config))
        for count in (0, 2):
            config = example()
            config["services"]["viewer"]["ports"] *= count
            self.assertIn("viewer: exactly one published port required", check(config))

    def test_port_mapping(self):
        for field, value in (("protocol", "udp"), ("host_ip", "0.0.0.0"),
                             ("host_ip", "::1"), ("host_ip", None), ("target", 5900),
                             ("target", 6001), ("target", 9222), ("published", "0"),
                             ("published", "65536"), ("published", "6080-6090"),
                             ("published", None)):
            with self.subTest(field=field, value=value):
                config = example()
                config["services"]["viewer"]["ports"][0][field] = value
                self.assertIn("viewer: expected TCP 127.0.0.1:<port> to 6080", check(config))
        config = example()
        config["services"]["viewer"]["ports"] = ["6080:6080"]
        self.assertIn("viewer: expected TCP 127.0.0.1:<port> to 6080", check(config))

    def test_project_seccomp_required(self):
        for policy in ([], ["seccomp=unconfined"], ["seccomp=/tmp/chromium-seccomp.json"],
                       ["seccomp=./runtime/chromium-seccomp.json", "seccomp=unconfined"]):
            with self.subTest(policy=policy):
                config = example()
                config["services"]["browser"]["security_opt"][1:] = policy
                self.assertIn("browser: project seccomp profile required", check(config))

    def test_diagnostics_do_not_echo_input(self):
        config = example()
        config["services"]["synthetic-canary"] = {"volumes": ["invalid"]}
        errors = check(config)
        self.assertTrue(errors)
        self.assertNotIn("synthetic-canary", str(errors))
