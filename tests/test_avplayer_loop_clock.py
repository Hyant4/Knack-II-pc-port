"""Looped AVPlayer video keeps its own frame rate. No game, GPU or decoder."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
try:
    from tests.native_toolchain import c_compiler
except ModuleNotFoundError:
    from native_toolchain import c_compiler

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT/'port/gpu/shadps4/core/libraries/avplayer/avplayer_source.cpp'


class AvPlayerLoopClock(unittest.TestCase):
    def test_looped_video_is_delivered_at_its_own_rate(self):
        cc = c_compiler()
        cxx = cc.with_name('clang++.exe') if os.name == 'nt' else Path(shutil.which('c++') or '')
        if not cxx.is_file():
            self.skipTest('Installed C++ compiler is required')
        source = SOURCE.read_text(encoding='utf-8')
        methods = []
        for begin, end in (
            ('bool AvPlayerSource::GetVideoData(AvPlayerFrameInfoEx&', '\nbool AvPlayerSource::GetAudioData('),
            ('u64 AvPlayerSource::CurrentTime()', '\nvoid AvPlayerSource::ReleaseAVPacket('),
        ):
            start = source.index(begin)
            methods.append(source[start:source.index(end, start)])
        code = '\n'.join(methods).replace('std::chrono::high_resolution_clock', 'TestClock')
        code = code.replace('high_resolution_clock::now()', 'TestClock::now()')
        env = {k: v for k, v in os.environ.items() if not k.startswith(('TLG_', 'SDL_'))}
        env['PATH'] = str(cc.parent)+os.pathsep+env.get('PATH', '')
        with tempfile.TemporaryDirectory(prefix='knack-avplayer-loop-clock-') as folder:
            folder = Path(folder)
            (folder/'avplayer_delivery.inc').write_text(code, encoding='utf-8')
            exe = folder/'clock.exe'
            build = subprocess.run([str(cxx), '-std=c++20', '-O2', '-Wall', '-Wextra', '-Werror',
                                    '-I'+str(folder), str(ROOT/'tests/test_avplayer_loop_clock.cpp'),
                                    '-o', str(exe)],
                                   env=env, capture_output=True, text=True, timeout=60)
            self.assertEqual(build.returncode, 0, build.stdout+build.stderr)
            run = subprocess.run([str(exe)], env=env, capture_output=True, text=True, timeout=10)
            self.assertEqual(run.returncode, 0, run.stdout+run.stderr)


if __name__ == '__main__':
    unittest.main()
