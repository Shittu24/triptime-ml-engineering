# Container packaging and continuous integration

## Start from the Projects folder

These commands work from the parent `Projects` directory, where the `triptime` folder lives:

```powershell
docker compose -f .\triptime\compose.yaml up --build -d
docker compose -f .\triptime\compose.yaml ps
```

Open http://127.0.0.1:8000/docs. If the earlier Python/Uvicorn process still uses port 8000, stop it first or set `$env:TRIPTIME_PORT = '8001'` before the Compose command and use port 8001. To stop only this Compose project:

```powershell
docker compose -f .\triptime\compose.yaml down
```

From inside `triptime`, the shorter `docker compose up --build -d` works. Compose resolves the default model path relative to its own file, so it does not depend on PowerShell's current directory. `TRIPTIME_MODEL_DIR` can point to another trusted artifact directory. The default frozen model is local and Git-ignored; fresh clones need either an independently reproduced model or a synthetic smoke artifact for packaging verification.

## Image design

- The official Python 3.13.7 slim Debian base is pinned by digest to match the frozen model's Python version. Numerical/ML dependency versions are preserved across Windows and Linux.
- `requirements-linux.lock` omits Windows-only pywin32 and includes the compatible Linux-only Gunicorn dependency required by MLflow. `pip check` validates package metadata during builds. Native `libgomp1` supplies OpenMP support.
- The runtime runs as UID/GID 10001, with an externally mounted read-only model directory. Source code is installed into an immutable container filesystem. The image does not bake in real model binaries, taxi data, `.env` files, local environments, or reports; the build context is allowlisted.
- Compose and smoke checks use a read-only root filesystem, temporary `/tmp`, dropped capabilities, no-new-privileges, two CPUs, and a 2 GiB memory limit. Loopback port binding keeps this local by default.
- Docker health checks call `/ready`. A missing or corrupted model keeps `/health` alive but `/ready` and predictions unavailable.
- The `checks` build target adds test and lint tools and uses synthetic fixtures. The default build target produces the non-root runtime. There is no registry push or deployment in this milestone.

Dependency versions and the base digest are pinned, but package hashes and Debian repository snapshots are not: this is not a claim of byte-for-byte reproducible builds. The runtime currently includes the full MLflow stack because artifact loading shares that environment with training. Splitting out a smaller serving-only environment is future work, not a prerequisite for this capstone.

## Run the same checks locally

From `triptime`:

```powershell
docker build --target checks -t triptime:checks .
docker run --rm triptime:checks
docker build --target runtime -t triptime:local .
.\.venv\Scripts\python.exe scripts/container_smoke.py
```

The smoke driver creates and removes uniquely named containers. It generates a small synthetic median model, then checks healthy startup, single/batch predictions, invalid-input rejection, non-root UID, read-only mounts, and missing/corrupted artifact behavior. It does not download taxi data or leave a server running.

To check the actual frozen artifact against its earlier HTTP predictions:

```powershell
.\.venv\Scripts\python.exe scripts/container_smoke.py --artifact artifacts/experiments/213cefaae46efd68 --expected reports/milestone-3/example-response.json --output reports/milestone-4/real-model-container.json
```

Host checks are also available with `python scripts/ci_check.py`. Ruff checks syntax, undefined names and selected error classes, plus unused imports. One narrow existing unused-import exemption preserves the byte-identical `models.py` required by the frozen prediction-code hash; it does not exempt new modules.

## GitHub Actions

`.github/workflows/ci.yml` runs on pushes, pull requests, and manual dispatch. It builds the Linux checks image, runs the shared lint/test gate, verifies the gate rejects an intentional failed test in an isolated copy, builds the runtime image, and performs synthetic container smoke checks. It uploads JUnit and JSON evidence for 14 days, even on failures. Third-party actions are pinned by commit, permissions are read-only, and obsolete runs on the same ref are cancelled.

The workflow requires no secrets, no cloud account, and no committed model binary. The synthetic artifact proves packaging and inference wiring, not model accuracy. The real model is verified locally and its aggregate evidence can be committed separately.

`scripts/prove_ci_failure.py` copies source/tests into its own temporary directory, adds one failing assertion, runs the actual CI entrypoint, and succeeds only if that gate rejects it. The original tests remain unchanged. Local evidence and hosted evidence are preserved separately. [Run 50220882326](https://github.com/Shittu24/triptime-ml-engineering/actions/runs/50220882326) passed on source commit `30e41972e0c188c9f7a3a1b0a4f2646b8edf85f2`. See [milestone results](../reports/milestone-4/report.md).
