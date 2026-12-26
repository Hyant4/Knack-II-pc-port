# SPDX-License-Identifier: GPL-2.0-or-later
"""Lazy Qt entrypoint with a clear dependency error and finite smoke mode."""
from __future__ import annotations

import argparse
import os
from pathlib import Path
import subprocess
import sys
from ..languages import BY_CODE, UI_LANGUAGES
# Loaded up front: once an update swaps the executable, a frozen app cannot import from it.
from ..app_update import LAUNCHER
from ..paths import project_root


def _configure_cli_streams():
    """Keep CLI help/errors UTF-8 when Windows redirects standard streams."""
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding='utf-8', errors='replace')
        except (AttributeError, OSError):
            pass


def restart_launcher():
    """Open the installed launcher again with the same options, without starting the game."""
    # The new program must unpack its own files, not reuse this process's extraction.
    environment = {**os.environ, 'PYINSTALLER_RESET_ENVIRONMENT': '1'}
    subprocess.Popen([str(project_root() / LAUNCHER), *(value for value in sys.argv[1:] if value != '--play')],
                     cwd=project_root(), env=environment, close_fds=True)


def play_hidden(app, window, backend):
    """--play: keep the launcher hidden, close it with the game, show it when the user is needed."""
    from PySide6.QtCore import QTimer
    timer = QTimer(window)
    timer.setSingleShot(True)  # Decide after the backend has finished handling the change.

    def leave():
        if not window.isVisible() and backend.requestClose():
            app.quit()

    def decide():
        if window.isVisible() or backend.validating or backend.state in ('STARTING', 'RUNNING', 'STOPPING'):
            return
        if backend.notificationError or backend.state == 'FAILED':
            window.show()
            window.raise_()
            window.requestActivate()
        elif backend.state == 'FINISHED':
            leave()

    timer.timeout.connect(decide)
    backend.changed.connect(lambda: timer.start(0))
    backend.closeReady.connect(leave)
    return leave


def create_window(backend=None, *, visible=True):
    from shiboken6 import isValid
    from PySide6.QtCore import QUrl
    from PySide6.QtGui import QFont, QFontDatabase, QGuiApplication, QIcon
    from PySide6.QtQml import QQmlApplicationEngine
    from .backend import Backend
    from ..identity import set_launcher_app_id, identity_assets

    set_launcher_app_id()

    # Windows' offscreen platform does not enumerate system fonts. Register the
    # installed files explicitly; no font is copied or downloaded.
    if os.name == 'nt':
        fonts = Path(os.environ.get('WINDIR', 'C:/Windows')) / 'Fonts'
        filenames = ('segoeui.ttf', 'seguisb.ttf', 'seguisym.ttf', 'consola.ttf')
        if os.environ.get('QT_QPA_PLATFORM') == 'offscreen':
            filenames += ('msyh.ttc', 'msyhbd.ttc', 'simsun.ttc')
        for filename in filenames:
            path = fonts / filename
            if path.is_file():
                QFontDatabase.addApplicationFont(str(path))
        QGuiApplication.instance().setFont(QFont('Segoe UI', 10))
    backend = backend if backend is not None else Backend()
    icon = identity_assets() / 'Knack.ico'
    QGuiApplication.instance().setWindowIcon(QIcon(str(icon)) if icon.is_file() else QIcon())
    engine = QQmlApplicationEngine()
    motion_allowed = False
    if os.name == 'nt':
        import ctypes
        enabled = ctypes.c_int(0)
        # Read the Windows client-area animation preference. Failure stays static.
        if ctypes.windll.user32.SystemParametersInfoW(0x1042, 0, ctypes.byref(enabled), 0):
            motion_allowed = bool(enabled.value)
    engine.rootContext().setContextProperty('launcherMotionAllowed', motion_allowed)
    from ..paths import display_version
    engine.rootContext().setContextProperty('launcherVersion', display_version())
    from .i18n import Translator
    translator = Translator(backend.uiLanguage)
    app = QGuiApplication.instance()
    app.installTranslator(translator)
    # Keep translator alive for the engine; translations update existing bindings.
    engine._knack_translator = translator
    def retranslate():
        translator.locale = backend.uiLanguage
        engine.retranslate()
    backend.uiLanguageChanged.connect(retranslate)
    def remove_translator():
        from shiboken6 import isValid
        if isValid(translator) and isValid(app):
            app.removeTranslator(translator)
    engine.destroyed.connect(remove_translator)
    engine.setInitialProperties({'backend': backend, 'visible': visible})
    engine.load(QUrl.fromLocalFile(str(Path(__file__).with_name('Main.qml'))))
    if not engine.rootObjects():
        backend.shutdown()
        raise RuntimeError('Não foi possível carregar a interface QML do Knack II.')
    return engine, engine.rootObjects()[0], backend


def main(argv=None):
    _configure_cli_streams()
    parser = argparse.ArgumentParser(description='Knack II — launcher F3B. Toda abertura revalida o dump.')
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--demo', action='store_true', help='Demonstração F3A, sem processos reais.')
    mode.add_argument('--real', action='store_true',
                      help='Supervisor oficial (padrão); sem --play, requer clicar em Jogar.')
    parser.add_argument('--language', choices=tuple(BY_CODE),
                        help='Launcher and game language (use en-US for English).')
    parser.add_argument('--ui-language', choices=UI_LANGUAGES,
                        help='Launcher language for this run, independent of the game language.')
    parser.add_argument('--experimental-build', action='store_true',
                        help='Testar o executável 01.01 experimental com perfil e saves separados.')
    parser.add_argument('--play', action='store_true',
                        help='Pede início direto somente após revalidar uma instalação já validada.')
    parser.add_argument('--data-dir', type=Path, help='Dados persistentes; Windows: %%LOCALAPPDATA%%/KnackII-PC; Linux: $XDG_DATA_HOME/knack-ii-pc (ou ~/.local/share/knack-ii-pc).')
    parser.add_argument('--offscreen', action='store_true', help='Renderização Qt sem janela visível.')
    parser.add_argument('--quit-after-ms', type=int, default=0, help='Fechar após N ms, para smoke finito.')
    parser.add_argument('--screenshot', type=Path, help='Salvar captura PNG da interface antes de fechar.')
    args = parser.parse_args(argv)
    # Startup failures also follow the saved UI choice, even when Qt cannot load.
    from ..config import load_launcher_settings
    from ..storage import application_data_root
    from .i18n_errors import translate_error
    saved = load_launcher_settings((args.data_dir or application_data_root()) / 'launcher_settings.json')
    locale = args.ui_language or saved.get('ui_language') or args.language or saved.get('language') or 'pt-BR'
    def startup_message(text):
        return translate_error(locale, text) or text
    if args.quit_after_ms < 0:
        parser.error(startup_message('--quit-after-ms deve ser >= 0'))
    if args.screenshot and not args.quit_after_ms:
        parser.error(startup_message('--screenshot requer --quit-after-ms'))
    if args.demo and args.experimental_build:
        parser.error(startup_message('--experimental-build requer o launcher real'))
    if args.demo and args.play:
        parser.error(startup_message('--play não está disponível na demonstração'))
    if args.offscreen:
        os.environ['QT_QPA_PLATFORM'] = 'offscreen'
        os.environ.setdefault('QT_QUICK_BACKEND', 'software')
    try:
        from PySide6.QtCore import QTimer
        from PySide6.QtGui import QGuiApplication
        from PySide6.QtQuickControls2 import QQuickStyle
    except ImportError:
        print(startup_message('Qt/PySide6 indisponível. Instale PySide6-Essentials>=6.7 no ambiente Python do projeto. '
                              'Nenhum jogo foi iniciado.'), file=sys.stderr)
        return 2
    QQuickStyle.setStyle('Basic')
    app = QGuiApplication.instance() or QGuiApplication([sys.argv[0]])
    app.setApplicationName('Knack II PC — Demonstração' if args.demo else 'Knack II PC')
    app.setOrganizationName('Knack2-PC')
    app.setQuitOnLastWindowClosed(True)
    try:
        from .backend import Backend
        from .real import RealBackend
        backend = Backend() if args.demo else RealBackend(data_dir=args.data_dir, auto_play=args.play,
                                                                       experimental_build=args.experimental_build,
                                                                       initial_language=args.language,
                                                                       initial_ui_language=args.ui_language)
        if args.demo and args.language is not None:
            backend.setLanguage(args.language)
        if args.demo and args.ui_language is not None:
            backend.setUiLanguage(args.ui_language)
        engine, window, backend = create_window(backend, visible=not args.play)
    except RuntimeError as error:
        print(startup_message(str(error)), file=sys.stderr)
        return 3
    app.aboutToQuit.connect(backend.shutdown)
    leave = play_hidden(app, window, backend) if args.play else None
    if not args.demo:
        QTimer.singleShot(0, backend.autoValidateSavedDump)
        QTimer.singleShot(0, backend.loadGpuDevices)
        QTimer.singleShot(0, backend.launcherUpdate.checkAtStartup)
        if not args.offscreen:
            from .gamepad import GamepadNavigation
            from .sounds import MenuSounds
            app.aboutToQuit.connect(GamepadNavigation(window, backend).close)
            app.aboutToQuit.connect(MenuSounds(window, backend).close)
        backend.launcherUpdate.restartReady.connect(window.close)
    capture_failed = []

    def finish():
        if args.screenshot and not window.grabWindow().save(str(args.screenshot)):
            print(startup_message('Falha ao salvar screenshot.'), file=sys.stderr)
            capture_failed.append(True)
        window.close()
        if leave:
            leave()

    if args.quit_after_ms:
        QTimer.singleShot(args.quit_after_ms, finish)
    try:
        code = app.exec()
    finally:
        backend.shutdown()
        del engine
    if not args.demo and backend.launcherUpdate.restart_requested:
        restart_launcher()
    return 4 if capture_failed else code
