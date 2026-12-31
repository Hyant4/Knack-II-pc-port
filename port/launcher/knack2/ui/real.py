# SPDX-License-Identifier: GPL-2.0-or-later
"""F3B presentation model, using the Knack II supervisor without guest changes."""
from __future__ import annotations

from itertools import islice
from pathlib import Path
import os
import queue
import subprocess
import threading
import uuid
from functools import partial
from ..validator import default_profile_path, validate_knack2_dump, UNVERIFIED_WARNING

from PySide6.QtCore import Property, QTimer, Signal, Slot, QUrl, Qt
from PySide6.QtGui import QDesktopServices, QGuiApplication

from .. import config, fsr4_amd, pkg_update
from ..gpu_presets import matching_gpu_preset, gpu_settings_for_preset, RX580_PRESET
from ..gtx1060_diagnostics import PRESET as GTX1060_PRESET, validate_mode as validate_gtx1060_mode
from ..runner import KnackRunner, RunnerState
from ..discord_rpc import DiscordPresence
from ..languages import BY_CODE, REGION_LANGUAGES, UI_LANGUAGES
from ..identity import runtime_path
from ..storage import application_data_root, profile_user
from ..paths import external_process_environment, project_root
from .backend import Backend, DEFAULTS, MAX_LINE, MAX_ROWS
from .launcher_update import LauncherUpdateController
from .update import UpdateController

ROOT = project_root()
LOG_HEAD_LINES = 120  # build, settings, GPU and driver
P2_USER_ID = 4099
VALIDATION_RECORD_SCHEMA = 1
# Existing B2-F2C profile, already compiled into the verified COOP-05 artifact.
AUDIO_PROFILE = ('# Knack II audio baseline: COOP-05 / B2-F2C\n'
                 'ngs2_atrac9_hle=1\nngs2_render_mix=1\nngs2_audio_diag=1\n'
                 'ngs2_b2f2a_stable_cohort=0\nngs2_b2f2c_zero_matrix_bypass=1')
LABELS = {'IDLE': 'Pronto', 'STARTING': 'Iniciando sessão', 'RUNNING': 'Supervisor ativo',
          'STOPPING': 'Encerrando sessão', 'FINISHED': 'Sessão encerrada', 'FAILED': 'Falha na sessão'}


def list_gpu_devices(runtime):
    """GPUs in TLG_GPU_ID order; empty when the packaged tool is absent or fails."""
    tool = runtime.with_name('tlg-gpu-capabilities' + runtime.suffix)
    if not tool.is_file():
        return []
    try:
        result = subprocess.run([str(tool), '--list'], stdin=subprocess.DEVNULL, capture_output=True,
                                encoding='utf-8', errors='replace', timeout=15, check=True,
                                env=external_process_environment(),
                                creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0)
    except (OSError, subprocess.SubprocessError):
        return []
    rows = [line.split('\t') for line in result.stdout.splitlines()]
    return [{'id': row[0], 'name': f'{row[0]}: {row[1]}'} for row in rows if len(row) >= 2 and row[0].isdecimal()]


class RealBackend(Backend):
    sessionChanged = Signal()
    closeReady = Signal()
    _stateTokenArrived = Signal(str, object, str, str)
    _gpuDevicesArrived = Signal(object)
    _fsr4Arrived = Signal(str)

    def __init__(self, *, data_dir=None, session_factory=KnackRunner, auto_play=False,
                 experimental_build=False, initial_language=None, initial_ui_language=None, **kwargs):
        if initial_language is not None and initial_language not in BY_CODE:
            raise ValueError('Idioma inicial inválido')
        self._experimental_build = bool(experimental_build)
        if self._experimental_build:
            kwargs['validate_dump'] = partial(validate_knack2_dump,
                profile_path=default_profile_path(experimental_build=True))
        else:
            kwargs.setdefault('validate_dump', partial(validate_knack2_dump, allow_unverified=True))
        super().__init__(**kwargs)
        self._real_mode = True
        self._workspace.cleanup()
        self.workspace = Path(data_dir if data_dir is not None else application_data_root()).resolve()
        if self._experimental_build:
            self.workspace /= 'experimental-build'
            self._installation += ' · Experimental'
        self._session_factory = session_factory
        self._fsr4_thread = None
        self._fsr4Arrived.connect(self._fsr4_finished)
        self._players = 1
        self._available_languages = ()
        self._operation = None
        self._results = queue.Queue()
        self._closing = False
        self._generation = ''
        self._stop_completed = False
        self._session_settings = None  # (INI path, values written) of the session not yet read back
        self._out = None
        self._log_path = None
        self._supervisor_stream = None
        self._log_error_reported = False
        self._stream_lock = threading.Lock()
        self._runner = None
        self._dump_guard = None
        self._updates = UpdateController(self)
        self._launcher_update = LauncherUpdateController(self)
        self._request_auto_play = bool(auto_play)
        self._auto_play_record = None
        self.changed.connect(self.sessionChanged.emit)
        self._presence = DiscordPresence()
        self.changed.connect(self._sync_presence)
        self._stateTokenArrived.connect(self._apply_token_state, Qt.QueuedConnection)
        self._gpuDevicesArrived.connect(self._apply_gpu_devices, Qt.QueuedConnection)
        self._metadata = ''
        self._notification = 'Selecione e valide seu dump. O jogo inicia somente ao clicar em Jogar.'
        saved = config.load_launcher_settings(self.workspace / 'launcher_settings.json')
        self._game_dir = str(saved.get('game_dir', ''))
        self._saved_validation = self._load_validation_record(saved.get('validation'))
        self._language = initial_language if initial_language is not None else saved.get('language', 'pt-BR')
        if not isinstance(self._language, str) or self._language not in BY_CODE:
            self._language = 'pt-BR'
        self._discord_presence = saved.get('discord_presence') is not False
        ui_language = initial_ui_language or saved.get('ui_language')
        if ui_language in UI_LANGUAGES:
            self._ui_language = ui_language
        self._menu_sounds = saved.get('menu_sounds') is not False
        # Restore only an explicitly saved launcher preference, never a guest user ID.
        players = saved.get('players')
        if type(players) is int and players in (1, 2):
            self._players = players
        for key, value in saved.get('settings', {}).items() if isinstance(saved.get('settings'), dict) else ():
            try:
                if key in DEFAULTS:
                    self._settings[key] = config.sanitize_and_validate_key_value(key, value)[1]
            except ValueError:
                pass
        selected = saved.get('gpu_preset')
        raw_settings = saved.get('settings') if isinstance(saved.get('settings'), dict) else {}
        if selected == RX580_PRESET:
            # Migrate only a previously explicit RX preset, never a lone stale merge flag.
            if 'rx580_preset' not in raw_settings and self._settings['barrier_merge'] == '1':
                self._settings['rx580_preset'] = '1'
        else:
            self._settings = gpu_settings_for_preset(self._settings, None)
        if isinstance(selected, str) and selected != 'custom' and matching_gpu_preset(self._settings, selected) == selected:
            self._selected_gpu_preset = selected
        self._settings = gpu_settings_for_preset(self._settings, self.gpuPresetId)
        if self.gpuPresetId == GTX1060_PRESET:
            try:
                self._gtx1060_diagnostic = validate_gtx1060_mode(saved.get('gtx1060_diagnostic', 'off'))
            except ValueError:
                pass

    @staticmethod
    def _canonical_game_dir(path):
        return str(Path(path).resolve()) if path else ''

    @staticmethod
    def _load_validation_record(value):
        if not isinstance(value, dict):
            return None
        required = ('schema', 'status', 'game_dir', 'title_id', 'version')
        if (value.get('schema') != VALIDATION_RECORD_SCHEMA or
                value.get('status') not in ('valid', 'unverified', 'invalid') or
                not all(isinstance(value.get(key), str) and value[key] for key in required[2:])):
            return None
        return {key: value[key] for key in required}

    def _validation_record(self, result, error):
        record = {
            'schema': VALIDATION_RECORD_SCHEMA,
            'status': 'invalid' if error else self._validation_state,
            'game_dir': self._canonical_game_dir(self._game_dir),
            'title_id': str((result or {}).get('title_id') or 'unknown'),
            'version': str((result or {}).get('version') or 'unknown'),
        }
        if error:
            record['detail'] = str(error)[:MAX_LINE]
        return record

    def _save_validation_record(self, result, error):
        record = self._validation_record(result, error)
        try:
            self._check_data_root()
            path = self._data_path('launcher_settings.json')
            saved = config.load_launcher_settings(path)
            saved['game_dir'] = self._game_dir
            saved['validation'] = record
            config.save_launcher_settings(saved, path=path)
            self._saved_validation = record
        except (OSError, ValueError) as exc:
            self._notice(f'Validação concluída, mas não foi possível registrar o resultado: {exc}', True)

    def _matches_saved_validation(self, record, result):
        return bool(record and record.get('status') == self._validation_state and
                    record.get('game_dir') == self._canonical_game_dir(self._game_dir) and
                    record.get('title_id') == str(result.get('title_id')) and
                    record.get('version') == str(result.get('version')))

    def _working(self):
        return self._operation is not None and self._operation.is_alive()

    players = Property(int, lambda self: self._players, notify=sessionChanged)
    outputText = Property(str, lambda self: str(self._out or self.workspace / 'single'), notify=sessionChanged)
    sessionDetails = Property(str, lambda self: self._metadata, notify=sessionChanged)
    captureDirectory = Property(str, lambda self: str(self._capture_session() / 'gtx1060-capture')
                                if self._capture_session() else '', notify=sessionChanged)

    def _state_label(self):
        return self._translate(LABELS[self._state])

    def _editable(self):
        return (not self._closed and not self._validating and not self._working() and
                not (getattr(self, '_updates', None) and self._updates.busy) and
                not (getattr(self, '_launcher_update', None) and self._launcher_update.busy) and
                self._state in ('IDLE', 'FINISHED', 'FAILED'))

    def _can_play(self):
        return (self.editable and not self._closing and self._validation_state in ('valid', 'unverified') and
                (self._runner is None or not self._runner.is_running))

    def _language_codes(self):
        return self._available_languages

    @Slot(str)
    def setUiLanguage(self, code):
        if self._closed or code not in UI_LANGUAGES:
            return
        super().setUiLanguage(code)
        self._remember('ui_language', self._ui_language)

    @Slot(bool)
    def setMenuSounds(self, enabled):
        if not self._closed:
            super().setMenuSounds(enabled)
            self._remember('menu_sounds', enabled)

    def _remember(self, key, value):
        try:
            self._check_data_root()
            path = self._data_path('launcher_settings.json')
            saved = config.load_launcher_settings(path)
            saved[key] = value
            config.save_launcher_settings(saved, path=path)
        except (OSError, ValueError) as error:
            self._notice(str(error), True)

    @Slot(bool)
    def setDiscordPresence(self, enabled):
        if self._closed:
            return
        super().setDiscordPresence(enabled)
        try:
            self._check_data_root()
            path = self._data_path('launcher_settings.json')
            saved = config.load_launcher_settings(path)
            saved['discord_presence'] = enabled
            config.save_launcher_settings(saved, path=path)
        except (OSError, ValueError) as error:
            self._notice(str(error), True)

    def _sync_presence(self):
        self._presence.show(self._discord_presence and self._state == 'RUNNING')

    def _on_validated(self, result):
        try:
            pkg_update.assert_playable(self._game_dir)
        except (OSError, ValueError) as error:
            self._validation_state = 'invalid'
            self._validation = str(error)
            self._notice(str(error), True)
            return
        if self._experimental_build and not self._unverified_version:
            self._installation += ' · Experimental'
            self._validation = 'Build experimental: arquivos conferidos; compatibilidade de jogo não verificada.'
        regional = (result.get('languages', ()) if self._validation_state == 'unverified'
                    else REGION_LANGUAGES.get(result.get('title_id'), ()))
        self._available_languages = tuple(code for code in regional
                                          if code in result.get('languages', regional))
        if not self._available_languages and self._validation_state != 'unverified':
            self._validation_state = 'invalid'
            self._validation = 'Nenhum idioma compatível encontrado no dump.'
        elif self._available_languages and self._language not in self._available_languages:
            regional = {'pt-BR': 'pt-PT', 'pt-PT': 'pt-BR', 'en-US': 'en-GB',
                        'en-GB': 'en-US', 'es-419': 'es-ES', 'es-ES': 'es-419'}
            fallback = next((code for code in (regional.get(self._language), 'en-US', 'en-GB')
                             if code in self._available_languages), self._available_languages[0])
            self.setLanguage(fallback)
        self.changed.emit()

    def _on_validation_finished(self, result, error, *, auto_play=False):
        if not error and self._validation_state == 'invalid':
            error = self._validation
        previous = self._auto_play_record
        self._auto_play_record = None
        self._save_validation_record(result, error)
        if not auto_play:
            return
        if error:
            self._notice('Não iniciou: a validação automática encontrou o erro acima.', True)
            return
        if self._matches_saved_validation(previous, result):
            QTimer.singleShot(0, self.play)
            return
        if previous is None:
            reason = ('este dump ainda não tinha uma validação salva antes desta abertura. '
                      'A validação atual foi concluída; clique em Jogar para confirmar.')
        else:
            reason = ('o dump validado anteriormente não é o mesmo título, versão ou pasta da instalação atual. '
                      'Revise o resultado e clique em Jogar para confirmar.')
        self._notice('Não iniciou automaticamente: ' + reason, True)

    def _can_stop(self):
        return not self._closed and (self._state in ('STARTING', 'RUNNING', 'STOPPING') or
                                    (self._runner is not None and self._runner.is_running))

    @Slot(int)
    def setPlayers(self, value):
        if self.editable and value in (1, 2):
            self._players = value
            self.changed.emit()

    @Slot(str)
    def selectFolder(self, text):
        if self.editable:
            self._available_languages = ()
            super().selectFolder(text)
            try:
                self._check_data_root()
                path = self._data_path('launcher_settings.json')
                saved = config.load_launcher_settings(path)
                saved['game_dir'] = self._game_dir
                config.save_launcher_settings(saved, path=path)
            except (OSError, ValueError) as error:
                self._notice(str(error), True)
            else:
                QTimer.singleShot(0, self.autoValidateSavedDump)

    @Slot()
    def validateFolder(self):
        if self.editable:
            self._available_languages = ()
            self._auto_play_record = None
            self._start_validation()

    @Slot()
    def autoValidateSavedDump(self):
        if self._closed or self._validating or self._updates.busy or not self._game_dir:
            if self._request_auto_play and not self._game_dir:
                self._notice('Não iniciou: nenhuma pasta de dump foi salva. Escolha uma pasta e valide-a primeiro.', True)
            return
        self._available_languages = ()
        auto_play = self._request_auto_play
        self._request_auto_play = False
        self._auto_play_record = dict(self._saved_validation) if auto_play and self._saved_validation else None
        self._start_validation(auto_play=auto_play)

    def _check_data_root(self):
        # This launcher has its own data root. Never write into dump or habitual saves.
        protected = [ROOT / 'out/knack2', ROOT / 'port/user']
        if self._game_dir:
            protected.append(Path(self._game_dir).resolve())
        for path in protected:
            path = path.resolve()
            if self.workspace.is_relative_to(path) or path.is_relative_to(self.workspace):
                raise ValueError('Área F3B sobrepõe dump ou dados habituais. Escolha outro --data-dir.')

    def _data_path(self, relative):
        path = (self.workspace / relative).resolve()
        if not path.is_relative_to(self.workspace):
            raise ValueError('Caminho de saída redirecionado para fora da área F3B.')
        return path

    @Slot()
    def saveSettings(self):
        if not self.editable:
            return
        try:
            self._check_data_root()
            settings = gpu_settings_for_preset(self._settings, self.gpuPresetId)
            config.update_knack2_ini(self._data_path('knack2.ini'), settings)
            path = self._data_path('launcher_settings.json')
            saved = config.load_launcher_settings(path)
            saved.update({'game_dir': self._game_dir, 'settings': settings,
                          'players': self._players,
                          'language': self._language, 'ui_language': self._ui_language,
                          'gpu_preset': self.gpuPresetId,
                          'gtx1060_diagnostic': self.gtx1060Diagnostic})
            config.save_launcher_settings(saved, path=path)
        except (OSError, ValueError) as error:
            self._notice(str(error), True)
        else:
            self._notice('Configurações salvas. Aplicação na próxima partida.')

    def post_log(self, source, line):
        if source == 'supervisor':
            with self._stream_lock:
                if self._supervisor_stream is not None:
                    try:
                        self._supervisor_stream.write(str(line) + '\n')
                        self._supervisor_stream.flush()
                    except OSError as error:
                        if not self._log_error_reported:
                            self._log_error_reported = True
                            self._results.put(('log', str(error)))
        super().post_log(source, line)

    def _post_session_log(self, token, source, line):
        if token == self._generation:
            self.post_log(source, line)

    @Slot(str, 'QVariant')
    def setSetting(self, key, value):
        super().setSetting(key, value)
        if key == 'upscaler':
            self._prepare_fsr4()

    def _prepare_fsr4(self):
        """Fetch AMD's official FSR 4 once; until then the game uses the built-in version."""
        if (self._closed or self._settings['upscaler'] != 'fsr4' or not fsr4_amd.missing() or
                (self._fsr4_thread and self._fsr4_thread.is_alive())):
            return

        def work():
            try:
                fsr4_amd.install()
                error = ''
            except (OSError, ValueError) as exc:
                error = str(exc) or type(exc).__name__
            if not self._closed:
                self._fsr4Arrived.emit(error)
        self._notice('Baixando o FSR 4 oficial da AMD (35 MB)…')
        self._fsr4_thread = threading.Thread(target=work, name='fsr4-amd', daemon=True)
        self._fsr4_thread.start()

    @Slot(str)
    def _fsr4_finished(self, error):
        if error:
            self._notice('FSR 4 oficial não baixado; o jogo usa a versão integrada.', True)
            self.post_log('launcher', 'FSR 4: ' + error)
        else:
            self._notice('FSR 4 oficial da AMD pronto. Vale a partir da próxima partida.')

    @Slot()
    def loadGpuDevices(self):
        def work():
            devices = list_gpu_devices(runtime_path(ROOT / 'port'))
            if not self._closed:
                self._gpuDevicesArrived.emit(devices)
        threading.Thread(target=work, name='gpu-devices', daemon=True).start()

    @Slot(object)
    def _apply_gpu_devices(self, devices):
        self._gpu_devices = devices
        self.gpuDevicesChanged.emit()

    @Slot(str, object, str, str)
    def _apply_token_state(self, token, state, session_id, error):
        if token == self._generation:
            self._apply_state(state, session_id, error)

    def _apply_state(self, state, session_id, error):
        if self._closed or self._stop_completed or (self._stop_requested and state in (RunnerState.STARTING, RunnerState.RUNNING)):
            return
        # Keep the launch reserved until a pending stop and worker cleanup complete.
        self._state = 'STOPPING' if self._stop_requested and self._working() else state.value
        self._session = session_id
        if error:
            self._notice(error, True)
        elif not self._stop_requested:
            self._notice(LABELS[self._state] + '.')
        if self._state in ('FINISHED', 'FAILED'):
            self._keep_game_settings()

    def _keep_game_settings(self):
        """The in-game menu saves into this session's INI: carry its changes to the next one."""
        if not self._session_settings:
            return
        (path, written), self._session_settings = self._session_settings, None
        try:
            saved_ini = config.load_knack2_ini(path)
            changes = {}
            for key in DEFAULTS:
                if key in written and key in saved_ini and saved_ini[key] != written[key]:
                    try:
                        changes[key] = config.sanitize_and_validate_key_value(key, saved_ini[key])[1]
                    except ValueError:
                        pass  # keep the launcher's value
            if not changes:
                return
            config.validate_graphics_settings({**self._settings, **changes})
            self._settings.update(changes)
            if self.gpuPresetId != self._selected_gpu_preset:
                self._selected_gpu_preset = None
                self._gtx1060_diagnostic = 'off'
            self._settings = gpu_settings_for_preset(self._settings, self.gpuPresetId)
            path = self._data_path('launcher_settings.json')
            saved = config.load_launcher_settings(path)
            saved.update({'settings': dict(self._settings), 'gpu_preset': self.gpuPresetId,
                          'gtx1060_diagnostic': self.gtx1060Diagnostic})
            config.save_launcher_settings(saved, path=path)
            config.update_knack2_ini(self._data_path('knack2.ini'), self._settings)
        except (OSError, ValueError) as error:
            self._notice(str(error), True)
        self.settingsChanged.emit()

    def _operate(self, kind, action):
        def work():
            try:
                action()
                error = ''
            except Exception as exc:
                error = str(exc) or type(exc).__name__
            self._results.put((kind, error))
        self._operation = threading.Thread(target=work, name='Knack2-SessionAction', daemon=True)
        self._operation.start()

    def _close_stream(self):
        with self._stream_lock:
            if self._supervisor_stream is not None:
                self._supervisor_stream.close()
                self._supervisor_stream = None

    @Slot()
    def play(self):
        if not self.canPlay:
            if self._validating:
                reason = 'a validação automática ainda está em andamento. Aguarde o resultado.'
            elif self._validation_state == 'invalid':
                reason = self._validation
            elif self._state in ('STARTING', 'RUNNING', 'STOPPING'):
                reason = 'já existe uma sessão em andamento.'
            else:
                reason = 'nenhuma instalação válida foi confirmada.'
            self._notice('Não iniciou: ' + reason, True)
            return
        try:
            self._check_data_root()
            pkg_update.assert_playable(self._game_dir)
            if not runtime_path(ROOT / 'port').is_file():
                raise ValueError('Runtime ausente: compile tlg-probe antes de jogar.')
            token = uuid.uuid4().hex
            out = self._data_path('coop-' + token if self._players == 2 else 'single')
            if self._players == 2 and (out.exists() or len(str(out / 'user').encode('utf-8')) >= 512):
                raise ValueError('Saída P2 precisa ser nova e ter caminho inferior a 512 bytes.')
            second_user = P2_USER_ID if self._players == 2 else None
            user = profile_user(self.workspace, self._players)
            if not user.is_relative_to(self.workspace) or len(str(user).encode('utf-8')) >= 512:
                raise ValueError('Caminho do perfil de saves inválido.')
            settings_file = self._data_path(Path('launch-configs') / (token + '.ini'))
            log = self._data_path(Path('logs') / (token + '-supervisor.log'))
            written = gpu_settings_for_preset(self._settings, self.gpuPresetId)
            config.update_knack2_ini(settings_file, written, header_comment=AUDIO_PROFILE)
            log.parent.mkdir(parents=True, exist_ok=True)
            previous = self._runner
            build_options = {'experimental_build': True} if self._experimental_build else {}
            diagnostic_options = ({'gtx1060_diagnostic': self.gtx1060Diagnostic}
                                  if self.gtx1060Diagnostic != 'off' else {})
            runner = self._session_factory(self._game_dir, timeout=0, out_dir=out,
                                          **diagnostic_options, **build_options,
                                          config_file=settings_file, local_users=self._players,
                                          language=self._language if self._available_languages else None,
                                          second_user=second_user,
                                          user_data=user,
                                          on_state_change=lambda state: self._stateTokenArrived.emit(
                                              token, state, runner.session_info.session_id, runner.error_message),
                                          on_log_line=lambda line: self._post_session_log(token, 'supervisor', line),
                                          on_guest_log_line=lambda line: self._post_session_log(token, 'guest', line))
        except (OSError, ValueError) as error:
            self._notice(str(error), True)
            return
        self._session_settings = (settings_file, written)
        self.clearLogs()
        self._prepare_fsr4()
        self._stop_requested = False
        self._stop_completed = False
        self._generation = token
        self._state, self._session = 'STARTING', ''
        self._out, self._log_path = out, log
        if self._validation_state == 'unverified':
            self._notice(UNVERIFIED_WARNING)
        else:
            self._notice('Preparando sessão pelo supervisor oficial. Aguarde os registros de execução.')

        def launch():
            if previous is not None:
                previous.close()  # Join old workers before replacing callback ownership.
            self._close_stream()
            self._supervisor_stream = log.open('w', encoding='utf-8')
            self._log_error_reported = False
            self._runner = runner
            guard = pkg_update.game_lock(self._game_dir)
            guard.__enter__()
            self._dump_guard = guard
            try:
                pkg_update.assert_playable(self._game_dir)
                runner.start()  # Never pass inherited runtime overrides; run.py filters them.
            except BaseException:
                self._dump_guard.__exit__(None, None, None)
                self._dump_guard = None
                raise
        self._operate('start', launch)

    @Slot()
    def stop(self):
        if not self.canStop:
            return
        self._stop_requested = True
        self._state = 'STOPPING'
        self._notice('Encerramento solicitado. Aguardando supervisor e processo do jogo.')
        if not self._working():
            def cancel():
                if self._runner is not None:
                    self._runner.stop()
                    self._runner.close()
                self._close_stream()
            self._operate('stop', cancel)

    @Slot()
    def _drain(self):
        super()._drain()
        if self._closed:
            return
        if not self._working():
            if self._dump_guard is not None and (self._runner is None or not self._runner.is_running):
                self._dump_guard.__exit__(None, None, None)
                self._dump_guard = None
            while not self._results.empty():
                kind, error = self._results.get_nowait()
                if kind == 'log':
                    self._notice('Falha ao gravar log do supervisor: ' + error, True)
                    continue
                self._operation = None
                if error:
                    # Do not discard a live runner, unblock launch, or close the window on stop failure.
                    self._closing = False
                    self._state = 'STOPPING' if kind == 'stop' or (self._runner and self._runner.is_running) else 'FAILED'
                    self._notice(error, True)
                    self._stop_requested = False
                elif kind == 'stop':
                    self._state = 'FINISHED'
                    self._stop_completed = True
                    self._stop_requested = False
                    self._keep_game_settings()
                    self._notice('Sessão encerrada por solicitação. Logs e saída preservados.')
                self.changed.emit()
            if self._stop_requested:
                self.stop()
            elif self._closing:
                self.closeReady.emit()
        if self._runner is not None:
            info = self._runner.session_info
            details = (self._translate('Sessão ambígua; consulte a saída do supervisor.') if info.is_ambiguous else
                       f'{info.current_executable or self._translate("Preparação")} · PID {self._runner.pid or "—"} · '
                       f'{self._translate("Código")} {self._runner.exit_code if self._runner.exit_code is not None else "—"}\n'
                       f'{self._translate("Logs do supervisor")}: {self._log_path}\n'
                       f'{self._translate("Logs do jogo")}: {info.session_dir or self._translate("aguardando sessão")}')
            if details != self._metadata or self._session != info.session_id:
                self._metadata, self._session = details, info.session_id
                self.changed.emit()

    @Slot()
    def openLogs(self):
        directory = self._out if self._out and self._out.is_dir() else self.workspace / 'logs'
        if not directory.is_dir() or not QDesktopServices.openUrl(QUrl.fromLocalFile(str(directory))):
            self._notice('Não foi possível abrir a pasta de logs.', True)

    def _capture_session(self):
        if self._runner is None or self._runner.session_info.is_ambiguous:
            return None
        session = self._runner.session_info.session_dir
        if session is None or self._out is None:
            return None
        session = Path(session).resolve()
        capture = (session / 'gtx1060-capture').resolve()
        if (not session.is_relative_to(self.workspace) or not session.is_relative_to(self._out.resolve())
                or capture.parent != session or not capture.is_dir()):
            return None
        return session

    @Slot()
    def openCaptureFolder(self):
        # Open the session root so the ZIP includes its metadata/logs as well as the images.
        directory = self._capture_session()
        if directory is None or not QDesktopServices.openUrl(QUrl.fromLocalFile(str(directory))):
            self._notice('Captura ainda indisponível. Inicie o modo de captura e pressione F11 na cena afetada.', True)

    def _guest_log_head(self):
        # A full model has dropped the start of the log, which names the build, settings and GPU.
        path = self._runner.session_info.active_log_path if self._runner is not None else None
        if path is None or len(self.guest_model.lines) < MAX_ROWS:
            return ''
        try:
            with open(path, encoding='utf-8', errors='replace') as log:
                return ''.join(line.rstrip('\n')[:MAX_LINE] + '\n' for line in islice(log, LOG_HEAD_LINES)) + '[...]\n'
        except OSError:
            return ''

    @Slot()
    def copyLogs(self):
        QGuiApplication.clipboard().setText(f'Knack II / F3B / {self.sessionId}\n{self._metadata}\n\nSupervisor\n' +
                                          '\n'.join(self.supervisor_model.lines) + '\n\n' + self._translate('Jogo') + '\n' +
                                          self._guest_log_head() + '\n'.join(self.guest_model.lines))
        self._notice('Logs copiados.')

    @Slot(result=bool)
    def requestClose(self):
        if self._updates.busy or self._launcher_update.busy:
            self._closing = True
            self._updates.cancel()
            self._launcher_update.cancel()
            return False
        if self._working() or self._state in ('STARTING', 'RUNNING', 'STOPPING'):
            self._closing = True
            self.stop()
            return False
        self.shutdown()
        return True

    @Slot()
    def shutdown(self):
        if self._closed:
            return
        if not self._updates.close() or not self._launcher_update.close():
            self._closing = True
            return
        # QML defers closing while an action runs. Never drop ownership of a live session.
        if self._working() or (self._runner is not None and self._runner.is_running):
            self._closing = True
            self.stop()
            return
        if self._runner is not None:
            self._runner.close()
        if self._dump_guard is not None:
            self._dump_guard.__exit__(None, None, None)
            self._dump_guard = None
        self._close_stream()
        self._closed = True
        self._validation_cancel.set()
        self._timer.stop()
