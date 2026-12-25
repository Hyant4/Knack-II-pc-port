# SPDX-License-Identifier: GPL-2.0-or-later
"""Qt ownership for launcher self-updates. Workers never mutate UI properties."""
import queue
import sys
import threading

from PySide6.QtCore import QObject, Property, QTimer, QUrl, Signal, Slot
from PySide6.QtGui import QDesktopServices

from .. import app_update, config
from ..paths import display_version, project_root

STEPS = {'download': 'Baixando atualização: {percent}%', 'verify': 'Conferindo arquivos: {percent}%',
         'install': 'Instalando: {percent}%'}


def installed_package():
    """The unpacked Windows release; development trees and AppImages are never replaced."""
    if sys.platform != 'win32' or not getattr(sys, 'frozen', False):
        return None
    root = project_root()
    return root if (root / app_update.MANIFEST).is_file() else None


class LauncherUpdateController(QObject):
    changed = Signal()
    restartReady = Signal()

    def __init__(self, backend, *, root=None, find=app_update.find_update, install=app_update.install):
        super().__init__(backend)
        self.backend = backend
        self._root = root if root is not None else installed_package()
        self._version = display_version(self._root) if self._root else 'dev'
        self._find, self._install = find, install
        self._automatic = config.load_launcher_settings(
            backend.workspace / 'launcher_settings.json').get('check_updates') is not False
        self._info = None
        self._thread = None
        self._checking = self._busy = self._error = False
        self._status, self._percent = '', 0
        self._cancel = threading.Event()
        self._events = queue.Queue()
        self.restart_requested = False
        self._timer = QTimer(self)
        self._timer.setInterval(100)
        self._timer.timeout.connect(self._drain)
        self._timer.start()
        backend.uiLanguageChanged.connect(self.changed.emit)

    supported = Property(bool, lambda self: self._root is not None, constant=True)
    busy = Property(bool, lambda self: self._busy, notify=changed)
    checking = Property(bool, lambda self: self._checking, notify=changed)
    automatic = Property(bool, lambda self: self._automatic, notify=changed)
    availableVersion = Property(str, lambda self: self._info['version'] if self._info else '', notify=changed)
    downloadSize = Property(str, lambda self: f"{self._info['size'] / 1024**2:.0f} MB" if self._info else '',
                            notify=changed)
    status = Property(str, lambda self: self._status_text(), notify=changed)
    failed = Property(bool, lambda self: self._error, notify=changed)

    def _status_text(self):
        if self._error:
            return self.backend._translate_error(self._status)
        return self.backend._translate(self._status).replace('{percent}', str(self._percent))

    def _run(self, kind, work):
        def execute():
            try:
                value, error = work(), ''
            except app_update.Cancelled:
                value, error = None, 'cancelled'
            except Exception as exc:
                value, error = None, str(exc) or type(exc).__name__
            self._events.put((kind, value, error))
        # An installation is never abandoned halfway; a pending check may die with the window.
        self._thread = threading.Thread(target=execute, name='Knack2-launcher-' + kind, daemon=kind != 'install')
        self._thread.start()
        self.changed.emit()
        self.backend.changed.emit()

    def _check(self, kind):
        if self._root is None or self._checking or self._busy or self.backend._closing:
            return
        self._checking, self._error = True, False
        self._status = 'Procurando atualizações…' if kind == 'manual' else ''
        self._run(kind, lambda: self._find(self._version))

    @Slot()
    def checkAtStartup(self):
        if self._automatic:
            self._check('automatic')

    @Slot()
    def check(self):
        self._check('manual')

    @Slot(bool)
    def setAutomatic(self, enabled):
        self._automatic = bool(enabled)
        self.changed.emit()
        try:
            self.backend._check_data_root()
            path = self.backend._data_path('launcher_settings.json')
            saved = config.load_launcher_settings(path)
            saved['check_updates'] = self._automatic
            config.save_launcher_settings(saved, path=path)
        except (OSError, ValueError) as error:
            self.backend._notice(str(error), True)

    @Slot()
    def install(self):
        if not self._info or self._busy or self._checking or not self.backend.editable or self.backend._closing:
            return
        info = dict(self._info)
        self._busy, self._error, self._percent = True, False, 0
        self._status = STEPS['download']
        self._cancel.clear()
        self._run('install', lambda: self._install(
            self._root, info, self._version, self.backend.workspace / 'profiles/shared/user', self._cancel,
            lambda step, percent: self._events.put(('progress', step, percent))))

    @Slot()
    def cancel(self):
        if self._busy:
            self._cancel.set()

    @Slot()
    def openNotes(self):
        if self._info:
            QDesktopServices.openUrl(QUrl(self._info['page']))

    def close(self):
        if self._busy:
            self.cancel()
            return False
        self._timer.stop()
        return True

    @Slot()
    def _drain(self):
        before = (self._status, self._percent)
        while not self._events.empty():
            kind, value, detail = self._events.get_nowait()
            if kind == 'progress':
                self._status, self._percent = STEPS[value], detail
                continue
            self._thread.join()
            before = None
            if kind != 'install':
                self._checking = False
                if detail:
                    # Being offline must not disturb someone who only wants to play.
                    self._status, self._error = (detail, True) if kind == 'manual' else ('', False)
                else:
                    self._info = value
                    self._status = ('' if value or kind == 'automatic' else
                                    'Você já tem a versão mais recente.')
                continue
            self._busy = False
            self._error = detail not in ('', 'cancelled')
            self._status = ('Atualização cancelada. Nada foi alterado.' if detail == 'cancelled' else
                            detail or 'Atualização instalada. Reabrindo o launcher…')
            if not detail:
                self._info = None
                if not self.backend._closing:
                    self.restart_requested = True
            if self.restart_requested:
                self.restartReady.emit()
            elif self.backend._closing:
                self.backend.closeReady.emit()
        if before != (self._status, self._percent):
            self.changed.emit()
            if before is None:
                self.backend.changed.emit()
