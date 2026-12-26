"""Exercise the opt-in probe without a network or a password."""

import io
import struct
import unittest
from unittest.mock import Mock, patch

import live_viewer


VERSION = b"RFB 003.008\n"
INIT = struct.pack("!HH16xI", 1024, 768, 4) + b"test"


def frame(data, opcode=2, final=True):
    return bytes([opcode | (128 if final else 0), len(data)]) + data


class WebSocketTests(unittest.TestCase):
    def probe(self, stream):
        case = live_viewer.ViewerTests("test_websocket_reaches_desktop")
        case.password = None
        case.transport = Mock()
        case.request = Mock(return_value=Mock(status=101, fp=io.BytesIO(stream)))
        case.test_websocket_reaches_desktop()
        return case.transport

    def test_bad_security_result_fails_after_valid_banner(self):
        with self.assertRaises(AssertionError):
            self.probe(frame(VERSION) + frame(b"\x01\x01") + frame(bytes([0, 0, 0, 1])))

    def test_fragmentation_ping_and_coalesced_data(self):
        stream = (frame(VERSION[:3], final=False) + frame(b"x", opcode=9)
                  + frame(VERSION[3:], opcode=0) + frame(b"\x01") + frame(b"\x01")
                  + frame(bytes(4) + INIT) + frame(b"", opcode=8))
        transport = self.probe(stream)
        sent = []
        for call in transport.sendall.call_args_list:
            data = call.args[0]
            self.assertTrue(data[1] & 128)
            mask = data[2:6]
            payload = bytes(b ^ mask[i % 4] for i, b in enumerate(data[6:]))
            sent.append((data[0] & 15, payload))
        self.assertEqual(sent[:4], [(10, b"x"), (2, VERSION), (2, b"\x01"), (2, b"\x01")])
        self.assertEqual(sent[-1][0], 8)

    def test_websocket_deadline(self):
        with patch("time.monotonic", side_effect=[0, 1, 11]):
            with self.assertRaises(TimeoutError):
                self.probe(frame(VERSION))

    def test_extended_frame_and_short_transport_reads(self):
        class ShortReads(io.BytesIO):
            def read1(self, size):
                return super().read1(min(size, 3))

        data = bytes(130)
        stream = live_viewer.BinaryStream(Mock(), ShortReads(b"\x82\x7e\x00\x82" + data))
        self.assertEqual(stream.read(130), data)

    def test_bad_or_incomplete_exchange(self):
        for tail in (b"", frame(b"", opcode=8), frame(b"\x01\x02"),
                     frame(b"\x01\x01" + bytes(4) + INIT[:-1]),
                     frame(b"\x01\x01" + bytes(4) + bytes(24))):
            with self.subTest(tail=tail), self.assertRaises((AssertionError, EOFError)):
                self.probe(frame(VERSION) + tail)
