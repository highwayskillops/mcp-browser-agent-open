"""Static checks for the synthetic extension; not browser integration tests."""
import json
from pathlib import Path
import unittest


FIXTURE = Path(__file__).parent / "fixtures" / "profile-counter"


class ExtensionFixtureTests(unittest.TestCase):
    def test_minimal_permissions_and_popup(self):
        manifest = json.loads((FIXTURE / "manifest.json").read_text())
        self.assertEqual(manifest["manifest_version"], 3)
        self.assertEqual(manifest["permissions"], ["storage"])
        self.assertNotIn("host_permissions", manifest)
        self.assertNotIn("content_scripts", manifest)
        self.assertTrue((FIXTURE / manifest["action"]["default_popup"]).is_file())
        self.assertTrue((FIXTURE / "popup.js").is_file())
