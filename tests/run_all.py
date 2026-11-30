"""Runs every test in tests/ (test_*.py), each in its own process, hidden
and silent (docs/testing_hidden_windows.md), and sums up.

    python tests/run_all.py                 every Windows test
    python tests/run_all.py after_cut       only the tests whose name has "after_cut"
    python tests/run_all.py --linux         also test_linux_*.py, in WSL (Ubuntu-24.04)

A test passes when it exits 0 (its last line is ALL PASSED). Output of a
failed test is printed; every test's full output is kept in
tests/out/<test>.log. Exit code: the number of failed tests.
"""
import os
import subprocess
import sys
import time

TESTS = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(TESTS, "out")
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
TIME_LIMIT = 600          # seconds per test
WSL_DISTRO = "Ubuntu-24.04"


def wsl_path(path):
    drive, rest = os.path.splitdrive(os.path.abspath(path))
    return "/mnt/" + drive[0].lower() + rest.replace("\\", "/")


def main(args):
    linux = "--linux" in args
    names = [a for a in args if not a.startswith("--")]
    tests = sorted(f for f in os.listdir(TESTS) if f.startswith("test_") and f.endswith(".py"))
    if names:
        tests = [f for f in tests if any(n in f for n in names)]
    os.makedirs(OUT, exist_ok=True)
    env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONDONTWRITEBYTECODE="1")
    failed = []
    for name in tests:
        is_linux = name.startswith("test_linux_")
        if is_linux and not linux:
            print(f"skip  {name}  (Linux: --linux runs it in WSL)")
            continue
        if is_linux:
            cmd = ["wsl", "-d", WSL_DISTRO, "-u", "root", "--", "python3", wsl_path(os.path.join(TESTS, name))]
        else:
            cmd = [sys.executable, "-u", os.path.join(TESTS, name)]
        t0 = time.time()
        try:
            done = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace",
                                  env=env, timeout=TIME_LIMIT, creationflags=NO_WINDOW, cwd=TESTS)
            code, output = done.returncode, done.stdout + done.stderr
        except subprocess.TimeoutExpired as exc:
            code = "timeout"
            output = ((exc.stdout or b"").decode("utf-8", "replace") if isinstance(exc.stdout, bytes)
                      else exc.stdout or "")
        with open(os.path.join(OUT, name[:-3] + ".log"), "w", encoding="utf-8") as f:
            f.write(output)
        ok = code == 0
        print(f"{'PASS' if ok else 'FAIL'}  {name}  ({time.time() - t0:.0f} s)", flush=True)
        if not ok:
            failed.append(name)
            fails = [line for line in output.splitlines() if line.startswith("FAIL") or "Error" in line]
            for line in (fails or output.splitlines()[-15:])[:30]:
                print("      " + line[:300])
    print(f"\n{len(failed)} of {len([1 for n in tests if linux or not n.startswith('test_linux_')])} "
          f"failed" + (": " + ", ".join(failed) if failed else ""))
    return len(failed)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
