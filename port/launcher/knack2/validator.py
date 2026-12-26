# SPDX-License-Identifier: GPL-2.0-or-later
"""Dump validation for American Knack II 01.00/01.01 and European 01.01.

Guarantees strict functional equivalence with `run.py`'s `validate_game()`:
1. Validates profile schema (rejects malformed, non-string, or incomplete profiles).
2. Selects an allowlisted profile from param.sfo TITLE_ID and APP_VER.
3. Confirms official SHA-256 digests for `eboot.bin` and `game.elf`.
4. Verifies required modules in `sce_module/` using link_modules.
5. Fail-closed behavior if prepare or link_modules components are unavailable.
"""

from __future__ import annotations
from .languages import discover_languages
from .paths import project_root

import hashlib
import json
from pathlib import Path
import re
import struct
import sys
from typing import Any, Mapping

# Ensure port/scripts is importable for prepare and link_modules
_REPO_ROOT = project_root()
_SCRIPTS_DIR = _REPO_ROOT / 'port' / 'scripts'
if str(_SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS_DIR))

try:
    import prepare
    import link_modules
except ImportError:
    prepare = None  # type: ignore[assignment]
    link_modules = None  # type: ignore[assignment]

_HEX_64_RE = re.compile(r'^[0-9a-fA-F]{64}$')
CHINESE_PROFILE = 'CUSA08096-01.01'
UNVERIFIED_LAYOUT = 'unverified'
UNVERIFIED_WARNING = 'Este dump não foi validado nem testado pelo desenvolvedor. Use por sua conta e risco: podem ocorrer problemas, sem garantia de suporte.'
SUPPORTED_PROFILES = ('CUSA08014-01.01', 'CUSA07670-01.01', 'CUSA08014-01.00', CHINESE_PROFILE)
EXECUTABLE_LAYOUTS = {
    'CUSA08014-01.01': ('elf-80ccc228', 'elf-0b7843d3'),
    'CUSA07670-01.01': ('elf-0b7843d3',),
    'CUSA08014-01.00': ('elf-80ccc228',),
    CHINESE_PROFILE: ('elf-0b7843d3',),
}


class KnackDumpError(Exception):
    """Base exception for Knack II dump validation errors."""


class KnackProfileError(KnackDumpError, ValueError):
    """Profile is missing, malformed, or missing required executables/modules."""


class KnackDumpNotFoundError(KnackDumpError, FileNotFoundError):
    """Dump directory or essential game file not found."""


class KnackVersionMismatchError(KnackDumpError, ValueError):
    """TITLE_ID or APP_VER does not match a supported profile."""


class KnackHashMismatchError(KnackDumpError, ValueError):
    """Executable SHA-256 digest differs from the official dump."""


class KnackExecutableError(KnackDumpNotFoundError):
    """An unverified executable is malformed, incomplete, or unsupported."""


class KnackModuleError(KnackDumpError, ValueError):
    """Required sce_module file missing or invalid ELF structure."""


def describe_validation_failure(error: BaseException) -> str:
    """Return a user-facing reason for a failed validation without hiding detail."""
    detail = str(error).strip() or type(error).__name__
    if isinstance(error, KnackDumpNotFoundError):
        reason = 'A pasta selecionada não contém todos os arquivos obrigatórios do dump.'
    elif isinstance(error, KnackVersionMismatchError):
        reason = 'O título ou a versão instalada não pertence a um perfil suportado pelo launcher.'
    elif isinstance(error, KnackHashMismatchError):
        reason = 'Um executável não corresponde ao dump validado para este perfil.'
    elif isinstance(error, KnackModuleError):
        reason = 'Um módulo obrigatório está ausente, corrompido ou não pôde ser lido.'
    elif isinstance(error, KnackProfileError):
        reason = 'O perfil local do launcher está incompleto ou incompatível.'
    else:
        reason = 'A verificação não conseguiu comprovar que este dump é compatível.'
    return f'Falha de validação: {detail}\nMotivo: {reason}'


def digest_file(path: Path | str) -> str:
    """Compute the SHA-256 digest of a file."""
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def validate_unverified_executable(path: Path, name: str) -> None:
    """Use the existing loader parser before allowing an unknown fingerprint."""
    try:
        limit = 512 * 1024 * 1024
        with path.open('rb') as stream:
            source = stream.read(limit + 1)
        if len(source) > limit:
            raise ValueError('Executável excede o limite de 512 MiB.')
        _, header, segments, _, _ = prepare.parse_self(source)
        if header[1] not in (0xfe00, 0xfe10) or not any(
                segment['type'] == 1 and segment['flags'] & 1 and
                segment['vaddr'] <= header[4] < segment['vaddr'] + segment['memsz']
                for segment in segments):
            raise ValueError('Ponto de entrada fora dos segmentos executáveis.')
    except (OSError, ValueError, OverflowError, struct.error) as error:
        raise KnackExecutableError(
            f'Executável inválido ou incompatível ({name}): {error}') from error


def default_profile_path(repo_root: Path | None = None, *, experimental_build: bool = False) -> Path:
    """Return the default path to the CUSA08014 01.01 profile JSON."""
    root = repo_root or _REPO_ROOT
    name = 'CUSA08014-01.01-experimental.json' if experimental_build else 'CUSA08014-01.01.json'
    return root / 'profiles' / name


def profile_id(profile: Mapping[str, Any]) -> str:
    """Return an exact allowlisted profile ID; never derive arbitrary file paths."""
    name = f"{profile.get('title_id')}-{profile.get('version')}"
    if name not in SUPPORTED_PROFILES:
        if name == 'CUSA08096-01.00':
            raise KnackProfileError('CUSA08096 01.00: a edição chinesa ainda não tem perfil validado nesta versão do port.')
        raise KnackProfileError(f'Perfil não suportado: {name}')
    return name


def validate_executable_layout(profile_name: str, layout: str | None = None) -> str:
    """Keep title identity separate from an allowlisted native code layout."""
    allowed = EXECUTABLE_LAYOUTS.get(profile_name)
    if allowed is None or (layout is not None and layout not in allowed):
        raise KnackProfileError('Layout de executável incompatível com o perfil selecionado')
    return allowed[0] if layout is None else layout


def executable_layout_for_hash(profile: Mapping[str, Any], actual_hash: str) -> str:
    """Identify only exact hashes; unknown files never inherit another layout."""
    actual_hash = actual_hash.lower()
    name = profile_id(profile)
    if actual_hash == profile['executables']['game.elf'].lower():
        # The PR's pinned experimental profile uses the already supported alternate layout.
        if name == 'CUSA08014-01.01' and actual_hash == '0b7843d39d11c5630a72727f286cde563aa74b7f6b22941bcbe05d907fbadf8b':
            return validate_executable_layout(name, 'elf-0b7843d3')
        return validate_executable_layout(name)
    for variant in profile.get('game_elf_variants', []):
        if actual_hash == variant['sha256'].lower():
            return validate_executable_layout(name, variant['layout'])
    accepted = [profile['executables']['game.elf'],
                *(variant['sha256'] for variant in profile.get('game_elf_variants', []))]
    raise KnackHashMismatchError(
        f'game.elf: SHA-256 difere do dump suportado para {name}. '
        f'Encontrado: {actual_hash}. Aceitos: {", ".join(accepted)}.')


def validate_profile_schema(profile: Any) -> dict[str, Any]:
    """Validate that the profile dictionary contains the required schema and hashes.

    Ensures type safety without unexpected TypeErrors:
    - title_id and version: an exact pair listed in SUPPORTED_PROFILES
    - executables: dict containing 'eboot.bin' and 'game.elf' with string 64-char hex SHA-256
    - modules: dict containing module requirements for executables
    """
    if not isinstance(profile, dict):
        raise KnackProfileError(f'Perfil inválido: deve ser um objeto JSON (dicionário), obtido: {type(profile).__name__}')

    title_id = profile.get('title_id')
    version = profile.get('version')
    if not isinstance(title_id, str) or not title_id:
        raise KnackProfileError("Perfil malformado: 'title_id' ausente ou não é uma string válida")
    if not isinstance(version, str) or not version:
        raise KnackProfileError("Perfil malformado: 'version' ausente ou não é uma string válida")

    profile_id(profile)

    executables = profile.get('executables')
    if not isinstance(executables, dict) or not executables:
        raise KnackProfileError("Perfil malformado: 'executables' deve ser um dicionário não vazio")

    for required_exe in ('eboot.bin', 'game.elf'):
        if required_exe not in executables:
            raise KnackProfileError(f"Perfil incompleto: executável obrigatório '{required_exe}' ausente no perfil")
        exe_hash = executables[required_exe]
        # Validate type first before applying regex to prevent TypeError
        if not isinstance(exe_hash, str) or not _HEX_64_RE.match(exe_hash):
            raise KnackProfileError(
                f"Perfil malformado: hash de '{required_exe}' deve ser uma string SHA-256 hexadecimal de 64 caracteres"
            )

    variants = profile.get('game_elf_variants', [])
    if not isinstance(variants, list):
        raise KnackProfileError('Variantes de game.elf devem ser uma lista')
    hashes = {executables['game.elf'].lower()}
    for variant in variants:
        if not isinstance(variant, dict) or set(variant) != {'sha256', 'layout'}:
            raise KnackProfileError('Variante de game.elf malformada')
        digest = variant['sha256']
        if not isinstance(digest, str) or not _HEX_64_RE.fullmatch(digest) or digest.lower() in hashes:
            raise KnackProfileError('Hash de variante inválido ou duplicado')
        if not isinstance(variant['layout'], str):
            raise KnackProfileError('Layout de variante inválido')
        validate_executable_layout(profile_id(profile), variant['layout'])
        hashes.add(digest.lower())

    modules = profile.get('modules')
    if not isinstance(modules, dict):
        raise KnackProfileError("Perfil malformado: 'modules' deve ser um dicionário mapeando executáveis para módulos")

    for required_exe in ('eboot.bin', 'game.elf'):
        exe_modules = modules.get(required_exe)
        if not isinstance(exe_modules, list) or not exe_modules:
            raise KnackProfileError(f"Perfil incompleto: lista de módulos de '{required_exe}' ausente ou vazia")
        for mod in exe_modules:
            if not isinstance(mod, str) or not mod:
                raise KnackProfileError(f"Perfil malformado: módulo inválido na lista de '{required_exe}': {mod!r}")

    return profile


def load_profile(profile_path: Path | str | None = None,
                 repo_root: Path | None = None, *,
                 game_dir: Path | str | None = None) -> dict[str, Any]:
    """Load a profile, selecting by SFO when no explicit profile path is given."""
    selected = None
    if profile_path is None and game_dir is not None:
        if prepare is None:
            raise KnackDumpError('Submódulo prepare indisponível para validação do dump (fail-closed)')
        game = Path(game_dir).resolve()
        if not game.is_dir():
            raise KnackDumpNotFoundError(f'Diretório do jogo não encontrado: {game}')
        sfo_path = game / 'sce_sys/param.sfo'
        if not sfo_path.is_file():
            raise KnackDumpNotFoundError(f'Arquivo de metadados não encontrado: {sfo_path}')
        try:
            values = prepare.load_sfo(sfo_path)
            selected = profile_id({'title_id': values.get('TITLE_ID'), 'version': values.get('APP_VER')})
        except (OSError, ValueError) as error:
            raise KnackVersionMismatchError(f'Instalação não suportada: {error}') from error
        path = (repo_root or _REPO_ROOT) / 'profiles' / (selected + '.json')
    else:
        path = Path(profile_path) if profile_path else default_profile_path(repo_root)
    if not path.is_file():
        raise KnackProfileError(f'Arquivo de perfil não encontrado: {path}')
    try:
        data = json.loads(path.read_text(encoding='utf-8'))
    except (OSError, ValueError) as error:
        raise KnackProfileError(f'Falha ao ler arquivo de perfil {path}: {error}') from error

    profile = validate_profile_schema(data)
    if selected is not None and profile_id(profile) != selected:
        raise KnackProfileError('Identidade do perfil difere do arquivo selecionado')
    return profile


def validate_knack2_dump(game_dir: Path | str,
                         profile: Mapping[str, Any] | None = None,
                         profile_path: Path | str | None = None,
                         repo_root: Path | None = None, *,
                         overlay_dir: Path | str | None = None,
                         allow_unverified: bool = False) -> dict[str, Any]:
    """Validate a Knack II dump folder with strict functional equivalence to run.py.

    Raises:
        KnackProfileError: Profile missing or malformed.
        KnackDumpNotFoundError: Directory, sfo, or executable missing.
        KnackVersionMismatchError: Title ID or version differs from profile.
        KnackHashMismatchError: SHA-256 hash does not match expected executable.
        KnackModuleError: Module missing, corrupt, or parser unavailable.
        KnackDumpError: Underlying tools unavailable (fail-closed).

    Returns:
        Structured dict with validation metadata.
    """
    game = Path(game_dir).resolve()
    overlay = Path(overlay_dir).resolve() if overlay_dir is not None else None
    allow_unverified = allow_unverified and profile is None and profile_path is None and overlay is None

    def effective(name):
        # Update validation reads the future view without copying the base game.
        for root in (overlay, game) if overlay is not None else (game,):
            path = prepare.executable_path(root, name) if prepare else root / name
            if path.exists():
                return path
        return game / name

    if profile is not None:
        active_profile = validate_profile_schema(profile)
    else:
        try:
            active_profile = load_profile(profile_path, repo_root,
                                          game_dir=overlay if overlay is not None else game_dir)
        except KnackVersionMismatchError:
            if not allow_unverified:
                raise
            active_profile = None

    # Fail-closed checks on required tooling
    if prepare is None:
        raise KnackDumpError('Submódulo prepare indisponível para validação do dump (fail-closed)')
    if link_modules is None:
        raise KnackModuleError('Submódulo link_modules indisponível para validação de módulos ELF (fail-closed)')

    if not game.is_dir():
        raise KnackDumpNotFoundError(f'Diretório do jogo não encontrado: {game}')

    # 1. SFO Validation
    sfo_path = effective('sce_sys/param.sfo')
    if not sfo_path.is_file():
        raise KnackDumpNotFoundError(f'Arquivo de metadados não encontrado: {sfo_path}')

    try:
        sfo_values = prepare.load_sfo(sfo_path)
    except Exception as error:
        raise KnackVersionMismatchError(f'param.sfo inválido ou corrompido: {error}') from error

    title_id = sfo_values.get('TITLE_ID')
    app_ver = sfo_values.get('APP_VER')
    if active_profile is not None and (title_id, app_ver) != (active_profile['title_id'], active_profile['version']):
        raise KnackVersionMismatchError(
            f'Este perfil requer {active_profile["title_id"]} versão {active_profile["version"]} '
            f'(obtido: {title_id} {app_ver})'
        )

    # 2. Executables Validation (eboot.bin and game.elf)
    verified = active_profile is not None
    executable_layout = UNVERIFIED_LAYOUT
    executables = active_profile['executables'] if active_profile else {'eboot.bin': None, 'game.elf': None}
    actual_hashes = {}
    executable_paths = {}
    unverified_executables = []
    for name, expected_hash in executables.items():
        try:
            exe_path = effective(name)
        except Exception as error:
            raise KnackDumpNotFoundError(f'{name}: caminho inválido ou fora do dump: {error}') from error

        if not exe_path.is_file():
            raise KnackDumpNotFoundError(f'Executável ausente no dump: {exe_path}')

        actual_hash = actual_hashes[name] = digest_file(exe_path)
        executable_paths[name] = exe_path
        if active_profile is None:
            unverified_executables.append(name)
            continue
        if name == 'game.elf':
            try:
                executable_layout = executable_layout_for_hash(active_profile, actual_hash)
            except KnackHashMismatchError:
                if not allow_unverified:
                    raise
                verified = False
                unverified_executables.append(name)
        elif actual_hash.lower() != expected_hash.lower():
            if not allow_unverified:
                raise KnackHashMismatchError(
                    f'{name}: SHA-256 difere do dump suportado. '
                    f'Encontrado: {actual_hash}. Esperado: {expected_hash}.')
            verified = False
            unverified_executables.append(name)

    # 3. Modules Validation (libc.prx, libSceFios2.prx, libSceJobManager.prx, etc.)
    if not verified:
        content_id = sfo_values.get('CONTENT_ID', '')
        if (not all(isinstance(value, str) for value in (title_id, app_ver, content_id)) or
                not re.fullmatch(r'CUSA[0-9]{5}', title_id) or
                not re.fullmatch(r'[0-9]{2}\.[0-9]{2}', app_ver) or
                not re.fullmatch(rf'[A-Z]{{2}}[0-9]{{4}}-{title_id}_00-KNACK20000000000', content_id)):
            raise KnackVersionMismatchError('Os metadados não identificam um dump de Knack II.')
        for name, path in executable_paths.items():
            validate_unverified_executable(path, name)
        executable_layout = UNVERIFIED_LAYOUT
    modules_map = active_profile['modules'] if active_profile else {
        'eboot.bin': ['libc.prx', 'libSceFios2.prx'],
        'game.elf': ['libc.prx', 'libSceFios2.prx', 'libSceJobManager.prx'],
    }
    required_modules = {m for mods in modules_map.values() for m in mods}

    for mod_name in sorted(required_modules):
        mod_path = effective('sce_module/' + mod_name)
        if not mod_path.is_file():
            raise KnackModuleError(f'Módulo essencial ausente: sce_module/{mod_name}')

        try:
            link_modules.module(mod_path)
        except Exception as error:
            raise KnackModuleError(f'Módulo inválido ou incompatível ({mod_name}): {error}') from error

    return {
        'valid': True,
        'verified': verified,
        'unverified_executables': unverified_executables,
        'executable_hashes': actual_hashes,
        'title_id': title_id,
        'version': app_ver,
        'executable_layout': executable_layout,
        'game_elf_sha256': actual_hashes['game.elf'],
        'app_title': sfo_values.get('TITLE', 'Knack™ II'),
        'game_dir': str(game),
        'executables': list(executables.keys()),
        'modules': sorted(required_modules),
        'sfo_values': sfo_values,
        'languages': list(dict.fromkeys(discover_languages(game, title_id=title_id if verified else None) +
                          (discover_languages(overlay, title_id=title_id) if overlay else []))),
        **({'launch_profile': {
            'title_id': title_id, 'version': app_ver, 'entry': 'eboot.bin',
            'executables': actual_hashes, 'modules': modules_map,
        }} if not verified else {}),
    }
