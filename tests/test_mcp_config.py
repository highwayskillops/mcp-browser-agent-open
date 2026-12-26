import json
from pathlib import Path
import subprocess
import unittest

from scripts.check_mcp_config import ROOT, check


def example():
    return {"services": {"mcp": {
        "build": {"context": str(ROOT / "mcp"), "dockerfile": "Dockerfile"},
        "command": None, "entrypoint": None, "init": True, "read_only": True,
        "cap_drop": ["ALL"], "network_mode": "none", "user": "12001:12001",
        "mem_limit": "1073741824", "pids_limit": 192, "shm_size": "268435456",
        "security_opt": ["no-new-privileges:true", "seccomp=./runtime/chromium-seccomp.json"],
        "tmpfs": ["/tmp:rw,nosuid,nodev,noexec,size=256m,mode=1777"],
        "ulimits": {"core": {}},
    }}}


class FixtureConfigTests(unittest.TestCase):
    def test_disconnected(self):
        self.assertEqual(check(example()), [])
        for change in (
            {"network_mode": "host"}, {"networks": {"gateway": None}},
            {"ports": [{"target": 9443, "published": "9443"}]},
            {"expose": ["9222"]}, {"pid": "service:browser"}, {"ipc": "host"},
            {"privileged": True}, {"user": "10001:10001"}, {"security_opt": []},
            {"cap_add": ["SYS_ADMIN"]}, {"volumes_from": ["viewer"]},
            {"secrets": ["viewer_auth"]}, {"entrypoint": ["sh"]}, {"read_only": False},
            {"environment": {"NODE_OPTIONS": "unsafe"}}, {"build": {"context": "."}},
        ):
            with self.subTest(change=change):
                config = example()
                config["services"]["mcp"].update(change)
                self.assertTrue(check(config))

    def test_no_storage_or_extra_services(self):
        for role in ("personal", "viewer_auth", "rfb", "alias"):
            config = example()
            config["services"]["mcp"]["volumes"] = [
                {"type": "volume", "source": role, "target": "/other", "read_only": True}]
            self.assertTrue(check(config))
        config = example()
        config["services"]["other"] = {"ports": ["8080:80"]}
        self.assertTrue(check(config))
        self.assertTrue(check(dict(example(), volumes={"alias": {"name": "personal"}})))

    def test_private_diagnostics(self):
        process = subprocess.run(
            ["python3", "-B", str(Path(ROOT, "scripts/check_mcp_config.py"))],
            input=json.dumps(dict(example(), secrets="canary")), capture_output=True, text=True)
        self.assertEqual(process.returncode, 1)
        self.assertNotIn("canary", process.stderr + process.stdout)
