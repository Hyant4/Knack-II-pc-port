# SPDX-License-Identifier: GPL-2.0-or-later
"""Controller navigation: turns SDL3 gamepad input into the launcher's own keys."""
import ctypes
import os
import time

from PySide6.QtCore import QCoreApplication, QEvent, QObject, Qt, QTimer
from PySide6.QtGui import QKeyEvent

from ..paths import project_root

# SDL_GamepadButton values.
BUTTONS = {0: Qt.Key_Return, 1: Qt.Key_Escape, 11: Qt.Key_Up, 12: Qt.Key_Down, 13: Qt.Key_Left, 14: Qt.Key_Right}
ARROWS = {Qt.Key_Up, Qt.Key_Down, Qt.Key_Left, Qt.Key_Right}
STICK = 18000
SDL_INIT_GAMEPAD = 0x2000
# Confirm (south) and back (east) labels for SDL_GamepadType: PS3-PS5 and the Switch family.
LABELS = {4: ('✕', '○'), 5: ('✕', '○'), 6: ('✕', '○'),
          7: ('B', 'A'), 8: ('B', 'A'), 9: ('B', 'A'), 10: ('B', 'A')}
FIRST_REPEAT, NEXT_REPEAT = .4, .12


def load_sdl():
    """The SDL3 library already shipped for the game. Raises OSError when it is unavailable."""
    sdl = ctypes.CDLL(str(project_root() / 'port/out/SDL3.dll') if os.name == 'nt' else 'libSDL3.so.0')
    for name, result in (('SDL_InitSubSystem', ctypes.c_bool), ('SDL_QuitSubSystem', None), ('SDL_WasInit', ctypes.c_uint32)):
        getattr(sdl, name).argtypes, getattr(sdl, name).restype = [ctypes.c_uint32], result
    return sdl


def unload_sdl(sdl, subsystem):
    if subsystem:
        sdl.SDL_QuitSubSystem(subsystem)
    if not sdl.SDL_WasInit(0):  # Controller and sounds share the library.
        sdl.SDL_Quit()
    if os.name == 'nt':
        # An update replaces SDL3.dll, so do not keep the file loaded.
        import _ctypes
        _ctypes.FreeLibrary(sdl._handle)


class SdlGamepads:
    def __init__(self):
        self._sdl = sdl = load_sdl()
        sdl.SDL_SetHint.argtypes = [ctypes.c_char_p, ctypes.c_char_p]
        sdl.SDL_GetGamepads.argtypes = [ctypes.POINTER(ctypes.c_int)]
        sdl.SDL_GetGamepads.restype = ctypes.POINTER(ctypes.c_uint32)
        sdl.SDL_free.argtypes = [ctypes.c_void_p]
        sdl.SDL_OpenGamepad.argtypes, sdl.SDL_OpenGamepad.restype = [ctypes.c_uint32], ctypes.c_void_p
        for name, result in (('SDL_CloseGamepad', None), ('SDL_GamepadConnected', ctypes.c_bool),
                             ('SDL_GetGamepadType', ctypes.c_int)):
            getattr(sdl, name).argtypes, getattr(sdl, name).restype = [ctypes.c_void_p], result
        for name, result in (('SDL_GetGamepadButton', ctypes.c_bool), ('SDL_GetGamepadAxis', ctypes.c_int16)):
            getattr(sdl, name).argtypes, getattr(sdl, name).restype = [ctypes.c_void_p, ctypes.c_int], result
        self._pads = {}
        self._listed = 0
        # The launcher has no SDL window, so SDL must not wait for one to have the focus.
        sdl.SDL_SetHint(b'SDL_JOYSTICK_ALLOW_BACKGROUND_EVENTS', b'1')
        sdl.SDL_SetHint(b'SDL_NO_SIGNAL_HANDLERS', b'1')
        if not sdl.SDL_InitSubSystem(SDL_INIT_GAMEPAD):
            raise OSError('SDL gamepad support is unavailable')

    def read(self):
        """Return (SDL type of the last pad, held keys), or None without a controller."""
        sdl = self._sdl
        sdl.SDL_UpdateGamepads()
        if time.monotonic() - self._listed > 1:
            self._listed = time.monotonic()
            count = ctypes.c_int()
            ids = sdl.SDL_GetGamepads(ctypes.byref(count))
            present = set(ids[:count.value]) if ids else set()
            sdl.SDL_free(ids)
            for gone in self._pads.keys() - present:
                sdl.SDL_CloseGamepad(self._pads.pop(gone))
            for new in present - self._pads.keys():
                pad = sdl.SDL_OpenGamepad(new)
                if pad:
                    self._pads[new] = pad
        if not self._pads:
            return None
        held = set()
        for pad in self._pads.values():
            held |= {key for button, key in BUTTONS.items() if sdl.SDL_GetGamepadButton(pad, button)}
            for axis, low, high in ((0, Qt.Key_Left, Qt.Key_Right), (1, Qt.Key_Up, Qt.Key_Down)):
                value = sdl.SDL_GetGamepadAxis(pad, axis)
                if abs(value) > STICK:
                    held.add(high if value > 0 else low)
        return sdl.SDL_GetGamepadType(pad), held

    def close(self):
        for pad in self._pads.values():
            self._sdl.SDL_CloseGamepad(pad)
        self._pads.clear()
        unload_sdl(self._sdl, SDL_INIT_GAMEPAD)


class GamepadNavigation(QObject):
    """Sends keys only to the active launcher window and lets go of the controller while the game runs."""
    def __init__(self, window, backend, source=SdlGamepads):
        super().__init__(window)
        self._window, self._backend, self._open = window, backend, source
        self._source = None
        self._held = None  # None: ignore whatever is already pressed.
        self._due = {}
        self._labels = None
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(16)

    def _busy(self):
        updater = getattr(self._backend, 'launcherUpdate', None)
        return self._backend.state in ('STARTING', 'RUNNING', 'STOPPING') or bool(updater and updater.busy)

    def _tick(self):
        if self._busy():
            self._release()
            return
        if self._source is None:
            try:
                self._source = self._open()
            except (OSError, AttributeError):  # No usable SDL3: mouse and keyboard still work.
                self._timer.stop()
                return
        state = self._source.read()
        self._show(LABELS.get(state[0], ('A', 'B')) if state else ())
        if state is None or not self._window.isActive():
            self._held = None
            return
        held, now = state[1], time.monotonic()
        if self._held is not None:
            for key in held:
                if key not in self._held:
                    self._due[key] = now + FIRST_REPEAT
                    self._send(key)
                elif key in ARROWS and now >= self._due.get(key, now + 1):
                    self._due[key] = now + NEXT_REPEAT
                    self._send(key)
        self._held = held

    def _send(self, key):
        for kind in (QEvent.KeyPress, QEvent.KeyRelease):
            QCoreApplication.postEvent(self._window, QKeyEvent(kind, key, Qt.NoModifier))

    def _show(self, labels):
        if labels != self._labels:
            self._labels = labels
            self._window.setProperty('padButtons', list(labels))

    def _release(self):
        if self._source is not None:
            self._source.close()
            self._source = None
        self._held = None

    def close(self):
        self._timer.stop()
        self._release()
