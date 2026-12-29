"""Run the tests and the lint in one go: uv run python check.py

Works the same on Windows, Mac, Linux and in the dev container.
"""

import subprocess
import sys

STEPS = [
    ("Tests", [sys.executable, "-m", "pytest", "-q"]),
    ("Lint", [sys.executable, "-m", "ruff", "check", "."]),
]


def main() -> int:
    results = []
    for name, cmd in STEPS:
        print(f"\n=== {name}: {' '.join(cmd[2:])}", flush=True)
        results.append((name, subprocess.run(cmd).returncode == 0))
    print()
    for name, ok in results:
        print(f"{'PASS' if ok else 'FAIL'}  {name}")
    return 0 if all(ok for _, ok in results) else 1


if __name__ == "__main__":
    sys.exit(main())
