"""Opt-in tests against a running synthetic session on local loopback."""

import base64
import getpass
import hashlib
import http.client
import os
import secrets
import struct
import sys
import time
import unittest

PORT = int(os.environ.get("VIEWER_PORT", "6080"))
ORIGIN = f"http://127.0.0.1:{PORT}"


class BinaryStream:
    """Read the RFB stream independently of WebSocket message boundaries."""

    def __init__(self, transport, reader):
        self.transport = transport
        self.reader = reader
        self.deadline = time.monotonic() + 10
        self.pending = bytearray()
        self.fragmented = False

    def set_timeout(self):
        remaining = self.deadline - time.monotonic()
        if remaining <= 0:
            raise TimeoutError("WebSocket deadline exceeded")
        self.transport.settimeout(remaining)

    def wire_bytes(self, count):
        data = bytearray()
        while len(data) < count:
            self.set_timeout()
            chunk = self.reader.read1(count - len(data))
            if not chunk:
                raise EOFError("Incomplete WebSocket frame")
            data.extend(chunk)
        return data

    def send(self, data, opcode=2):
        # Client frames are masked. All probe requests and control frames are short.
        mask = secrets.token_bytes(4)
        payload = bytes(b ^ mask[i % 4] for i, b in enumerate(data))
        self.set_timeout()
        self.transport.sendall(bytes([128 | opcode, 128 | len(data)]) + mask + payload)

    def frame(self, closing=False):
        flags, size = self.wire_bytes(2)
        final, opcode = flags & 128, flags & 15
        if flags & 112 or size & 128 or (opcode >= 8 and (not final or size > 125)):
            raise AssertionError("Invalid WebSocket frame")
        if size >= 126:
            size = int.from_bytes(self.wire_bytes(2 if size == 126 else 8), "big")
        if size > 65536:
            raise AssertionError("Oversized handshake frame")
        data = self.wire_bytes(size)
        if opcode == 8:
            if closing:
                return True
            self.send(data, 8)
            raise EOFError("Peer closed during negotiation")
        if opcode == 9:
            self.send(data, 10)
        elif opcode == 10:
            return
        elif opcode == (0 if self.fragmented else 2):
            self.fragmented = not final
            self.pending.extend(data)
        else:
            raise AssertionError("Unexpected WebSocket opcode")

    def close(self):
        self.send(struct.pack("!H", 1000), 8)
        while not self.frame(closing=True):
            self.pending.clear()

    def read(self, count):
        while len(self.pending) < count:
            self.frame()
        result = bytes(self.pending[:count])
        del self.pending[:count]
        return result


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
        self.transport = client.sock
        response = client.getresponse()
        self.addCleanup(response.close)
        if response.status == 101:
            challenge = headers["Sec-WebSocket-Key"] + "258EAFA5-E914-47DA-95CA-C5AB0DC85B11"
            accept = base64.b64encode(hashlib.sha1(challenge.encode()).digest()).decode()
            self.assertEqual(response.getheader("Sec-WebSocket-Accept"), accept)
            self.assertEqual(response.getheader("Upgrade", "").lower(), "websocket")
            self.assertEqual(response.getheader("Sec-WebSocket-Protocol"), "binary")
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

    def check_desktop(self):
        response = self.request("/websockify", self.password)
        self.assertEqual(response.status, 101)
        stream = BinaryStream(self.transport, response.fp)
        version = b"RFB 003.008\n"
        self.assertEqual(stream.read(12), version)
        stream.send(version)
        self.assertEqual(stream.read(2), b"\x01\x01")
        stream.send(b"\x01")
        self.assertEqual(stream.read(4), bytes(4), "RFB SecurityResult failed")
        stream.send(b"\x01")  # Shared ClientInit preserves other viewers.
        width, height, name_size = struct.unpack("!HH16xI", stream.read(24))
        self.assertGreater(min(width, height), 0)
        self.assertLessEqual(name_size, 4096)
        stream.read(name_size)
        stream.close()

    def test_websocket_reaches_desktop(self):
        self.check_desktop()

    def test_reconnect(self):
        for attempt in range(3):
            with self.subTest(attempt=attempt):
                self.check_desktop()
                self.doCleanups()


if __name__ == "__main__":
    unittest.main()
