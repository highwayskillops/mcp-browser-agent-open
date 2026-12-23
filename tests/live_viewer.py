"""Opt-in tests against a running synthetic session on local loopback."""

import base64
import getpass
import http.client
import os
import secrets
import sys
import unittest

PORT = int(os.environ.get("VIEWER_PORT", "6080"))
ORIGIN = f"http://127.0.0.1:{PORT}"


class ViewerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.password = (getpass.getpass("Viewer password: ") if sys.stdin.isatty()
                        else sys.stdin.readline().rstrip("\n"))

    def request(self, path, password=None, origin=ORIGIN):
        client = http.client.HTTPConnection("127.0.0.1", PORT, timeout=10)
        self.addCleanup(client.close)
        headers = {}
        if password is not None:
            token = base64.b64encode(f"viewer:{password}".encode()).decode()
            headers["Authorization"] = "Basic " + token
        if path == "/websockify":
            headers.update({
                "Origin": origin,
                "Connection": "Upgrade",
                "Upgrade": "websocket",
                "Sec-WebSocket-Version": "13",
                "Sec-WebSocket-Key": base64.b64encode(secrets.token_bytes(16)).decode(),
                "Sec-WebSocket-Protocol": "binary",
            })
        client.request("GET", path, headers=headers)
        response = client.getresponse()
        self.addCleanup(response.close)
        return response

    def test_password_required(self):
        for path in ("/", "/vnc.html", "/app/ui.js", "/websockify"):
            for password in (None, secrets.token_urlsafe(20)):
                with self.subTest(path=path, anonymous=password is None):
                    self.assertEqual(self.request(path, password).status, 401)

    def test_viewer_assets(self):
        for path in ("/vnc.html", "/app/ui.js", "/notices.txt"):
            with self.subTest(path=path):
                self.assertEqual(self.request(path, self.password).status, 200)

    def test_cross_origin_denied(self):
        response = self.request("/websockify", self.password, "https://example.invalid")
        self.assertEqual(response.status, 403)

    def test_websocket_reaches_desktop(self):
        response = self.request("/websockify", self.password)
        self.assertEqual(response.status, 101)
        # The first binary frame contains the server's RFB version banner.
        self.assertEqual(response.fp.read(14), b"\x82\x0cRFB 003.008\n")


if __name__ == "__main__":
    unittest.main()
