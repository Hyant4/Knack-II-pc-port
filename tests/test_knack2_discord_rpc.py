import io
import json
import struct
import threading
import unittest
from unittest import mock

from port.launcher.knack2 import discord_rpc


class FakePipe:
    def __init__(self):
        reply = b'{}'
        self.replies = io.BytesIO((struct.pack('<II', discord_rpc.FRAME, len(reply)) + reply) * 2)
        self.sent = []
        self.closed = threading.Event()

    def read(self, size):
        return self.replies.read(size)

    def write(self, data):
        opcode, size = struct.unpack('<II', data[:8])
        self.sent.append((opcode, json.loads(data[8:8 + size])))

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.closed.set()


class DiscordPresenceTest(unittest.TestCase):
    def test_activity_is_sent_and_cleared_by_closing(self):
        pipe = FakePipe()
        with mock.patch.object(discord_rpc, '_connect', return_value=pipe):
            presence = discord_rpc.DiscordPresence('123')
            presence.show(True)
            presence.show(True)
            self.assertFalse(pipe.closed.wait(0.2))
            presence.show(False)
            self.assertTrue(pipe.closed.wait(2))
        self.assertEqual([opcode for opcode, _ in pipe.sent], [0, 1])
        self.assertEqual(pipe.sent[0][1]['client_id'], '123')
        self.assertEqual(pipe.sent[1][1]['cmd'], 'SET_ACTIVITY')

    def test_without_application_id_nothing_connects(self):
        with mock.patch.object(discord_rpc, '_connect') as connect:
            discord_rpc.DiscordPresence('').show(True)
        connect.assert_not_called()


if __name__ == '__main__':
    unittest.main()
