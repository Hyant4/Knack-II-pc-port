"""Launcher self-update controls in the real QML window, with a synthetic updater."""
import os
from pathlib import Path
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
os.environ.setdefault('QT_QUICK_BACKEND', 'software')
from PySide6.QtCore import QObject, qInstallMessageHandler
from PySide6.QtGui import QGuiApplication
from PySide6.QtQuickControls2 import QQuickStyle
from PySide6.QtTest import QTest
from port.launcher.knack2 import app_update, config
from port.launcher.knack2.ui import launcher_update
from port.launcher.knack2.ui.app import create_window
from port.launcher.knack2.ui.real import RealBackend

INFO = {'version': '0.19.0', 'url': 'x', 'size': 5 * 1024**2, 'sha256': '0' * 64, 'page': 'https://example.invalid'}


class AppUpdateUiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        QQuickStyle.setStyle('Basic')
        cls.app = QGuiApplication.instance() or QGuiApplication(['app-update-ui-tests'])
        cls.app.setQuitOnLastWindowClosed(False)

    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix='knack-app-update-ui-')
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        (self.root / 'VERSION').write_text('0.18.9', encoding='utf-8')
        self.found, self.gate = INFO, threading.Event()
        self.outcome = None

    def open(self):
        with patch.object(launcher_update, 'installed_package', return_value=self.root):
            self.backend = RealBackend(data_dir=self.root / 'data')
        self.updater = self.backend.launcherUpdate
        self.updater._find, self.updater._install = self.find, self.install
        self.errors = []
        handler = qInstallMessageHandler(lambda kind, ctx, message: self.errors.append(message))
        self.addCleanup(qInstallMessageHandler, handler)
        engine, self.window, _ = create_window(self.backend)
        self.restarted = []
        self.updater.restartReady.connect(lambda: self.restarted.append(True))

        def close():
            self.gate.set()
            self.updater.cancel()
            self.pump(lambda: not self.updater.busy and not self.updater.checking)
            self.window.close()
            self.backend.shutdown()
            engine.deleteLater()
            self.app.processEvents()
            self.assertEqual([m for m in self.errors if 'Error' in m or 'binding loop' in m], [])
        self.addCleanup(close)
        self.pump(self.window.isVisible)

    def find(self, version):
        self.assertEqual(version, '0.18.9')
        if isinstance(self.found, Exception):
            raise self.found
        return self.found

    def install(self, root, info, current, user, cancel, progress):
        progress('download', 42)
        self.gate.wait(5)
        if cancel.is_set():
            raise app_update.Cancelled
        if self.outcome:
            raise self.outcome

    def item(self, name):
        found = self.window.findChild(QObject, name)
        self.assertIsNotNone(found, name)
        return found

    def pump(self, predicate, timeout=4):
        end = time.monotonic() + timeout
        while not predicate() and time.monotonic() < end:
            QTest.qWait(10)
        self.assertTrue(predicate())

    def test_offer_progress_and_restart(self):
        self.open()
        self.assertFalse(self.item('launcherUpdateButton').property('visible'))
        self.updater.checkAtStartup()
        self.pump(lambda: self.item('launcherUpdateButton').property('visible'))
        self.item('launcherUpdateButton').clicked.emit()
        self.pump(lambda: self.item('launcherUpdateConfirm').property('enabled'))
        self.item('launcherUpdateConfirm').clicked.emit()
        self.pump(lambda: '42%' in self.item('launcherUpdateProgress').property('text'))
        self.assertFalse(self.backend.editable)
        self.backend.setUiLanguage('en-US')
        self.assertEqual(self.updater.status, 'Downloading update: 42%')
        self.gate.set()
        self.pump(lambda: self.restarted)
        self.assertTrue(self.updater.restart_requested)

    def test_cancel_and_failure_keep_the_offer_and_allow_playing(self):
        self.open()
        self.updater.check()
        self.pump(lambda: self.updater.availableVersion)
        self.updater.install()
        self.item('launcherUpdateCancel')
        self.updater.cancel()
        self.gate.set()
        self.pump(lambda: not self.updater.busy)
        self.assertEqual(self.updater.status, 'Atualização cancelada. Nada foi alterado.')
        self.outcome = ValueError('Pacote de atualização inválido.')
        self.updater.install()
        self.pump(lambda: self.updater.failed)
        self.assertTrue(self.backend.editable)
        self.assertEqual(self.updater.availableVersion, '0.19.0')
        self.assertFalse(self.restarted)

    def test_offline_startup_is_silent_but_a_manual_check_explains(self):
        self.found = ValueError(app_update.OFFLINE)
        self.open()
        self.updater.checkAtStartup()
        self.pump(lambda: not self.updater.checking)
        self.assertEqual((self.updater.status, self.updater.failed), ('', False))
        self.updater.check()
        self.pump(lambda: self.updater.failed)
        self.assertEqual(self.updater.status, app_update.OFFLINE)
        self.found = None
        self.updater.check()
        self.pump(lambda: self.updater.status == 'Você já tem a versão mais recente.')

    def test_startup_check_can_be_turned_off_and_stays_off(self):
        self.open()
        self.updater.setAutomatic(False)
        self.updater.checkAtStartup()
        self.assertFalse(self.updater.checking)
        saved = config.load_launcher_settings(self.root / 'data/launcher_settings.json')
        self.assertIs(saved['check_updates'], False)

    def test_closing_during_the_download_cancels_first(self):
        self.open()
        self.updater.check()
        self.pump(lambda: self.updater.availableVersion)
        self.updater.install()
        self.assertFalse(self.backend.requestClose())
        self.gate.set()
        self.pump(lambda: not self.updater.busy)
        self.assertTrue(self.backend.requestClose())
        self.assertFalse(self.restarted)

    def test_source_checkout_never_updates_itself(self):
        self.assertIsNone(launcher_update.installed_package())


if __name__ == '__main__':
    unittest.main()
