# SPDX-License-Identifier: GPL-2.0-or-later
"""AMD's official FSR 4 DLLs, fetched from AMD's repository when the player picks FSR 4.

They have their own license and are not part of this project's packages.
"""
import hashlib
import os
from pathlib import Path
import sys
import tempfile

from .app_update import _network, _open, _read
from .storage import application_data_root

SOURCE = ('https://raw.githubusercontent.com/GPUOpen-LibrariesAndSDKs/FidelityFX-SDK/v2.4.0/'
          'Kits/FidelityFX/signedbin/')
FILES = {  # name: (bytes, SHA-256)
    'amd_fidelityfx_loader_vk.dll':
        (39184, '38a56a01fb3565c0757d9f5c1e4e69de4b65e5f2e5769b323b200dc1f142bab9'),
    'amd_fidelityfx_upscaler_vk.dll':
        (36135696, '4a7e895af6e0b615d40a84d59eb8c2b1054ad91cdd0c739567940270d51bdab7'),
}


def missing(folder=None):
    """Files still to fetch; one the player put there, even another version, is kept."""
    folder = Path(folder or application_data_root() / 'fsr4_amd')
    return [name for name in FILES if not (folder / name).is_file()] if sys.platform == 'win32' else []


def install(folder=None, opener=_open):
    folder = Path(folder or application_data_root() / 'fsr4_amd')
    for name in missing(folder):
        size, digest = FILES[name]
        with _network(opener, SOURCE + name, 30) as response:
            data = _read(response, size + 1)
        if len(data) != size or hashlib.sha256(data).hexdigest() != digest:
            raise ValueError('Arquivo do FSR 4 baixado não confere.')
        folder.mkdir(parents=True, exist_ok=True)
        handle, temporary = tempfile.mkstemp(dir=folder, suffix='.tmp')
        try:
            with os.fdopen(handle, 'wb') as stream:
                stream.write(data)
            os.replace(temporary, folder / name)
        finally:
            Path(temporary).unlink(missing_ok=True)
