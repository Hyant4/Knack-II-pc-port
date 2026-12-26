#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
"""Prepare and supervise Knack 2's original executables on Windows or Linux."""
import argparse
from contextlib import ExitStack
import hashlib
import json
import os
from pathlib import Path
import signal
import struct
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parent
PORT = ROOT / 'port'
sys.path.insert(0, str(PORT / 'scripts'))
sys.path.insert(0, str(ROOT))
import prepare
import link_modules
import content_profile
from port.launcher.knack2.languages import BY_CODE, discover_languages, language_environment
from port.launcher.knack2.identity import game_identity_environment, runtime_path
from port.launcher.knack2.storage import application_data_root, user_data_lock
from port.launcher.knack2.gtx1060_diagnostics import MODES as GTX1060_MODES, create_environment as gtx1060_environment
from port.launcher.knack2.gtx1060_diagnostics import require_capture_runtime
from port.launcher.knack2.config import (load_knack2_ini, sanitize_and_validate_key_value,
                                       validate_graphics_settings, gpu_diagnostic_environment,
                                       GPU_DIAGNOSTIC_ENV)
from port.launcher.knack2.validator import (default_profile_path, load_profile, profile_id, SUPPORTED_PROFILES,
                                          CHINESE_PROFILE, UNVERIFIED_LAYOUT, UNVERIFIED_WARNING,
                                          KnackHashMismatchError, KnackVersionMismatchError, validate_knack2_dump,
                                          executable_layout_for_hash, validate_executable_layout)


def digest(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def validate_game(game, profile):
    values = prepare.load_sfo(game / 'sce_sys/param.sfo')
    if (values.get('TITLE_ID'), values.get('APP_VER')) != (profile['title_id'], profile['version']):
        raise ValueError(f"This profile requires {profile['title_id']} version {profile['version']}")
    executable_hashes = {}
    for name, expected in profile['executables'].items():
        actual = digest(prepare.executable_path(game, name))
        executable_hashes[name] = actual
        if name == 'game.elf':
            values = {**values, 'executable_layout': executable_layout_for_hash(profile, actual),
                      'game_elf_sha256': actual}
        elif actual != expected:
            raise KnackHashMismatchError(f'{name}: SHA-256 differs from the supported dump')
    for name in {m for modules in profile['modules'].values() for m in modules}:
        link_modules.module(game / 'sce_module' / name)
    return {**values, 'executable_hashes': executable_hashes}


NGS2_MODULE = 'libSceNgs2.sprx'
NGS2_EXECUTABLE = 'game.elf'  # the only executable importing sceNgs2*


def ngs2_module():
    """The console firmware's NGS2 (audio mixer), which no game dump carries.

    Only used with --firmware-ngs2 (explicit opt-in on any platform; the default
    keeps the runtime's own NGS2). Searched in $KNACK2_SYSTEM_MODULES, firmware/
    (ignored by git) and shadPS4's sys_modules; None when absent.
    """
    folders = [Path(os.environ['KNACK2_SYSTEM_MODULES'])] if os.environ.get('KNACK2_SYSTEM_MODULES') else []
    folders += [ROOT / 'firmware', ROOT / 'firmware/sys_modules', Path.home() / '.local/share/shadPS4/sys_modules',
                Path.home() / '.var/app/net.shadps4.shadPS4/data/shadPS4/sys_modules']
    for folder in folders:
        path = folder / NGS2_MODULE
        if path.is_file():
            link_modules.module(path)  # a readable SELF/ELF module, or raise
            return path.resolve()
    return None


def with_system_modules(profile, ngs2):
    """Profile copy that also links the firmware NGS2 (absolute path) into its executable."""
    if ngs2 is None:
        return profile
    modules = {name: list(names) for name, names in profile['modules'].items()}
    modules[NGS2_EXECUTABLE].append(str(ngs2))
    return {**profile, 'modules': modules}


def prepare_image(game, profile, executable, out, *, executable_layout=None):
    if executable_layout == UNVERIFIED_LAYOUT:
        hashes = profile['executables']
        identity = f'{profile["title_id"]}-{profile["version"]}:{hashes["eboot.bin"]}:{hashes["game.elf"]}'
        dump_key = hashlib.sha256(identity.encode('ascii')).hexdigest()
        cache = out / 'unverified' / dump_key
    else:
        selected_profile = profile_id(profile)
        # Preserve the original American cache path.
        cache = out if selected_profile == 'CUSA08014-01.01' else out / selected_profile
        layout = validate_executable_layout(selected_profile, executable_layout)
        if layout != validate_executable_layout(selected_profile):
            cache = out / selected_profile / layout
    folder = cache / executable.replace('.', '_')
    folder.mkdir(parents=True, exist_ok=True)
    modules = profile['modules'][executable]
    fingerprint = {name: digest(path) for name, path in [
        ('executable', game / executable), ('prepare', PORT / 'scripts/prepare.py'),
        ('linker', PORT / 'scripts/link_modules.py'), ('sfo', game / 'sce_sys/param.sfo'),
        *[(name, game / 'sce_module' / name) for name in modules]]}
    marker = folder / 'prepared.json'
    cached = marker.is_file() and json.loads(marker.read_text()) == fingerprint
    if not cached or not all((folder / name).is_file() for name in ('boot-linked.bin', 'analysis.json', 'link.json')):
        prepare.prepare(game, folder, executable)
        link_modules.link(game, folder, modules, executable)
        marker.write_text(json.dumps(fingerprint, indent=2), encoding='utf-8')
    content_profile.prepare(game, folder)
    return folder


def require_runtime_layout(probe, layout, *, chinese_profile=False):
    """Check that the runtime implements the code mode before image preparation."""
    try:
        result = subprocess.run([str(probe), '--cpu-features'], capture_output=True, text=True,
                                encoding='utf-8', errors='replace', timeout=10, check=False)
    except (OSError, subprocess.TimeoutExpired) as error:
        raise ValueError('Não foi possível conferir suporte do runtime ao layout do executável') from error
    lines = result.stdout.splitlines()
    if layout == UNVERIFIED_LAYOUT:
        if result.returncode != 0 or 'KNACK2_UNVERIFIED_DUMPS_V1=1' not in lines:
            raise ValueError('Atualize o runtime para executar dumps ainda não validados.')
        return
    prefix = 'KNACK2_EXECUTABLE_LAYOUTS_V1='
    supported = {item for line in lines if line.startswith(prefix)
                 for item in line[len(prefix):].split(',')}
    if chinese_profile and (result.returncode != 0 or
                            f'KNACK2_CHINESE_PROFILE_V1={CHINESE_PROFILE}' not in lines):
        raise ValueError(f'Runtime instalado não oferece suporte ao perfil {CHINESE_PROFILE}. '
                         'Use um runtime correspondente ao launcher atualizado.')
    if result.returncode != 0 or layout not in supported:
        raise ValueError('Runtime instalado não oferece suporte a esta variante de game.elf. '
                         'Use um runtime correspondente ao launcher atualizado.')


def read_exec_request(path, profile):
    data = path.read_bytes()
    if len(data) > 270000 or data[:8] != b'K2EXEC01':
        raise ValueError('invalid LoadExec request')
    pos = 8
    def number():
        nonlocal pos
        value, = struct.unpack('<I', prepare.span(data, pos, 4))
        pos += 4
        return value
    def string():
        nonlocal pos
        n = number()
        if n > 4096:
            raise ValueError('LoadExec argument exceeds limit')
        value = prepare.span(data, pos, n).decode('utf-8')
        pos += n
        if '\0' in value:
            raise ValueError('NUL in LoadExec argument')
        return value
    guest = string()
    if not guest.startswith('/app0/') or guest[6:] not in profile['executables']:
        raise ValueError('LoadExec target is outside this profile')
    count = number()
    if count >= 64:
        raise ValueError('too many LoadExec arguments')
    args = [string() for _ in range(count)]
    if pos != len(data):
        raise ValueError('trailing LoadExec data')
    return guest[6:], args


def p2_user_id(value):
    if not value or any(c not in '0123456789' for c in value):
        raise argparse.ArgumentTypeError('P2 ID must contain decimal digits only')
    # Bound conversion before int() so arbitrarily long arguments fail predictably.
    digits = value.lstrip('0') or '0'
    if len(digits) > 10 or not 2 <= int(digits) <= 2147483647:
        raise argparse.ArgumentTypeError('P2 ID must be between 2 and 2147483647')
    return int(digits)


def local_user_environment(local_users, second_user):
    if type(local_users) is not int or local_users not in (1, 2):
        raise ValueError('--local-users must be 1 or 2')
    if local_users == 1:
        if second_user is not None:
            raise ValueError('--p2-user-id requires --local-users 2')
        return {}
    if type(second_user) is not int or not 2 <= second_user <= 2147483647:
        raise ValueError('--local-users 2 requires a P2 ID between 2 and 2147483647')
    return {'TLG_LOCAL_USERS': '2', 'TLG_LOCAL_P2_USER_ID': str(second_user)}


def runtime_environment(out, *, pad_file=None, capture_dir=None, local_users=1, second_user=None,
                        config_file=None, language=None, profile='CUSA08014-01.01', executable_layout=None,
                        vulkan_validation='off', ngs2=False):
    if vulkan_validation not in ('off', 'core', 'sync'):
        raise ValueError('Unsupported Vulkan validation mode')
    unverified = profile == executable_layout == UNVERIFIED_LAYOUT
    if not unverified:
        if profile not in SUPPORTED_PROFILES:
            raise ValueError('Unsupported Knack II runtime profile')
        executable_layout = validate_executable_layout(profile, executable_layout)
    users = local_user_environment(local_users, second_user)
    locale = language_environment(language)
    if config_file is not None:
        config_file = Path(config_file).resolve()
        if not config_file.is_file():
            raise ValueError('--config must name an existing INI file')
    settings_path = config_file if config_file is not None else Path(out) / 'knack2.ini'
    settings = load_knack2_ini(settings_path) if settings_path.is_file() else {}
    validate_graphics_settings(settings)
    antialiasing = sanitize_and_validate_key_value('antialiasing', settings.get('antialiasing', 'native'))[1]
    readbacks = sanitize_and_validate_key_value('gpu_readbacks', settings.get('gpu_readbacks', '2'))[1]
    eager = sanitize_and_validate_key_value('eager_readback', settings.get('eager_readback', '0'))[1]
    preload = sanitize_and_validate_key_value('shader_preload', settings.get('shader_preload', '1'))[1]
    upscaler = sanitize_and_validate_key_value('upscaler', settings.get('upscaler', 'off'))[1]
    preset = sanitize_and_validate_key_value('preset', settings.get('preset', '0'))[1]
    internal = sanitize_and_validate_key_value('internal_resolution',
                                              settings.get('internal_resolution', 'auto'))[1]
    # Old launchers' title-specific overrides must not bleed into this profile.
    env = {k: v for k, v in os.environ.items()
           if k == 'TLG_TOGGLE_FILE' or not k.startswith(('TLG_', 'ISS_', 'GR2_', 'GOW3_', 'BB_'))}
    if sys.platform == 'win32':
        toolchain = Path(env.get('MSYS2_ROOT') or Path.home() / 'AppData/Local/knack2-toolchain/msys64')
        env['PATH'] = str(toolchain / 'clang64/bin') + os.pathsep + env.get('PATH', '')
        system_font = Path(env.get('WINDIR', 'C:/Windows')) / 'Fonts/arial.ttf'
        if system_font.is_file():
            env.setdefault('KNACK2_SYSTEM_FONT', str(system_font))
    else:
        system_font = PORT / 'gpu/third_party/fonts/DejaVuSans.ttf'
        if system_font.is_file():
            env.setdefault('KNACK2_SYSTEM_FONT', str(system_font.resolve()))
    env.update(KNACK2_PROFILE=profile, KNACK2_EXECUTABLE_LAYOUT=executable_layout, TLG_UPSCALER=upscaler,
               TLG_ANTIALIASING=antialiasing,
               TLG_UPSCALE_PRESET=preset, TLG_INTERNAL_RESOLUTION=internal,
               TLG_OBJECT_MOTION='0', TLG_FULLSCREEN='0',
               TLG_CONFIG=str(config_file if config_file is not None else out / 'knack2.ini'),
               TLG_RED_ZONE_REWRITE='1' if sys.platform == 'win32' else '0',
               TLG_FREEZE_REPORT_SECONDS='10', TLG_GPU_LOG='info', TLG_VERBOSE_LOG='1')
    if sys.platform == 'win32':  # AMD's official FSR 4 DLLs, fetched by the launcher
        env['TLG_FSR4_AMD_DIR'] = str(application_data_root() / 'fsr4_amd')
    # Native framebuffer storage is allocated from the game's fixed graphics pool.
    # Match its guarded reserve increase with the runtime's existing direct-memory capacity.
    if internal in ('2560x1440', '3840x2160'):
        env['TLG_DMEM_MB'] = {'2560x1440': '5824', '3840x2160': '6592'}[internal]
    if ngs2:
        env['TLG_NGS2'] = 'native'  # Explicit opt-in; the current HLE mixer remains the default.
    env.update(users)  # Only validated CLI values may enable a second local user.
    if vulkan_validation != 'off':
        env['TLG_VK_VALIDATION'] = '1'
        env['TLG_VK_VALIDATION_SYNC'] = '1' if vulkan_validation == 'sync' else '0'
    env.update(locale)  # Inherited TLG_LANGUAGE remains filtered; only explicit CLI values survive.
    env.update(game_identity_environment(ROOT))  # Fixed local identity, never inherited from another port.
    # Startup-only GPU choices come from the validated INI, after inherited overrides are filtered.
    env.update(TLG_READBACKS=readbacks, TLG_EAGER_READBACK=eager if readbacks == '2' else '0')
    if readbacks == '2':
        # Only the guest thread that reads GPU data waits for it, not the GPU command thread, and
        # draws are submitted in smaller batches so that wait is shorter (the runtime's 1024 is
        # more than a Knack II frame records). deferred_readback=0 in the INI restores the old path.
        deferred = settings.get('deferred_readback') != '0'
        env['TLG_DEFERRED_READBACK'] = str(int(deferred))
        if deferred:
            env['TLG_SUBMIT_DRAWS'] = '128'
    if preload == '1':
        env.update(TLG_PIPELINE_BINARIES='0', TLG_BACKGROUND_WARMUP='0', TLG_PARALLEL_WARMUP='1')
    # Explicit, validated diagnostic choices take precedence over startup defaults.
    env.update(gpu_diagnostic_environment(settings))
    if pad_file is not None:
        pad_file = Path(pad_file).resolve()
        if not pad_file.is_file():
            raise ValueError('--pad-file must name an existing input file')
        env['TLG_PAD_FILE'] = str(pad_file)
    if capture_dir is not None:
        capture_dir = Path(capture_dir).resolve()
        capture_dir.mkdir(parents=True, exist_ok=True)
        env['TLG_DUMP_DIR'] = str(capture_dir)
        env['TLG_FRAME_DUMP_TRIGGER'] = str(capture_dir / 'capture.request')
    return env


def native_resolution_arguments(executable, arguments, resolution):
    """Use the game's native framebuffer preset only for an explicitly selected high size."""
    result = list(arguments)
    if executable == 'game.elf' and resolution in ('2560x1440', '3840x2160'):
        if not result:
            result.append('/app0/game.elf')
        if '-2160p' not in result:
            if len(result) >= 64:
                raise ValueError('Native resolution requires a free guest argument slot')
            result.append('-2160p')
    return result


def run_child(command, env, log, seconds):
    deadline = time.monotonic() + (float('inf') if seconds is None else seconds)
    with log.open('wb') as output:
        process = subprocess.Popen(command, env=env, cwd=PORT, stdin=subprocess.DEVNULL,
                                   stdout=output, stderr=subprocess.STDOUT)
        try:
            while True:
                try:
                    # Windows cannot interrupt a long wait, so the launcher's stop request would go unnoticed.
                    return process.wait(timeout=max(0, min(0.2, deadline - time.monotonic())))
                except subprocess.TimeoutExpired:
                    if time.monotonic() >= deadline:
                        process.kill()
                        process.wait()
                        return 124
        except BaseException:
            process.kill()
            process.wait()
            raise


def main(argv=None):
    with ExitStack() as lifetime:
        return _main(argv, lifetime)


def _main(argv, lifetime):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--game-dir', type=Path, required=True)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--analyze', action='store_true')
    mode.add_argument('--check-imports', action='store_true')
    parser.add_argument('--experimental-build', action='store_true',
                        help='try the separately pinned experimental 01.01 executable build')
    parser.add_argument('--firmware-ngs2', action='store_true',
                        help=f'link {NGS2_MODULE} from your own console firmware into game.elf')
    parser.add_argument('--timeout', type=int, default=180,
                        help='maximum seconds for the entire guest session; 0 disables the time limit')
    parser.add_argument('--out', type=Path, help='output root; P2 requires an explicit fresh directory')
    parser.add_argument('--config', type=Path, help='explicit runtime INI; defaults to OUT/knack2.ini')
    parser.add_argument('--runtime', type=Path, help='explicit host runtime from an isolated build')
    parser.add_argument('--user-data', type=Path, help='explicit persistent user profile, separate from session output')
    parser.add_argument('--language', choices=tuple(BY_CODE), help='explicit language installed in the dump')
    parser.add_argument('--local-users', type=int, choices=(1, 2), default=1)
    parser.add_argument('--p2-user-id', type=p2_user_id, help='explicit local P2 ID, required with --local-users 2')
    parser.add_argument('--pad-file', type=Path, help='explicit scePad button input file for diagnostics')
    parser.add_argument('--capture-dir', type=Path, help='write capture.request here to dump the next presented frame')
    parser.add_argument('--gtx1060-diagnostic', choices=GTX1060_MODES, default='off',
                        help='opt-in GTX preset experiment: fresh GPU cache, optionally synchronous shaders')
    parser.add_argument('--vulkan-validation', choices=('off', 'core', 'sync'), default='off',
                        help='request Vulkan diagnostics; requires installed Khronos validation layer')
    args = parser.parse_args(argv)
    if args.timeout < 0:
        parser.error('--timeout must be non-negative (0 means unlimited)')
    # Validate the complete launch configuration before reading/preparing the dump or writing anything.
    try:
        local_user_environment(args.local_users, args.p2_user_id)
        if args.local_users == 2 and args.out is None:
            raise ValueError('--local-users 2 requires --out with a fresh isolated directory')
        game = args.game_dir.resolve()
        out = (args.out if args.out is not None else ROOT / ('out/knack2-experimental' if args.experimental_build else 'out/knack2')).resolve()
        user = args.user_data.resolve() if args.user_data is not None else out / 'user'
        if args.gtx1060_diagnostic != 'off':
            if args.out is None or args.analyze or args.check_imports:
                raise ValueError('GTX 1060 diagnostics require explicit --out and a gameplay session')
            for protected in (game, (PORT / 'user').resolve(), (ROOT / 'out/knack2').resolve()):
                if out.is_relative_to(protected) or protected.is_relative_to(out):
                    raise ValueError('GTX 1060 diagnostic output overlaps game or habitual data')
        if args.user_data is not None:
            for protected in (game, out, (PORT / 'user').resolve(), (ROOT / 'out/knack2').resolve()):
                if user.is_relative_to(protected) or protected.is_relative_to(user):
                    raise ValueError('--user-data overlaps dump, session output or habitual user data')
            if len(str(user).encode('utf-8')) >= 512:
                raise ValueError('user path exceeds the runtime limit of 511 UTF-8 bytes')
            for directory in (user, *user.parents):
                if directory.exists() and not directory.is_dir():
                    raise ValueError('--user-data must name a directory with directory parents')
        if out.exists() and not out.is_dir():
            raise ValueError('--out must name a directory')
        if args.config is not None:
            args.config = args.config.resolve()
            if not args.config.is_file():
                raise ValueError('--config must name an existing INI file')
        if args.pad_file is not None:
            args.pad_file = args.pad_file.resolve()
            if not args.pad_file.is_file():
                raise ValueError('--pad-file must name an existing input file')
        if args.capture_dir is not None:
            args.capture_dir = args.capture_dir.resolve()
            if args.capture_dir.exists() and not args.capture_dir.is_dir():
                raise ValueError('--capture-dir must name a directory')
        for directory in (out, args.capture_dir):
            if directory is not None:
                for parent in directory.parents:
                    if parent.exists() and not parent.is_dir():
                        raise ValueError(f'output parent is not a directory: {parent}')
        if args.local_users == 2:
            for protected in ((ROOT / 'out/knack2').resolve(), (PORT / 'user').resolve(), game):
                if out.is_relative_to(protected) or protected.is_relative_to(out):
                    raise ValueError('--out overlaps existing game or normal user data')
            if out.exists() and any(out.iterdir()):
                raise ValueError('P2 test requires an empty output directory; never reuse saves')
            if args.capture_dir is not None and not args.capture_dir.is_relative_to(out):
                raise ValueError('P2 --capture-dir must stay inside --out')
            if len(str(out / 'user').encode('utf-8')) >= 512:
                raise ValueError('P2 user path exceeds the runtime limit of 511 UTF-8 bytes')
        settings_path = args.config if args.config is not None else out / 'knack2.ini'
        if settings_path.is_file():
            startup_settings = load_knack2_ini(settings_path)
            validate_graphics_settings(startup_settings)
            gpu_diagnostic_environment(startup_settings)
        ngs2 = ngs2_module() if args.firmware_ngs2 else None
        if args.firmware_ngs2 and ngs2 is None:
            raise ValueError(f'--firmware-ngs2: {NGS2_MODULE} not found; put it in {ROOT / "firmware"} '
                             'or set KNACK2_SYSTEM_MODULES')
    except (ValueError, OSError) as error:
        parser.error(str(error))
    probe = args.runtime.resolve() if args.runtime is not None else runtime_path(PORT)
    if not args.analyze:
        if not probe.is_file():
            hint = '.\\build.ps1' if sys.platform == 'win32' else 'see docs/DESENVOLVIMENTO_LINUX.md'
            parser.error(f'Build the runtime first: {hint}')
        if sys.platform != 'win32' and not os.access(probe, os.X_OK):
            parser.error(f'Runtime is not executable: {probe}')
    profile_path = default_profile_path(ROOT, experimental_build=True) if args.experimental_build else None
    unverified = False
    try:
        profile = load_profile(profile_path=profile_path, game_dir=game, repo_root=ROOT)
        validated = validate_game(game, profile)
    except (KnackHashMismatchError, KnackVersionMismatchError):
        if profile_path is not None:
            raise
        validated = validate_knack2_dump(game, repo_root=ROOT, allow_unverified=True)
        profile = validated.get('launch_profile')
        if profile is None:
            raise
        unverified = True
        print(UNVERIFIED_WARNING, flush=True)
    executable_layout = validated['executable_layout']
    selected_profile = (f'{profile["title_id"]}-{profile["version"]}' if unverified else profile_id(profile))
    chinese_profile = selected_profile == CHINESE_PROFILE
    default_layout = UNVERIFIED_LAYOUT if unverified else validate_executable_layout(selected_profile)
    language = args.language
    if language is None and chinese_profile and not unverified:
        language = 'zh-CN'
    if args.gtx1060_diagnostic in ('capture', 'capture_linear'):
        require_capture_runtime(probe)
    if not args.analyze and unverified:
        require_runtime_layout(probe, executable_layout)
    elif not args.analyze and chinese_profile:
        require_runtime_layout(probe, executable_layout, chinese_profile=True)
    elif not args.analyze and executable_layout != default_layout:
        require_runtime_layout(probe, executable_layout)
    if language is not None and language not in discover_languages(
            game, title_id=None if unverified else profile['title_id']):
        raise ValueError('--language is not installed in this dump')
    if args.user_data is not None and not args.analyze:
        lifetime.enter_context(user_data_lock(user))
    out.mkdir(parents=True, exist_ok=True)
    if ngs2 is not None:
        print(f'Audio: firmware NGS2 {ngs2}', flush=True)
    profile = with_system_modules(profile, ngs2)
    preparation = ({'executable_layout': executable_layout}
                   if unverified or executable_layout != default_layout else {})
    images = {name: prepare_image(game, profile, name, out, **preparation) for name in profile['executables']}
    if args.analyze:
        print(f'Analysis complete: {out}. Execution and visual boot remain unverified.')
        return 0
    runtime_profile = UNVERIFIED_LAYOUT if unverified else selected_profile
    env = runtime_environment(out, pad_file=args.pad_file, capture_dir=args.capture_dir,
                              local_users=args.local_users, second_user=args.p2_user_id,
                              config_file=args.config, language=language, profile=runtime_profile,
                              executable_layout=executable_layout, vulkan_validation=args.vulkan_validation, ngs2=bool(ngs2))
    user.mkdir(parents=True, exist_ok=True)
    if not args.check_imports:
        for folder in images.values():
            rewrite = [sys.executable, str(PORT / 'scripts/isa_rewrite.py'), str(folder / 'boot-linked.bin'),
                       '--out', str(folder)]
            if sys.platform == 'win32':
                rewrite.append('--red-zone')
            subprocess.run(rewrite, check=True)
    session = out / ('session-' + time.strftime('%Y%m%d-%H%M%S'))
    session.mkdir()
    diagnostic_env = gtx1060_environment(args.gtx1060_diagnostic, session)
    env.update(diagnostic_env)
    report = {'profile': selected_profile, 'experimental_build': args.experimental_build,
              'dump_verified': not unverified,
              'firmware_ngs2': bool(ngs2), 'mode': 'imports' if args.check_imports else 'run',
              'executable_layout': executable_layout, 'game_elf_sha256': validated['game_elf_sha256'],
              'local_users': args.local_users, 'p2_user_id': args.p2_user_id, 'language': language,
              'user_data': str(user),
              'gpu_readbacks': int(env['TLG_READBACKS']), 'eager_readback': env['TLG_EAGER_READBACK'] == '1',
              'deferred_readback': env.get('TLG_DEFERRED_READBACK') == '1',
              'shader_preload': env.get('TLG_BACKGROUND_WARMUP') == '0',
              'vulkan_validation_requested': args.vulkan_validation,
              'rx580_preset': env.get('TLG_RX580_PRESET') == '1',
              'visual_verified': False, 'stages': []}
    diagnostic_choices = {key: env[variable] for key, variable in GPU_DIAGNOSTIC_ENV.items()
                          if variable in env}
    report['verification_status'] = 'unverified' if unverified else 'reference'
    report['unverified_executables'] = validated.get('unverified_executables', [])
    report['executable_hashes'] = validated.get('executable_hashes', {})
    report['executable_layout_verified'] = not unverified
    report['gpu_diagnostics'] = diagnostic_choices
    if diagnostic_choices:
        print('GPU diagnostic overrides: ' + ', '.join(
            f'{key}={value}' for key, value in diagnostic_choices.items()), flush=True)
    if diagnostic_env:
        report['gtx1060_diagnostic'] = {'mode': args.gtx1060_diagnostic,
                                      'fresh_gpu_cache': args.gtx1060_diagnostic not in ('capture', 'capture_linear'),
                                      'environment': diagnostic_env}
        print(f'GTX 1060 diagnostic: {args.gtx1060_diagnostic}; '
              f'output: {diagnostic_env.get("TLG_GPU_USER_DIR", diagnostic_env.get("TLG_CAPTURE_DIR"))}', flush=True)
        if args.gtx1060_diagnostic in ('capture', 'capture_linear'):
            report['gtx1060_diagnostic']['capture_limits'] = {'bytes': 128 * 1024 * 1024,
                'images': 13, 'frames': 1, 'trigger': 'F11', 'boundary': 'SubmitDone'}
            print('GTX 1060 capture: press F11 in the affected scene; one capture per session.', flush=True)
        if args.gtx1060_diagnostic == 'cache_sync':
            print('GTX 1060 diagnostic: TLG_ASYNC_SHADERS=0, TLG_COMPUTE_ASYNC_BUILD=0', flush=True)
    deadline = time.monotonic() + args.timeout if args.timeout else None
    executable, guest_args = profile['entry'], []
    status = 0
    try:
        for stage in range(8):
            folder = images[executable]
            # Pass zero explicitly: omitting the guest flag would select its own default.
            remaining = max(1, int(deadline - time.monotonic())) if deadline is not None else 0
            command = [str(probe), str(folder / 'boot-linked.bin'), '--app0', str(game), '--user', str(user),
                       '--content-profile', str(folder / 'content.bin'), '--timeout', str(remaining),
                       '--guest-executable', '/app0/' + executable]
            if executable == 'eboot.bin':
                command.append('--cpu-only')
            if args.check_imports:
                command.append('--check-imports')
            else:
                command += ['--isa-rewrite', str(folder / 'isa-rewrite.bin')]
            stage_args = native_resolution_arguments(executable, guest_args, env['TLG_INTERNAL_RESOLUTION'])
            for value in stage_args:
                command += ['--guest-arg', value]
            log = session / f'{stage:02d}-{executable}.log'
            with tempfile.TemporaryDirectory(prefix='exec-', dir=session) as temporary:
                request = Path(temporary) / 'request.bin'
                child_env = {**env, 'KNACK2_EXEC_REQUEST': str(request)}
                print(f'Starting {executable}; log: {log}', flush=True)
                code = run_child(command, child_env, log, remaining + 5 if deadline is not None else None)
                report['stages'].append({'executable': executable, 'arguments': stage_args, 'exit_code': code,
                                         'log': log.name})
                print(f'{executable}: exit {code}', flush=True)
                if args.check_imports:
                    status = status or code
                    if executable == 'eboot.bin':
                        executable = 'game.elf'
                        continue
                    return status
                if code == 75:
                    executable, guest_args = read_exec_request(request, profile)
                    if deadline is not None and time.monotonic() >= deadline:
                        return 124
                    continue
                if code == 76 and sys.platform != 'win32':
                    # Linux overlay restart: keep the same executable, arguments, profile lock and deadline.
                    if deadline is not None and time.monotonic() >= deadline:
                        return 124
                    env = runtime_environment(out, pad_file=args.pad_file, capture_dir=args.capture_dir,
                                              local_users=args.local_users, second_user=args.p2_user_id,
                                              config_file=args.config, language=language,
                                              profile=runtime_profile, executable_layout=executable_layout,
                                              vulkan_validation=args.vulkan_validation)
                    env.update(diagnostic_env)
                    continue
                return code
        raise ValueError('LoadExec/restart transition limit reached')
    finally:
        (session / 'session.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
        print(f'Session evidence: {session}', flush=True)


if __name__ == '__main__':
    # Windows launcher sends CTRL_BREAK to this process group. Raise instead of
    # terminating immediately, allowing run_child() to reap the guest and write evidence.
    if hasattr(signal, 'SIGBREAK'):
        signal.signal(signal.SIGBREAK, signal.default_int_handler)
    if sys.platform != 'win32':
        signal.signal(signal.SIGINT, signal.default_int_handler)
        signal.signal(signal.SIGTERM, signal.default_int_handler)
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        sys.exit(130)
    except (OSError, ValueError, KeyError, struct.error, subprocess.CalledProcessError) as error:
        print(f'Knack 2: {error}', file=sys.stderr)
        sys.exit(1)
