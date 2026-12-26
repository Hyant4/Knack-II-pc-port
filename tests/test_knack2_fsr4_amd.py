import hashlib
import io
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from port.launcher.knack2 import fsr4_amd


@unittest.skipUnless(sys.platform == 'win32', 'AMD ships these DLLs for Windows only')
class Fsr4AmdTests(unittest.TestCase):
    def test_installs_verified_files_and_keeps_existing(self):
        data = {'a.dll': b'loader', 'b.dll': b'upscaler'}
        files = {name: (len(value), hashlib.sha256(value).hexdigest()) for name, value in data.items()}
        with tempfile.TemporaryDirectory() as root, patch.object(fsr4_amd, 'FILES', files):
            folder = Path(root) / 'fsr4_amd'
            asked = []

            def opener(url, timeout):
                asked.append(url.rsplit('/', 1)[1])
                return io.BytesIO(data[asked[-1]])
            fsr4_amd.install(folder, opener)
            self.assertEqual({p.name: p.read_bytes() for p in folder.iterdir()}, data)
            (folder / 'a.dll').write_bytes(b'newer, from the player')
            fsr4_amd.install(folder, opener)
            self.assertEqual(asked, ['a.dll', 'b.dll'])

    def test_rejects_a_changed_file(self):
        with tempfile.TemporaryDirectory() as root:
            with self.assertRaises(ValueError):
                fsr4_amd.install(root, lambda url, timeout: io.BytesIO(b'x'))
            self.assertEqual(list(Path(root).iterdir()), [])


if __name__ == '__main__':
    unittest.main()
