# SPDX-License-Identifier: GPL-2.0-or-later
"""Menu sound effects, synthesized here and played through the SDL3 library shipped for the game."""
import array
import ctypes
import math

from PySide6.QtCore import QObject, QTimer

from .gamepad import load_sdl, unload_sdl

RATE = 24000
SDL_INIT_AUDIO = 0x10
SDL_AUDIO_S16 = 0x8010
DEFAULT_PLAYBACK = 0xFFFFFFFF
IDLE_MS = 20000  # An open audio device keeps the computer awake.
# name: (peak level, attack in seconds, [(frequency, start, decay, level), ...])
SOUNDS = {
    'move': (.15, .003, [(587, 0, .022, 1), (1174, 0, .010, .3)]),
    'select': (.22, .004, [(784, 0, .06, .8), (1175, .05, .11, 1)]),
    'back': (.20, .004, [(659, 0, .05, 1), (440, .05, .09, .9)]),
    'error': (.26, .006, [(196, 0, .06, 1), (185, .12, .09, 1)]),
    'launch': (.32, .07, [(147, 0, .45, .8), (294, 0, .42, .8), (440, .09, .38, .7), (587, .18, .36, .7),
                          (740, .27, .34, .55), (1175, .38, .3, .3)]),
}
ECHOES = ((.067, .22), (.121, .12), (.193, .06))


def synthesize(name):
    """Return signed 16-bit mono samples at RATE."""
    peak, attack, notes = SOUNDS[name]
    length = max(start + 5 * decay for _, start, decay, _ in notes) + ECHOES[-1][0]
    dry = [0.0] * int(length * RATE)
    for frequency, start, decay, level in notes:
        first, step = int(start * RATE), 2 * math.pi * frequency / RATE
        for i in range(int(5 * decay * RATE)):
            t = i / RATE
            envelope = level * min(1, t / attack) * math.exp(-t / decay)
            dry[first + i] += envelope * (math.sin(step * i) + .12 * math.sin(2 * step * i))
    wet = list(dry)
    for delay, level in ECHOES:
        offset = int(delay * RATE)
        for i in range(offset, len(wet)):
            wet[i] += level * dry[i - offset]
    scale = 32767 * peak / max(map(abs, wet))
    fade = int(.01 * RATE)
    return array.array('h', (int(value * scale * min(1, (len(wet) - 1 - i) / fade)) for i, value in enumerate(wet)))


class AudioSpec(ctypes.Structure):
    _fields_ = [('format', ctypes.c_int), ('channels', ctypes.c_int), ('freq', ctypes.c_int)]


class SdlSpeaker:
    """A few streams on one device, so quick presses overlap instead of cutting each other."""
    def __init__(self):
        self._sdl = sdl = load_sdl()
        pointer, u32 = ctypes.c_void_p, ctypes.c_uint32
        spec = ctypes.POINTER(AudioSpec)
        for name, result, arguments in (
                ('SDL_OpenAudioDevice', u32, [u32, spec]), ('SDL_CloseAudioDevice', None, [u32]),
                ('SDL_CreateAudioStream', pointer, [spec, spec]), ('SDL_DestroyAudioStream', None, [pointer]),
                ('SDL_BindAudioStream', ctypes.c_bool, [u32, pointer]), ('SDL_ClearAudioStream', ctypes.c_bool, [pointer]),
                ('SDL_PutAudioStreamData', ctypes.c_bool, [pointer, ctypes.c_char_p, ctypes.c_int]),
                ('SDL_FlushAudioStream', ctypes.c_bool, [pointer])):
            getattr(sdl, name).restype, getattr(sdl, name).argtypes = result, arguments
        self._streams, self._device, self._next = [], 0, 0
        self._started = sdl.SDL_InitSubSystem(SDL_INIT_AUDIO)
        self._device = sdl.SDL_OpenAudioDevice(DEFAULT_PLAYBACK, None) if self._started else 0
        if self._device:
            source = AudioSpec(SDL_AUDIO_S16, 1, RATE)
            for _ in range(4):
                stream = sdl.SDL_CreateAudioStream(ctypes.byref(source), ctypes.byref(source))
                if stream and sdl.SDL_BindAudioStream(self._device, stream):
                    self._streams.append(stream)
                elif stream:
                    sdl.SDL_DestroyAudioStream(stream)
        if not self._streams:
            self.close()
            raise OSError('No audio output')

    def play(self, samples):
        stream = self._streams[self._next]
        self._next = (self._next + 1) % len(self._streams)
        data = samples.tobytes()
        self._sdl.SDL_ClearAudioStream(stream)
        self._sdl.SDL_PutAudioStreamData(stream, data, len(data))
        self._sdl.SDL_FlushAudioStream(stream)

    def close(self):
        for stream in self._streams:
            self._sdl.SDL_DestroyAudioStream(stream)
        self._streams = []
        if self._device:
            self._sdl.SDL_CloseAudioDevice(self._device)
        unload_sdl(self._sdl, SDL_INIT_AUDIO if self._started else 0)


class MenuSounds(QObject):
    """Plays the effects the window asks for. Without SDL3 or an audio output the menu stays silent."""
    def __init__(self, window, backend, speaker=SdlSpeaker):
        super().__init__(window)
        self._backend, self._open, self._speaker = backend, speaker, None
        self._samples = {name: synthesize(name) for name in SOUNDS}
        self._idle = QTimer(self)
        self._idle.setSingleShot(True)
        self._idle.setInterval(IDLE_MS)
        self._idle.timeout.connect(self.close)
        self._updater = getattr(backend, 'launcherUpdate', None)
        if self._updater:
            self._updater.changed.connect(self._make_way)
        window.soundRequested.connect(self.play)

    def _make_way(self):
        if self._updater.busy:  # The update replaces SDL3.dll.
            self.close()

    def play(self, name):
        if self._open is None or not self._backend.menuSounds or (self._updater and self._updater.busy):
            return
        if self._speaker is None:
            try:
                self._speaker = self._open()
            except (OSError, AttributeError):
                self._open = None
                return
        self._speaker.play(self._samples[name])
        self._idle.start()

    def close(self):
        self._idle.stop()
        if self._speaker is not None:
            self._speaker.close()
            self._speaker = None
