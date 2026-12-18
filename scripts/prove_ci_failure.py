"""Verify the real CI gate rejects a failing test in an isolated source copy."""

import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=Path("reports/ci/rejection-proof.json"))
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    with tempfile.TemporaryDirectory(prefix="triptime-ci-probe-") as temporary:
        copy = Path(temporary) / "project"
        copy.mkdir()
        for directory in ("src", "tests", "scripts", "docs"):
            shutil.copytree(root / directory, copy / directory, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        for name in ("pyproject.toml", "requirements-ml.lock"):
            shutil.copy2(root / name, copy / name)
        (copy / "tests/test_ci_gate_probe.py").write_text(
            'def test_intentional_ci_gate_failure():\n    assert False, "intentional CI gate probe"\n', encoding="utf-8")
        env = {**os.environ, "PYTHONPATH": str(copy / "src")}
        result = subprocess.run([sys.executable, str(copy / "scripts/ci_check.py"), "--junit", str(copy / "probe.xml")],
                                cwd=copy, env=env, text=True, capture_output=True, timeout=180)
        output = result.stdout + result.stderr
        expected_failure = result.returncode != 0 and "test_intentional_ci_gate_failure" in output and "1 failed" in output
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps({"expected_failure_observed": expected_failure,
            "gate_exit_code": result.returncode, "injection": "One failing assertion in an isolated temporary test file",
            "gate": "scripts/ci_check.py (same lint/test entrypoint as GitHub Actions)",
            "scope": "Local execution of CI commands; not a GitHub-hosted run", "output": output}, indent=2) + "\n", encoding="utf-8")
        print(f"Expected rejection observed: {expected_failure}; exit code: {result.returncode}")
        if not expected_failure:
            print(output)
            raise SystemExit(1)


if __name__ == "__main__":
    main()
