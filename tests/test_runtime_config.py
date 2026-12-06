"""Unit tests for the proposed runtime preflight contract."""
import copy
import unittest

from scripts.check_runtime_config import check


def example():
    return {
        "volumes": {"profile": {}},
        "services": {
            "browser": {
                "user": "1000:1000",
                "cap_drop": ["ALL"],
                "security_opt": ["no-new-privileges:true"],
                "volumes": [{
                    "type": "volume", "source": "profile",
                    "target": "/data/profile",
                }],
                "ports": [{"host_ip": "127.0.0.1", "target": 6080}],
                "healthcheck": {"test": ["CMD", "healthcheck"]},
            }
        },
    }


class RuntimeConfigTests(unittest.TestCase):
    def test_valid_example(self):
        self.assertEqual(check(example()), [])

    def test_missing_service(self):
        self.assertEqual(check({}), ["Missing browser service"])

    def test_rejects_unsafe_browser_options(self):
        cases = [
            {"user": "0:1000"},
            {"user": "1000:0"},
            {"privileged": True},
            {"network_mode": "host"},
            {"pid": "host"},
            {"ipc": "host"},
            {"cap_add": ["SYS_ADMIN"]},
            {"cap_drop": []},
            {"security_opt": []},
            {"security_opt": ["no-new-privileges:false"]},
            {"security_opt": ["no-new-privileges:true", "no-new-privileges=false"]},
            {"healthcheck": {"test": ["NONE"]}},
            {"healthcheck": {"disable": True, "test": ["CMD", "true"]}},
        ]
        for changes in cases:
            with self.subTest(changes=changes):
                config = example()
                config["services"]["browser"].update(changes)
                self.assertTrue(check(config))

    def test_rejects_missing_or_read_only_profile(self):
        for mutation in ("missing", "read_only", "undeclared"):
            with self.subTest(mutation=mutation):
                config = example()
                browser = config["services"]["browser"]
                if mutation == "missing":
                    browser["volumes"] = []
                elif mutation == "read_only":
                    browser["volumes"][0]["read_only"] = True
                else:
                    config["volumes"] = {}
                self.assertTrue(check(config))

    def test_rejects_public_and_raw_ports(self):
        for port in [
            {"host_ip": "0.0.0.0", "target": 6080},
            {"target": 6080},
            {"host_ip": "127.0.0.1", "target": 9222},
            {"host_ip": "127.0.0.1", "target": 5900},
            "6080:6080",
        ]:
            with self.subTest(port=port):
                config = example()
                config["services"]["browser"]["ports"] = [port]
                self.assertTrue(check(config))

    def test_rejects_bind_mount_in_any_service(self):
        config = copy.deepcopy(example())
        config["services"]["other"] = {"volumes": [
            {"type": "bind", "source": "/var/run/docker.sock",
             "target": "/var/run/docker.sock"},
        ]}
        self.assertTrue(check(config))
