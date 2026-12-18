"""The shared local/CI lint and test gate. Any failed command fails this gate."""

import argparse
from pathlib import Path
import subprocess
import sys


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--junit", type=Path, default=Path("reports/ci/tests.xml"))
    args = parser.parse_args()
    args.junit.parent.mkdir(parents=True, exist_ok=True)
    root = Path(__file__).resolve().parents[1]
    for command in (
        [sys.executable, "-m", "ruff", "check", "src", "tests", "scripts"],
        [sys.executable, "-m", "pytest", "-q", "--tb=short", f"--junitxml={args.junit.resolve()}"],
    ):
        result = subprocess.run(command, cwd=root)
        if result.returncode:
            return result.returncode
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
