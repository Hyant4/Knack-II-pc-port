"""Discord Rich Presence over the local IPC pipe (standard library only).

Discord drops the activity when the connection closes, so hiding it is just
closing. Every failure is silent: presence must never affect the game.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
import socket
import struct
import threading
import time
import uuid

# Public Application ID from https://discord.com/developers/applications.
# Its name is what Discord shows as "Playing ...". Empty disables presence.
CLIENT_ID = '1586258608067182654'

HANDSHAKE, FRAME = 0, 1


def _candidates():
    if os.name == 'nt':
        return [rf'\\?\pipe\discord-ipc-{n}' for n in range(10)]
    base = next(filter(None, map(os.environ.get, ('XDG_RUNTIME_DIR', 'TMPDIR'))), '/tmp')
    folders = (base, f'{base}/app/com.discordapp.Discord', f'{base}/snap.discord')
    return [f'{folder}/discord-ipc-{n}' for folder in folders for n in range(10)]


def _connect():
    for path in _candidates():
        try:
            if os.name == 'nt':
                return open(path, 'r+b', buffering=0)
            if not Path(path).exists():
                continue
            with socket.socket(socket.AF_UNIX) as sock:
                sock.settimeout(5)
                sock.connect(path)
                return sock.makefile('rwb', buffering=0)
        except OSError:
            continue
    return None


def _read(pipe, size):
    data = b''
    while len(data) < size:
        chunk = pipe.read(size - len(data))
        if not chunk:
            raise OSError('Discord closed the connection')
        data += chunk
    return data


def _exchange(pipe, opcode, payload):
    body = json.dumps(payload).encode('utf-8')
    pipe.write(struct.pack('<II', opcode, len(body)) + body)
    reply_opcode, size = struct.unpack('<II', _read(pipe, 8))
    _read(pipe, size)
    if reply_opcode != FRAME:
        raise OSError('Discord refused the request')


def _session(client_id, stop, started):
    pipe = _connect()
    if pipe is None:
        return
    try:
        with pipe:
            _exchange(pipe, HANDSHAKE, {'v': 1, 'client_id': client_id})
            _exchange(pipe, FRAME, {
                'cmd': 'SET_ACTIVITY', 'nonce': uuid.uuid4().hex,
                'args': {'pid': os.getpid(), 'activity': {'timestamps': {'start': started}}}})
            stop.wait()
    except (OSError, ValueError):
        pass


class DiscordPresence:
    # shortcut: one attempt per game session; add a retry if people open Discord mid-game.
    def __init__(self, client_id=None):
        self._client_id = CLIENT_ID if client_id is None else client_id
        self._stop = None

    def show(self, active):
        if not active:
            if self._stop is not None:
                self._stop.set()
                self._stop = None
        elif self._stop is None and self._client_id:
            self._stop = threading.Event()
            threading.Thread(target=_session, args=(self._client_id, self._stop, int(time.time())),
                             name='discord-presence', daemon=True).start()
