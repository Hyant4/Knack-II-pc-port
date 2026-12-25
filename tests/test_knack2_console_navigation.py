# SPDX-License-Identifier: GPL-2.0-or-later
"""Keyboard and controller navigation of the console-style launcher."""
import importlib.util
import os
import unittest

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
os.environ.setdefault('QT_QUICK_BACKEND', 'software')
HAS_QT = importlib.util.find_spec('PySide6') is not None
if HAS_QT:
    from PySide6.QtCore import QObject, QPoint, Qt, qInstallMessageHandler
    from PySide6.QtGui import QGuiApplication
    from PySide6.QtQuickControls2 import QQuickStyle
    from PySide6.QtTest import QTest
    from port.launcher.knack2.ui.app import create_window
    from port.launcher.knack2.ui.backend import Backend
    from port.launcher.knack2.ui.gamepad import GamepadNavigation
    from port.launcher.knack2.ui.sounds import SOUNDS, MenuSounds, synthesize


@unittest.skipUnless(HAS_QT, 'PySide6 indisponível; testes gráficos ignorados explicitamente.')
class ConsoleNavigationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        QQuickStyle.setStyle('Basic')
        cls.app = QGuiApplication.instance() or QGuiApplication(['knack2-navigation-tests'])
        cls.app.setQuitOnLastWindowClosed(False)
        cls.app.styleHints().setUseHoverEffects(True)  # Off in the offscreen platform, on in real windows.

    def setUp(self):
        self.messages = []
        self.previous = qInstallMessageHandler(lambda kind, context, message: self.messages.append(message))
        self.backend = Backend()
        self.engine, self.window, _ = create_window(self.backend)
        self.window.requestActivate()
        QTest.qWait(80)

    def tearDown(self):
        self.window.close()
        self.backend.shutdown()
        self.engine.deleteLater()
        QTest.qWait(30)
        qInstallMessageHandler(self.previous)
        self.assertEqual([m for m in self.messages if 'Error' in m or 'loop' in m], [])

    def press(self, *keys):
        for key in keys:
            QTest.keyClick(self.window, getattr(Qt, 'Key_' + key))
            QTest.qWait(30)

    def focus(self):
        return self.window.activeFocusItem().objectName()

    def test_arrows_enter_and_escape_reach_every_screen(self):
        self.assertEqual(self.focus(), 'playButton')
        self.press('Down')
        self.assertEqual(self.window.activeFocusItem().property('caption'), 'Modo de janela')  # Demo: one player only.
        self.press('Up', 'Up')
        self.assertEqual(self.focus(), 'gameTile')
        self.press('Right')
        self.assertEqual(self.focus(), 'navPage1')
        self.press('Return')
        self.assertEqual((self.window.property('page'), self.focus()), (1, 'settingsTab0'))
        for name, page, tab in (('settingsTab1', 1, 1), ('settingsTab2', 1, 2),
                                ('categoryInstall', 3, 2), ('categoryLogs', 2, 2)):
            self.press('Down')
            self.assertEqual((self.focus(), self.window.property('page'), self.window.property('settingsTab')),
                             (name, page, tab))
        self.press('Escape')
        self.assertEqual((self.window.property('page'), self.focus()), (0, 'playButton'))

    def test_tile_stays_highlighted_after_the_mouse_leaves(self):
        def tile(name, parent=None):
            for item in (parent or self.window.contentItem()).childItems():
                found = item if item.objectName() == name else tile(name, item)
                if found:
                    return found

        def hover(name):
            item = tile(name)
            point = item.mapToScene(item.boundingRect().center()).toPoint()
            QTest.mouseMove(self.window, point)
            QTest.qWait(30)

        def highlighted():
            return [name for name in ('gameTile', 'navPage1', 'navControllers', 'navPage3', 'navPage2') if tile(name).property('grown')]
        self.assertEqual(highlighted(), ['gameTile'])
        hover('navPage1')
        self.assertEqual(highlighted(), ['navPage1'])
        QTest.mouseMove(self.window, QPoint(640, 330))  # Between buttons.
        QTest.qWait(30)
        self.assertEqual(highlighted(), ['navPage1'])
        hover('navPage3')
        self.assertEqual(highlighted(), ['navPage3'])
        QTest.mouseMove(self.window, QPoint(640, 330))
        QTest.qWait(30)
        self.assertEqual((highlighted(), self.focus()), (['navPage3'], 'playButton'))
        self.press('Up')
        self.assertEqual(self.focus(), 'navPage3')
        hover('navControllers')
        self.assertEqual((highlighted(), self.focus()), (['navControllers'], 'navControllers'))
        hover('gameTile')
        self.assertEqual(highlighted(), ['gameTile'])

    def test_rows_move_without_changing_values_and_enter_changes_them(self):
        self.window.setProperty('settingsTab', 1)
        self.window.setProperty('page', 1)
        QTest.qWait(50)
        before = dict(self.backend.settings)
        self.assertEqual(self.focus(), 'settingsTab1')
        self.press('Right')
        self.assertEqual(self.focus(), 'displayMode')
        self.assertIn('próxima sessão', self.window.findChild(QObject, 'rowDescription').property('text'))
        visited = []
        for _ in range(40):
            self.press('Down')
            if self.focus() in visited:
                break
            visited.append(self.focus())
        self.assertTrue({'fpsLimit', 'vsync', 'gpuReadbacks', 'gpuPresetCurrent', 'saveDemoSettings'} <= set(visited), visited)
        self.assertEqual(self.backend.settings, before)
        self.press('Left')
        self.assertEqual(self.focus(), 'settingsTab1')
        self.window.findChild(QObject, 'vsync').forceActiveFocus()
        self.press('Return')
        self.assertNotEqual(self.backend.settings['vsync'], before['vsync'])
        self.window.findChild(QObject, 'displayMode').forceActiveFocus()
        self.press('Return', 'Down', 'Escape')
        self.assertEqual((self.backend.settings['display_mode'], self.window.property('page')), ('windowed', 1))
        self.press('Return', 'Down', 'Return')
        self.assertEqual(self.backend.settings['display_mode'], 'borderless')

    def test_focused_rows_scroll_into_view(self):
        self.window.resize(980, 640)
        self.window.setProperty('settingsTab', 1)
        self.window.setProperty('page', 1)
        QTest.qWait(50)
        self.press('Right', *['Down'] * 14)
        item = self.window.activeFocusItem()
        flick = self.window.findChild(QObject, 'settingsScroll').property('contentItem')
        top = item.mapToItem(flick.property('contentItem'), 0, 0).y() - flick.property('contentY')
        self.assertGreater(flick.property('contentY'), 0)
        self.assertGreaterEqual(top, 0)
        self.assertLessEqual(top + item.height(), flick.height())

    def test_dialog_takes_the_focus_and_gives_it_back(self):
        self.window.setProperty('page', 2)
        QTest.qWait(50)
        self.window.findChild(QObject, 'showErrors').forceActiveFocus()
        self.press('Return')
        QTest.qWait(200)
        dialog = self.window.findChild(QObject, 'errorsDialog')
        self.assertTrue(dialog.property('visible'))
        self.press('Return')
        QTest.qWait(250)
        self.assertFalse(dialog.property('visible'))
        self.assertEqual(self.window.property('page'), 2)

    def test_controller_presses_repeats_and_lets_go_while_the_game_runs(self):
        held, log = set(), []

        class Pad:
            def __init__(self):
                log.append('open')

            def read(self):
                return 5, set(held)

            def close(self):
                log.append('close')

        held.add(Qt.Key_Return)  # Still pressed from the game: must not start another session.
        navigation = GamepadNavigation(self.window, self.backend, Pad)
        QTest.qWait(80)
        self.assertEqual(self.backend.state, 'IDLE')
        self.assertEqual(self.window.property('padButtons'), ['✕', '○'])
        held.clear()
        QTest.qWait(40)
        held.add(Qt.Key_Up)
        QTest.qWait(60)
        held.clear()
        QTest.qWait(40)
        self.assertEqual(self.focus(), 'gameTile')
        held.add(Qt.Key_Right)
        QTest.qWait(900)  # Held long enough to repeat through the whole row.
        held.clear()
        self.assertEqual(self.window.property('page'), 0)
        self.assertNotIn(self.focus(), ('gameTile', 'navPage1'))
        self.backend.play()
        QTest.qWait(60)
        self.assertEqual(log, ['open', 'close'])
        navigation.close()

    def test_each_action_plays_one_matching_sound(self):
        heard = []
        self.window.soundRequested.connect(heard.append)

        def after(*keys):
            heard.clear()
            self.press(*keys)
            return list(heard)
        self.assertEqual(after('Up'), ['move'])
        self.assertEqual(after('Right'), ['move'])
        self.assertEqual(after('Return'), ['select'])
        self.assertEqual(after('Down'), ['move'])  # The category also opens, without a second sound.
        self.assertEqual(after('Right'), ['move'])
        self.assertEqual(after('Return'), ['select'])
        self.assertEqual(after('Down'), ['move'])
        self.assertEqual(after('Escape'), ['back'])
        self.assertEqual(after('Escape'), ['back'])
        self.assertEqual(after('Down', 'Down', 'Down'), ['move'])  # Nothing below the cards.
        self.window.findChild(QObject, 'moreButton').forceActiveFocus()
        self.assertEqual(after('Return'), ['select'])
        self.assertEqual(after('Down', 'Down'), ['move', 'move'])
        self.assertEqual(after('Escape'), ['back'])
        heard.clear()
        self.backend._notice('falha', True)
        QTest.qWait(30)
        self.assertEqual(heard, ['error'])
        self.window.findChild(QObject, 'playButton').forceActiveFocus()
        self.assertEqual(after('Return'), ['launch'])

    def test_sounds_respect_the_switch_and_free_the_output(self):
        log = []

        class Speaker:
            def __init__(self):
                log.append('open')

            def play(self, samples):
                log.append(len(samples))

            def close(self):
                log.append('close')

        sounds = MenuSounds(self.window, self.backend, Speaker)
        self.press('Up')
        self.assertEqual(log, ['open', len(synthesize('move'))])
        self.backend.setMenuSounds(False)
        self.press('Right')
        self.assertEqual(len(log), 2)
        sounds.close()
        self.assertEqual(log[-1], 'close')

        def unavailable():
            log.append('tried')
            raise OSError('no output')
        self.backend.setMenuSounds(True)
        MenuSounds(self.window, self.backend, unavailable)
        self.press('Left', 'Right')
        self.assertEqual(log.count('tried'), 1)
        for name in SOUNDS:
            samples = synthesize(name)
            self.assertTrue(0 < max(map(abs, samples)) < 12000, name)
            self.assertLess(abs(samples[-1]), 50, name)

    def test_missing_controller_library_is_silent(self):
        def unavailable():
            raise OSError('no SDL3')
        navigation = GamepadNavigation(self.window, self.backend, unavailable)
        QTest.qWait(40)
        self.assertFalse(navigation._timer.isActive())


if __name__ == '__main__':
    unittest.main()
