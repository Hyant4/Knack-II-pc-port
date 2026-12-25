# SPDX-License-Identifier: GPL-2.0-or-later
"""Launcher self-update from the project's published GitHub releases (Windows package).

Every file is checked against the release digest and the package manifest before the
installation changes. Replaced files move to .knack-update and return on any failure.
"""
import hashlib
from http.client import HTTPException
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import time
import urllib.request
import zipfile

from .storage import user_data_lock

# Public pages instead of the REST API, whose anonymous limit is shared by a whole network.
RELEASES = 'https://github.com/Hyant4/Knack-II-pc-port/releases/'
TAG_PREFIX = 'knack2-Version-'
MANIFEST = 'FILE-MANIFEST.json'
LAUNCHER = 'Knack II.exe'
WORK = '.knack-update'
MAX_PACKAGE = 2 * 1024**3
MAX_UNPACKED = 6 * 1024**3
CHUNK = 1024 * 1024
OFFLINE = 'Não foi possível acessar o GitHub. Verifique a conexão e tente de novo.'


class Cancelled(Exception):
    pass


def version_key(text):
    """Comparable numbers of a plain release label; None for previews and dev builds."""
    if not re.fullmatch(r'\d+(?:\.\d+){2,3}', text or ''):
        return None
    parts = tuple(map(int, text.split('.')))
    return parts + (0,) * (4 - len(parts))


def _open(url, timeout):
    request = urllib.request.Request(url, headers={'User-Agent': 'KnackII-Launcher'})
    response = urllib.request.urlopen(request, timeout=timeout)
    if not response.geturl().startswith('https://'):
        response.close()
        raise ValueError('Pacote de atualização inválido.')
    return response


def _network(opener, url, timeout):
    try:
        return opener(url, timeout)
    except (OSError, HTTPException) as error:
        raise ValueError(OFFLINE) from error


def _read(response, size):
    try:
        return response.read(size)
    except (OSError, HTTPException) as error:
        raise ValueError(OFFLINE) from error


def find_update(current, opener=_open):
    """Newer stable release with a verifiable Windows package, or None."""
    ours = version_key(current)
    if not ours:
        return None
    # GitHub redirects here to the newest release that is neither a draft nor a preview.
    with _network(opener, RELEASES + 'latest', 15) as response:
        page = response.geturl()
    if not page.startswith(RELEASES + 'tag/' + TAG_PREFIX):
        return None
    version = page.removeprefix(RELEASES + 'tag/' + TAG_PREFIX)
    theirs = version_key(version)
    if not theirs or theirs <= ours:
        return None
    name, files = f'Knack-II-Windows-x64-V{version}.zip', f'{RELEASES}download/{TAG_PREFIX}{version}/'
    with _network(opener, files + 'SHA256SUMS.txt', 15) as response:
        lines = _read(response, CHUNK).decode('utf-8', 'replace').splitlines()
    digests = [match[1] for line in lines if (match := re.fullmatch(r'([0-9a-f]{64}) [ *](.+)', line)) and match[2] == name]
    if len(digests) != 1:
        return None
    with _network(opener, files + name, 15) as response:
        size = int(response.headers.get('Content-Length') or 0)
    if not 0 < size <= MAX_PACKAGE:
        return None
    return {'version': version, 'url': files + name, 'size': size, 'sha256': digests[0], 'page': page}


def _sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def _safe(name):
    path = PurePosixPath(name)
    return (bool(name) and not path.is_absolute() and not re.search(r'[\\:\x00-\x1f]', name) and
            str(path) == name and '..' not in path.parts and path.parts[0].lower() != WORK and
            not any(part.endswith(('.', ' ')) for part in path.parts))


def _manifest(data):
    values = json.loads(data)
    if (not isinstance(values, dict) or not all(
            _safe(name) and isinstance(digest, str) and re.fullmatch('[0-9a-f]{64}', digest)
            for name, digest in values.items()) or len({name.lower() for name in values}) != len(values)):
        raise ValueError('Pacote de atualização inválido.')
    return values


def _move(source, target):
    """Rename, waiting briefly for scanners that hold a file just written."""
    for attempt in range(6):
        try:
            return os.replace(source, target)
        except PermissionError:
            if attempt == 5:
                raise
            time.sleep(.2)


def _write_journal(work, journal):
    temporary = work / 'journal.tmp'
    with temporary.open('w', encoding='utf-8') as stream:
        json.dump(journal, stream)
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(temporary, work / 'journal.json')


def _read_journal(work):
    try:
        return json.loads((work / 'journal.json').read_text(encoding='utf-8'))
    except FileNotFoundError:
        return None


def _rollback(root, work, journal):
    backup = work / journal['backup']
    for name in reversed(journal['files']):
        saved = (backup / name).is_file()
        if (saved or name in journal['added']) and (root / name).exists():
            # Windows can rename a running program, but not replace or delete it.
            (work / 'new' / name).parent.mkdir(parents=True, exist_ok=True)
            _move(root / name, work / 'new' / name)
        if saved:
            (root / name).parent.mkdir(parents=True, exist_ok=True)
            _move(backup / name, root / name)
    (work / 'journal.json').unlink(missing_ok=True)


def recover(root):
    """At startup: undo an interrupted update, or drop the leftovers of a finished one."""
    root = Path(root)
    work = root / WORK
    if not (work / 'journal.json').is_file():
        return None
    with user_data_lock(work):
        journal = _read_journal(work)
        if journal is None:
            return None
        if journal['state'] == 'applying':
            _rollback(root, work, journal)
            shutil.rmtree(work / 'new', ignore_errors=True)
            return 'restored'
        # Files the user had changed stay in the backup; the rest came from the old package.
        kept = set(journal['modified'])
        backup = work / journal['backup']
        for name in journal['files']:
            if name not in kept:
                (backup / name).unlink(missing_ok=True)
        for folder in sorted((p for p in backup.rglob('*') if p.is_dir()), reverse=True):
            if not any(folder.iterdir()):
                folder.rmdir()
        if backup.is_dir() and not any(backup.iterdir()):
            backup.rmdir()
        shutil.rmtree(work / 'new', ignore_errors=True)
        (work / 'journal.json').unlink()
        return 'updated'


def _download(info, target, cancel, progress, opener):
    digest, received = hashlib.sha256(), 0
    with _network(opener, info['url'], 30) as response, target.open('wb') as stream:
        while block := _read(response, CHUNK):
            if cancel.is_set():
                raise Cancelled
            received += len(block)
            if received > info['size']:
                break
            digest.update(block)
            stream.write(block)
            progress('download', received * 100 // info['size'])
    if received != info['size'] or digest.hexdigest() != info['sha256']:
        raise ValueError('O download não confere com a release publicada.')


def _unpack(package, info, new, cancel, progress):
    """Extract only manifest files, each verified while it is written."""
    prefix = f"Knack-II-Windows-x64-V{info['version']}/"
    with zipfile.ZipFile(package) as archive:
        members = {item.filename: item for item in archive.infolist() if not item.is_dir()}
        if prefix + MANIFEST not in members:
            raise ValueError('Pacote de atualização inválido.')
        raw = archive.read(prefix + MANIFEST)
        manifest = _manifest(raw)
        if (set(members) != {prefix + name for name in (*manifest, MANIFEST)} or
                not {LAUNCHER, 'VERSION', 'run.py'} <= manifest.keys()):
            raise ValueError('Pacote de atualização inválido.')
        total = sum(item.file_size for item in members.values())
        if total > MAX_UNPACKED:
            raise ValueError('Pacote de atualização inválido.')
        if shutil.disk_usage(new.parent).free < total + 256 * 1024**2:
            raise ValueError('Espaço livre insuficiente para a atualização.')
        done = 0
        for name, expected in manifest.items():
            target, digest = new / name, hashlib.sha256()
            target.parent.mkdir(parents=True, exist_ok=True)
            with archive.open(members[prefix + name]) as source, target.open('wb') as stream:
                while block := source.read(CHUNK):
                    if cancel.is_set():
                        raise Cancelled
                    digest.update(block)
                    stream.write(block)
                    done += len(block)
                    progress('verify', min(100, done * 100 // total))
            if digest.hexdigest() != expected:
                raise ValueError('Pacote de atualização inválido.')
    if (new / 'VERSION').read_text(encoding='utf-8').strip() != info['version']:
        raise ValueError('Pacote de atualização inválido.')
    (new / MANIFEST).write_bytes(raw)
    return manifest


def _apply(root, work, manifest, current, progress):
    try:
        previous = _manifest((root / MANIFEST).read_bytes())
    except (OSError, ValueError):
        previous = {}
    replaced, added, modified = [], [], []
    for name, digest in manifest.items():
        target = root / name
        if not target.exists():
            added.append(name)
            continue
        actual = _sha(target)
        if actual != digest:
            replaced.append(name)
            if previous.get(name) != actual:
                modified.append(name)
    # Files dropped by the new version leave only when they are still the packaged ones.
    dropped = [name for name in previous.keys() - manifest.keys()
               if (root / name).is_file() and _sha(root / name) == previous[name]]
    (replaced if (root / MANIFEST).exists() else added).append(MANIFEST)
    # The launcher goes last: an interruption leaves a program able to undo the change.
    files = sorted([*replaced, *added, *dropped], key=lambda name: (name == LAUNCHER, name == 'VERSION', name))
    backup, number = f'backup-{current}', 1
    while (work / backup).exists():
        number += 1
        backup = f'backup-{current}-{number}'
    journal = {'state': 'applying', 'backup': backup, 'files': files, 'added': added, 'modified': modified}
    _write_journal(work, journal)
    try:
        for index, name in enumerate(files):
            target = root / name
            if name not in added:
                (work / backup / name).parent.mkdir(parents=True, exist_ok=True)
                _move(target, work / backup / name)
            if (work / 'new' / name).is_file():
                target.parent.mkdir(parents=True, exist_ok=True)
                _move(work / 'new' / name, target)
            progress('install', (index + 1) * 100 // len(files))
        _write_journal(work, {**journal, 'state': 'done'})
    except BaseException:
        _rollback(root, work, journal)
        raise


def install(root, info, current, user, cancel, progress, opener=_open):
    """Download, verify and replace the installation. Raises with the old version in place."""
    root, user = Path(root), Path(user)
    work = root / WORK
    try:
        work.mkdir(exist_ok=True)
        (work / 'probe').write_bytes(b'')
        (work / 'probe').unlink()
    except OSError as error:
        raise ValueError('Sem permissão para gravar na pasta do launcher.') from error
    with user_data_lock(work):
        if _read_journal(work):
            raise ValueError('Reinicie o launcher para concluir a atualização anterior.')
        if shutil.disk_usage(work).free < info['size'] + 256 * 1024**2:
            raise ValueError('Espaço livre insuficiente para a atualização.')
        new, package = work / 'new', work / 'package.zip'
        shutil.rmtree(new, ignore_errors=True)
        try:
            _download(info, package, cancel, progress, opener)
            manifest = _unpack(package, info, new, cancel, progress)
            package.unlink()
            if cancel.is_set():
                raise Cancelled
            # A session from another launcher window would mix old and new files.
            with user_data_lock(user):
                _apply(root, work, manifest, current, progress)
        finally:
            package.unlink(missing_ok=True)
            shutil.rmtree(new, ignore_errors=True)
