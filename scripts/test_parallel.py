"""Run the test suite in several processes: `make test-fast`.

Each worker takes one file at a time. The slow page tests can
run side by side, so their files are split into small groups. The result is the same as `make test`.
"""
import os
import re
import shutil
import subprocess
import sys
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORKERS = max(2, min(7, (os.cpu_count() or 4) - 3))
SPLIT = ("tests/test_leaderboard.py", "tests/test_page_shell.py", "tests/test_progression.py")
PYTEST = [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider"]
TESTS_PER_UNIT, SLOWEST_SHOWN = 8, 5


def units(files: list[str]) -> list[list[str]]:
    """What one pytest process runs: a whole file, or a few tests of a split file."""
    split = [f for f in files if f in SPLIT]
    out = [[f] for f in sorted(files, key=lambda f: -(ROOT / f).stat().st_size) if f not in split]
    if split:
        listed = subprocess.run([*PYTEST, "--collect-only", *split], cwd=ROOT,
                                capture_output=True, text=True, check=True).stdout
        tests = [line for line in listed.splitlines() if "::" in line]
        out += [tests[i:i + TESTS_PER_UNIT] for i in range(0, len(tests), TESTS_PER_UNIT)]
    return out


def run(unit: list[str]) -> tuple[list[str], float, subprocess.CompletedProcess]:
    start = time.time()
    env = {**os.environ, "SHIP_SENSE_PARALLEL_TESTS": "1"}
    done = subprocess.run([*PYTEST, *unit], cwd=ROOT, env=env, capture_output=True, text=True)
    return unit, time.time() - start, done


def main() -> int:
    files = sys.argv[1:] or sorted(str(p.relative_to(ROOT)) for p in (ROOT / "tests").glob("test_*.py"))
    start, failed, counts, slowest = time.time(), False, Counter(), []
    # Each worker takes the next unit when it is free, so no one is left with the slow files.
    with ThreadPoolExecutor(WORKERS) as pool:
        for unit, seconds, done in pool.map(run, units(files)):
            slowest.append((seconds, unit[0]))
            for number, word in re.findall(r"(\d+) (passed|failed|skipped|errors?)\b", done.stdout[-300:]):
                counts[word] += int(number)
            if done.returncode:
                failed = True
                print(done.stdout, done.stderr)
    for left in (ROOT / "outputs").glob("pytest*"):
        if left.is_dir():
            shutil.rmtree(left, ignore_errors=True)
    for seconds, name in sorted(slowest, reverse=True)[:SLOWEST_SHOWN]:
        print(f"{seconds:5.0f}s {name}")
    print(", ".join(f"{n} {word}" for word, n in counts.items()))
    print(f"{'FAILED' if failed else 'passed'} in {time.time() - start:.0f}s")
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
