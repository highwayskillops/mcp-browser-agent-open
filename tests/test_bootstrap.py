"""Tests for the foundation checker."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from scripts.check_bootstrap import REQUIRED, check


class BootstrapTests(unittest.TestCase):
    def test_repository(self):
        self.assertEqual(check(Path(__file__).resolve().parents[1]), [])

    def test_missing_files(self):
        with TemporaryDirectory() as directory:
            self.assertEqual(len(check(Path(directory))), len(REQUIRED))

    def test_whitespace_and_local_env(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            for name in REQUIRED:
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text("sample\n", encoding="utf-8")
            (root / "README.md").write_text("bad ", encoding="utf-8")
            (root / ".env").touch()
            errors = check(root)
            self.assertIn("Missing final newline: README.md", errors)
            self.assertIn("Trailing whitespace: README.md", errors)
            self.assertIn("Local .env must not be in a clean checkout", errors)


if __name__ == "__main__":
    unittest.main()
