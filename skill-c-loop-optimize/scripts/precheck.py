#!/usr/bin/env python3
"""precheck.py — C/C++ 开发环境前置检查 (cross-platform)

验证当前环境可用于 C/C++ 循环优化（MSVC 编译器）。
用法: precheck.py [--project-dir <dir>]
Exit code: 0=全部通过, 1=有失败项
"""

import sys
import shutil
import subprocess
from pathlib import Path

# MSVC 已知安装路径（VS 版本号 → 路径模式）
_KNOWN_VS_ROOTS = [
    Path(r'C:\Program Files\Microsoft Visual Studio\18\Community'),  # VS 2026
    Path(r'C:\Program Files\Microsoft Visual Studio\2022\Community'),
    Path(r'C:\Program Files\Microsoft Visual Studio\2022\Professional'),
    Path(r'C:\Program Files\Microsoft Visual Studio\2022\Enterprise'),
    Path(r'C:\Program Files\Microsoft Visual Studio\2022\BuildTools'),
    Path(r'C:\Program Files (x86)\Microsoft Visual Studio\2019\Community'),
    Path(r'C:\Program Files (x86)\Microsoft Visual Studio\2019\BuildTools'),
]


def _run(cmd: list[str], timeout: int = 60) -> tuple[str, int]:
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        out = r.stdout.strip() or r.stderr.strip()
        return out, r.returncode
    except FileNotFoundError as e:
        return f'not found: {e.filename}', -1
    except subprocess.TimeoutExpired:
        return '(timeout)', -1
    except OSError as e:
        return f'OS error: {e}', -1


def _find_cl() -> str | None:
    """Search for cl.exe in PATH or known VS install locations."""
    # 1. Check PATH
    p = shutil.which('cl')
    if p:
        return p

    # 2. Search known VS roots
    for root in _KNOWN_VS_ROOTS:
        if not root.exists():
            continue
        for msvc_dir in root.glob(r'VC\Tools\MSVC\*'):
            cl = msvc_dir / 'bin' / 'Hostx64' / 'x64' / 'cl.exe'
            if cl.exists():
                return str(cl)

    return None


def _find_vcvars(cl_path: str) -> str | None:
    """Given cl.exe path, find the matching vcvars64.bat."""
    cl = Path(cl_path)
    # cl.exe is in: .../MSVC/<ver>/bin/Hostx64/x64/cl.exe
    # vcvars64.bat is in: .../Auxiliary/Build/vcvars64.bat
    msvc_dir = cl.parent.parent.parent  # back to MSVC/<ver>
    tools_dir = msvc_dir.parent         # back to Tools
    vc_dir = tools_dir.parent           # back to VC
    vcvars = vc_dir / 'Auxiliary' / 'Build' / 'vcvars64.bat'
    if vcvars.exists():
        return str(vcvars)
    return None


def check(project_dir: str = '') -> int:
    base = Path(project_dir).resolve() if project_dir else Path.cwd().resolve()
    results = []
    all_pass = True
    cl_path = None
    vcvars_path = None

    # 1. cl.exe
    p = _find_cl()
    if p:
        cl_path = p
        out, _ = _run([p], timeout=10)  # cl with no args outputs version
        results.append(('PASS', f'cl.exe: {p}'))
    else:
        all_pass = False
        results.append(('FAIL', 'cl.exe: not found (install VS 2022/2026 with C++ workload)'))

    # 2. vcvars64.bat
    if cl_path:
        vp = _find_vcvars(cl_path)
        if vp:
            vcvars_path = vp
            results.append(('PASS', f'vcvars64.bat: {vp}'))
        else:
            results.append(('WARN', 'vcvars64.bat: not found (compilation may fail without env setup)'))

    # 3. Source files
    src_exts = ('*.c', '*.cpp', '*.cxx', '*.cc', '*.h', '*.hpp')
    src_files = []
    for ext in src_exts:
        src_files.extend(f for f in base.rglob(ext) if 'node_modules' not in f.parts)
    if src_files:
        results.append(('PASS', f'source files: {len(src_files)} C/C++ files found'))
    else:
        all_pass = False
        results.append(('FAIL', 'source files: no .c/.cpp/.h files found'))

    # 4. Makefile or build script detection
    build_files = list(base.glob('Makefile')) + list(base.glob('makefile')) + list(base.glob('build.bat')) + list(base.glob('CMakeLists.txt'))
    if build_files:
        results.append(('INFO', f'build system: {build_files[0].name}'))
    else:
        results.append(('INFO', 'build system: none (will use direct cl.exe invocation)'))

    # 5. clang-format (optional)
    cf = shutil.which('clang-format')
    if cf:
        out, rc = _run([cf, '--version'], timeout=10)
        results.append(('PASS', f'clang-format: {out.splitlines()[0] if rc == 0 else "available"}'))
    else:
        results.append(('WARN', 'clang-format: not found (optional, for code formatting)'))

    # 6. clang-tidy (optional)
    ct = shutil.which('clang-tidy')
    if ct:
        results.append(('PASS', f'clang-tidy: {ct}'))
    else:
        results.append(('INFO', 'clang-tidy: not found (optional, for static analysis)'))

    # 7. .gitignore
    gitignore = base / '.gitignore'
    if gitignore.exists():
        content = gitignore.read_text(encoding='utf-8')
        protected = any(p in content for p in ['_loop_context.md', '_loop_timer.txt', '_loop_stop.txt'])
        results.append(('PASS' if protected else 'WARN',
                       '.gitignore: loop files protected' if protected else
                       '.gitignore: exists but missing _loop_* entries'))
    else:
        results.append(('WARN', '.gitignore: not found (recommended)'))

    # 8. Compiler test
    if cl_path and vcvars_path:
        # Quick sanity: compile and discard a trivial test
        test_file = base / '_loop_test_compile.c'
        test_exe = base / '_loop_test_compile.exe'
        try:
            test_file.write_text('int main(void){return 0;}', encoding='utf-8')
            cmd = f'call "{vcvars_path}" >nul 2>&1 && cl /nologo /TC "{test_file}" /Fe:"{test_exe}" /link /SUBSYSTEM:CONSOLE kernel32.lib >nul 2>&1'
            r = subprocess.run(cmd, shell=True, capture_output=True, timeout=30)
            if r.returncode == 0 and test_exe.exists():
                results.append(('PASS', 'compile test: OK'))
            else:
                results.append(('WARN', 'compile test: FAIL (may need manual env setup)'))
        except Exception:
            results.append(('WARN', 'compile test: FAIL (exception)'))
        finally:
            if test_file.exists():
                test_file.unlink()
            if test_exe.exists():
                test_exe.unlink()

    # 9. Subsystem preference
    results.append(('INFO', 'default compile flags: /utf-8 /O1 /MT /GS- /W4'))

    # Output
    print("=== C/C++ Precheck Results ===")
    for level, msg in results:
        print(f"  {level}  {msg}")
    pass_count = sum(1 for l, _ in results if l == 'PASS')
    fail_count = sum(1 for l, _ in results if l == 'FAIL')
    warn_count = sum(1 for l, _ in results if l in ('WARN', 'INFO'))
    print("---")
    print(f"Summary: {pass_count} pass, {fail_count} fail, {warn_count} warn")
    return 0 if all_pass else 1


def main():
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument('--project-dir', default='')
    args = parser.parse_args()
    sys.exit(check(args.project_dir))


if __name__ == '__main__':
    main()
