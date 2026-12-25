"""Launcher self-update with synthetic packages; no network and no real installation."""
import hashlib
import io
import json
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import patch
import zipfile

from port.launcher.knack2 import app_update as update
from port.launcher.knack2.storage import user_data_lock

OLD = {'Knack II.exe': b'old launcher', 'VERSION': b'0.18.9\n', 'run.py': b'old run', 'port/out/gone.dll': b'gone',
       'docs/same.md': b'same', 'profiles/edited.json': b'packaged'}
NEW = {'Knack II.exe': b'new launcher', 'VERSION': b'0.19.0\n', 'run.py': b'new run', 'port/out/added.dll': b'added',
       'docs/same.md': b'same', 'profiles/edited.json': b'packaged 2'}


class Response(io.BytesIO):
    def __init__(self, data=b'', url='', size=None):
        super().__init__(data)
        self.url, self.headers = url, {'Content-Length': str(len(data) if size is None else size)}

    def geturl(self):
        return self.url


def manifest(files):
    return json.dumps({name: hashlib.sha256(data).hexdigest() for name, data in files.items()}).encode()


def package(files, version='0.19.0', listed=None, extra=()):
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, 'w') as archive:
        for name, data in [*files.items(), (update.MANIFEST, listed or manifest(files)), *extra]:
            archive.writestr(f'Knack-II-Windows-x64-V{version}/{name}', data)
    return stream.getvalue()


def site(data, version='0.19.0', page=None, sums=None, size=None):
    """The three public GitHub addresses the launcher reads."""
    name = f'Knack-II-Windows-x64-V{version}.zip'
    files = f'{update.RELEASES}download/knack2-Version-{version}/'
    if sums is None:
        sums = f"{'1' * 64}  Knack-II-sources-V{version}.zip\n{hashlib.sha256(data).hexdigest()}  {name}\n"
    pages = {update.RELEASES + 'latest': Response(url=page or f'{update.RELEASES}tag/knack2-Version-{version}'),
             files + 'SHA256SUMS.txt': Response(sums.encode()), files + name: Response(data, size=size)}
    return lambda url, timeout: pages[url]


class AppUpdateTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix='knack app update ')
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name) / 'app'
        self.user = Path(temporary.name) / 'user'
        for name, data in {**OLD, update.MANIFEST: manifest(OLD)}.items():
            (self.root / name).parent.mkdir(parents=True, exist_ok=True)
            (self.root / name).write_bytes(data)
        (self.root / 'profiles/edited.json').write_bytes(b'mine')
        (self.root / 'notes.txt').write_bytes(b'user file')
        self.steps = []

    def tree(self):
        return {p.relative_to(self.root).as_posix(): p.read_bytes() for p in self.root.rglob('*')
                if p.is_file() and update.WORK not in p.parts}

    def find(self, data, current='0.18.9', **changes):
        return update.find_update(current, site(data, **changes))

    def install(self, data, cancel=None, info=None):
        update.install(self.root, info or self.find(data), '0.18.9', self.user, cancel or threading.Event(),
                       lambda step, percent: self.steps.append((step, percent)), lambda url, timeout: Response(data))

    def test_only_newer_stable_verifiable_releases_are_offered(self):
        data = package(NEW)
        self.assertEqual(self.find(data)['version'], '0.19.0')
        self.assertEqual(self.find(data, current='0.18.8.1')['version'], '0.19.0')
        for current in ('0.19.0', '0.19.0.1', '1.0.0', 'dev', '0.18.9-rc1'):
            self.assertIsNone(self.find(data, current=current), current)
        for page in ('https://evil.invalid/tag/knack2-Version-0.19.0', update.RELEASES,
                     update.RELEASES + 'tag/knack2-Version-0.19.0-rc1', update.RELEASES + 'tag/other-0.19.0'):
            self.assertIsNone(self.find(data, page=page), page)
        name = 'Knack-II-Windows-x64-V0.19.0.zip'
        for sums in ('', f'{"0" * 63}  {name}', f'{"0" * 64}  other.zip', f'{"0" * 64}  {name}\n{"1" * 64}  {name}'):
            self.assertIsNone(self.find(data, sums=sums), sums)
        for size in (0, update.MAX_PACKAGE + 1):
            self.assertIsNone(self.find(data, size=size), size)

    def test_network_failure_has_one_clear_message(self):
        def offline(url, timeout):
            raise TimeoutError('timed out')
        with self.assertRaisesRegex(ValueError, 'GitHub'):
            update.find_update('0.18.9', offline)

    def test_update_replaces_package_files_and_keeps_the_users(self):
        self.install(package(NEW))
        self.assertEqual(self.tree(), {**NEW, update.MANIFEST: manifest(NEW), 'notes.txt': b'user file'})
        self.assertEqual([step for step, _ in self.steps if step == 'install'][:1], ['install'])
        self.assertEqual(update.recover(self.root), 'updated')
        left = {p.relative_to(self.root / update.WORK).as_posix(): p.read_bytes()
                for p in (self.root / update.WORK).rglob('*') if p.is_file() and p.name != '.session.lock'}
        self.assertEqual(left, {'backup-0.18.9/profiles/edited.json': b'mine'})
        self.assertIsNone(update.recover(self.root))

    def test_bad_downloads_and_packages_change_nothing(self):
        before, good = self.tree(), package(NEW)
        info = self.find(good)
        broken = {'truncated': good[:-5], 'altered': good[:-5] + b'xxxxx', 'longer': good + b'x'}
        for name, data in broken.items():
            with self.subTest(name), self.assertRaises(ValueError):
                self.install(data, info=info)
        listed = json.loads(manifest(NEW))
        packages = {
            'wrong hash': package(NEW, listed=json.dumps({**listed, 'run.py': '0' * 64}).encode()),
            'unlisted file': package(NEW, extra=[('extra.dll', b'x')]),
            'escape': package({**NEW, '../outside.txt': b'x'}),
            'drive': package({**NEW, 'C:/outside.txt': b'x'}),
            'own work folder': package({**NEW, update.WORK + '/journal.json': b'{}'}),
            'other version': package({**NEW, 'VERSION': b'0.20.0\n'}),
            'no launcher': package({k: v for k, v in NEW.items() if k != 'Knack II.exe'}),
            'not a zip': b'nothing',
        }
        for name, data in packages.items():
            with self.subTest(name), self.assertRaises((ValueError, zipfile.BadZipFile)):
                self.install(data)
        self.assertEqual(self.tree(), before)
        self.assertFalse((self.root.parent / 'outside.txt').exists())
        self.assertFalse((self.root / update.WORK / 'package.zip').exists())

    def test_cancel_running_game_and_low_space_change_nothing(self):
        before, data, cancel = self.tree(), package(NEW), threading.Event()
        cancel.set()
        with self.assertRaises(update.Cancelled):
            self.install(data, cancel=cancel)
        with user_data_lock(self.user), self.assertRaisesRegex(ValueError, 'em uso'):
            self.install(data)
        with patch.object(update.shutil, 'disk_usage') as usage, self.assertRaisesRegex(ValueError, 'Espaço'):
            usage.return_value.free = 0
            self.install(data)
        self.assertEqual(self.tree(), before)

    def test_failure_at_any_move_restores_the_old_version(self):
        before, data, real = self.tree(), package(NEW), update._move
        for fail_at in range(1, 14):
            calls = 0

            def replace(source, target):
                nonlocal calls
                calls += 1
                if calls == fail_at:
                    raise PermissionError('file in use')
                return real(source, target)
            with self.subTest(fail_at), patch.object(update, '_move', replace):
                try:
                    self.install(data)
                except PermissionError:
                    pass
                else:
                    self.assertGreater(fail_at, 9)
                    return
            self.assertEqual(self.tree(), before)
        self.fail('The update never completed.')

    def test_next_start_undoes_an_interrupted_update(self):
        before, data = self.tree(), package(NEW)

        class PowerLoss(BaseException):
            pass

        def lose_power(step, percent):
            if step == 'install' and percent > 50:
                raise PowerLoss
        with patch.object(update, '_rollback'), self.assertRaises(PowerLoss):
            update.install(self.root, self.find(data), '0.18.9', self.user, threading.Event(), lose_power,
                           lambda url, timeout: Response(data))
        self.assertNotEqual(self.tree(), before)
        with self.assertRaisesRegex(ValueError, 'Reinicie'):
            self.install(data)
        self.assertEqual(update.recover(self.root), 'restored')
        self.assertEqual(self.tree(), before)


if __name__ == '__main__':
    unittest.main()
