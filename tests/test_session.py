"""Offline regressions for the desktop and gateway supervisors."""

import io
import json
from pathlib import Path
import secrets
import subprocess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from runtime import session


class SessionTests(unittest.TestCase):
    def test_invalid_password_does_not_replace_hash(self):
        with TemporaryDirectory() as directory, patch("subprocess.run") as command:
            path = Path(directory) / "viewer"
            path.write_text("previous")
            for value in ("", "a" * 19, "b" * 73, " " * 22, "c" * 20 + "\x00"):
                with patch("sys.stdin", io.StringIO(value)), self.assertRaises(ValueError):
                    session.set_password(path)
            command.assert_not_called()
            self.assertEqual(path.read_text(), "previous")

    def test_password_only_passed_on_stdin(self):
        password = secrets.token_urlsafe(24)
        with TemporaryDirectory() as directory, patch("subprocess.run") as command:
            path = Path(directory) / "viewer"
            command.return_value.stdout = "viewer:$2y$10$" + "." * 53 + "\n"
            with patch("sys.stdin", io.StringIO(password + "\n")):
                session.set_password(path)
            self.assertNotIn(password, str(command.call_args.args))
            self.assertEqual(command.call_args.kwargs["input"], password + "\n")
            self.assertTrue(session.valid_auth(path))
            self.assertNotIn(password, path.read_text())

    def test_missing_or_invalid_hash_blocks_viewer(self):
        with TemporaryDirectory() as directory, patch("subprocess.Popen") as start:
            path = Path(directory) / "viewer"
            with patch.object(session, "AUTH", path), patch("signal.signal"):
                for value in (None, "", "viewer:invalid"):
                    if value is not None:
                        path.write_text(value)
                    with self.assertRaises(RuntimeError):
                        session.supervise("viewer")
            start.assert_not_called()

    def test_display_and_rfb_are_required(self):
        with patch.object(session, "display_ready", return_value=True), \
             patch.object(session, "rfb_ready", return_value=False), \
             patch("subprocess.check_output") as windows:
            self.assertFalse(session.check_browser())
            windows.assert_not_called()

    def test_rfb_probe_completes_security_negotiation(self):
        with patch("socket.socket") as factory:
            connection = factory.return_value.__enter__.return_value
            version = b"RFB 003.008\n"
            connection.recv.side_effect = [version, bytes([1, 1]), bytes(4)]
            self.assertTrue(session.rfb_ready())
            self.assertEqual([c.args[0] for c in connection.sendall.call_args_list],
                             [version, bytes([1])])

    def test_fragmented_rfb_responses(self):
        replies = [b"RFB 003.008\n", bytes([1, 1]), bytes(4)]
        for index, reply in enumerate(replies):
            for cut in range(1, len(reply)):
                with self.subTest(index=index, cut=cut), patch("socket.socket") as factory:
                    connection = factory.return_value.__enter__.return_value
                    parts = replies.copy()
                    parts[index:index + 1] = [reply[:cut], reply[cut:]]
                    connection.recv.side_effect = parts
                    self.assertTrue(session.rfb_ready())

    def test_rfb_rejects_eof_and_invalid_data_at_each_stage(self):
        replies = [b"RFB 003.008\n", bytes([1, 1]), bytes(4)]
        for index, reply in enumerate(replies):
            for parts in ([reply[:1], b""], [b"!" * len(reply)], [TimeoutError()]):
                with self.subTest(index=index, parts=parts), patch("socket.socket") as factory:
                    connection = factory.return_value.__enter__.return_value
                    connection.recv.side_effect = replies[:index] + parts
                    self.assertFalse(session.rfb_ready())

    def test_rfb_deadline_covers_all_stages(self):
        now = [0.0]
        replies = iter([b"RFB 003.008\n", bytes([1, 1]), bytes(4)])

        def slow_reply(*args):
            now[0] += 0.8
            return next(replies)

        with patch("socket.socket") as factory, patch("time.monotonic", lambda: now[0]):
            connection = factory.return_value.__enter__.return_value
            connection.recv.side_effect = slow_reply
            self.assertFalse(session.rfb_ready())

    def test_rfb_wrong_version_is_unhealthy(self):
        with patch("socket.socket") as factory:
            connection = factory.return_value.__enter__.return_value
            connection.recv.return_value = b"RFB 003.003\n"
            self.assertFalse(session.rfb_ready())
            connection.sendall.assert_not_called()

    def test_real_profile_window_required(self):
        with patch.object(session, "display_ready", return_value=True), \
             patch.object(session, "rfb_ready", return_value=True), \
             patch("subprocess.check_output") as windows:
            windows.return_value = b'("chromium" "Chromium")'
            self.assertFalse(session.check_browser())
            windows.return_value = b'("chromium (/data/profile)" "Chromium")'
            self.assertTrue(session.check_browser())

    def test_shutdown_order_and_timeout(self):
        events = []
        display, browser = Mock(), Mock()
        for child, name in ((display, "display"), (browser, "chromium")):
            child.args = [name]
            child.poll.return_value = None
            child.terminate.side_effect = lambda n=name: events.append(n)
        browser.wait.side_effect = [subprocess.TimeoutExpired("chromium", 30), 0]
        session.stop([display, browser])
        self.assertEqual(events, ["chromium", "display"])
        browser.kill.assert_called_once()
        display.kill.assert_not_called()

    def test_seccomp_namespace_limits(self):
        profile = json.loads(Path(session.__file__).with_name("chromium-seccomp.json").read_text())
        self.assertEqual(profile["defaultAction"], "SCMP_ACT_ERRNO")
        allowed = [rule for rule in profile["syscalls"]
                   if rule["action"] == "SCMP_ACT_ALLOW"
                   and not rule.get("includes", {}).get("caps")]
        self.assertFalse(any("setns" in r["names"] or "clone3" in r["names"]
                             for r in allowed))
        unshare = [r["args"] for r in allowed if "unshare" in r["names"]]
        self.assertEqual(unshare, [[{"index": 0, "value": 0x10000000, "op": "SCMP_CMP_EQ"}]])
        for rule in allowed:
            if "clone" in rule["names"]:
                self.assertEqual(rule["args"][0]["op"], "SCMP_CMP_MASKED_EQ")
                self.assertEqual(rule["args"][0]["value"], 0x0E020000)
