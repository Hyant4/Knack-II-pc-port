"""A breakpoint outside our code names its module even when another filter hides the crash (issue 61)."""
import os
try:
    from tests.native_toolchain import c_compiler
except ModuleNotFoundError:
    from native_toolchain import c_compiler
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
HARNESS = '''
#define _GNU_SOURCE
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <inttypes.h>
#include <windows.h>
#include "runtime.h"
#include "isa_rewrite.h"
static unsigned char *image;
static int gpu_enabled;
static IsaTable *isa_table;
int isa_rewrite_site_of_stub(const IsaTable *t,uintptr_t a) { (void)t; (void)a; return -1; }
int isa_red_zone_site_of_stub(const IsaTable *t,uintptr_t a,uint64_t *s) { (void)t; (void)a; (void)s; return 0; }
const char *isa_kind_name(uint8_t k) { (void)k; return "?"; }
void isa_rewrite_report(const IsaTable *t,FILE *f) { (void)t; (void)f; }
int isa_rewrite_trap(IsaTable *t,uintptr_t a,IsaRegs *r,void *x,uintptr_t *rip) { (void)t; (void)a; (void)r; (void)x; (void)rip; return 0; }
int tlggpu_handle_fault(void *c,void *a) { (void)c; (void)a; return 0; }
void tlggpu_dump_guest_writes(void *c) { (void)c; }
__thread sigjmp_buf *runtime_fault_recover;
void tlg_longjmp(tlg_jmp_buf b,int v) { (void)b; (void)v; ExitProcess(99); }
@SOURCE@
static LONG WINAPI hides_crash(EXCEPTION_POINTERS *info) {
    TerminateProcess(GetCurrentProcess(),info->ExceptionRecord->ExceptionCode);
    return EXCEPTION_EXECUTE_HANDLER;
}
int main(void) {
    AddVectoredExceptionHandler(1,vectored_fault);
    SetUnhandledExceptionFilter(unhandled_fault);
    SetUnhandledExceptionFilter(hides_crash); /* what a driver or overlay may do */
    DebugBreak();
    return 0;
}
'''


@unittest.skipUnless(os.name == 'nt', 'Windows exception handling')
class BreakpointReportTests(unittest.TestCase):
    def test_module_is_named_when_the_final_filter_is_replaced(self):
        source = (ROOT / 'port/src/probe.c').read_text(encoding='utf-8')
        start = source.index('static void describe_address(')
        end = source.index('/* Guest code reads its TCB', start)
        cc = c_compiler()
        env = dict(os.environ, PATH=str(cc.parent) + os.pathsep + os.environ.get('PATH', ''))
        with tempfile.TemporaryDirectory(prefix='knack-breakpoint-') as tmp:
            code, exe = Path(tmp) / 'breakpoint.c', Path(tmp) / 'breakpoint.exe'
            code.write_text(HARNESS.replace('@SOURCE@', source[start:end]), encoding='utf-8')
            build = subprocess.run([str(cc), '-std=c11', '-O2', '-w', '-I' + str(ROOT / 'port/src'), '-I' + str(ROOT / 'port'),
                                    str(code), '-o', str(exe)], env=env, capture_output=True, text=True, timeout=60)
            self.assertEqual(build.returncode, 0, build.stdout + build.stderr)
            run = subprocess.run([str(exe)], env=env, capture_output=True, text=True, timeout=20)
        self.assertEqual(run.returncode, 0x80000003, run.stderr)
        self.assertRegex(run.stderr, r'(?i)Breakpoint: exception 0x80000003 at kernelbase\.dll\+0x')
        self.assertRegex(run.stderr, r'#\d+ breakpoint\.exe\+0x')


if __name__ == '__main__':
    unittest.main()
