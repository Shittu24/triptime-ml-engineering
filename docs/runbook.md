# TripTime reviewer runbook

Run commands from the repository root in PowerShell. Start Docker Desktop in Linux container mode and use Python 3.13. The first build needs internet access. Neither local path requires AWS credentials.

## 1. Verify packaging without private files

```powershell
docker build --target runtime -t triptime:portfolio-runtime .
docker build --target checks -t triptime:portfolio-checks .
docker run --rm triptime:portfolio-checks python scripts/ci_check.py
python -E scripts/container_smoke.py --image triptime:portfolio-runtime --checks-image triptime:portfolio-checks
```

Expect 64 core tests to pass with five optional modules skipped on the recorded build. The smoke script starts and removes its own containers. Inspect `reports/ci/container-smoke.json`. The synthetic fixture always returns 15 minutes. Missing and corrupt fixtures must return 503 on readiness and prediction while health remains 200. Compare the [recorded result](../reports/milestone-6/smoke.json).

## 2. Train a real model from public data

Use a fresh checkout and Python 3.13.7 on Windows. Skip this section if you already have a trusted compatible experiment. Raw data and trained models are excluded from Git.

```powershell
python -m venv .venv
$py = ".\.venv\Scripts\python.exe"
& $py -E -m pip install -r requirements-dev.lock
& $py -E -m pip install --no-deps -e .
& $py -E -m triptime baseline
$run = Read-Host "Paste the data/runs directory for this run, including its ID"
& $py -E -m triptime train --dataset-run $run
$model = Read-Host "Paste the artifacts/experiments directory including its ID"
& $py -E -m triptime predict --experiment $model --input examples/trips.json
```

Use the directories printed by each command. The [model workflow](model-workflow.md) explains how to evaluate the frozen selection on March. A new run can have different hashes. Never rename a new experiment to match an old ID.

## 3. Inspect predictions and stop the service

```powershell
$env:TRIPTIME_MODEL_DIR = (Resolve-Path $model -ErrorAction Stop).Path
docker compose up --build -d
docker compose ps
```

Wait for healthy status. Visit http://127.0.0.1:8000/docs or test from PowerShell.

```powershell
$api = "http://127.0.0.1:8000"
Invoke-RestMethod "$api/ready"
$trips = Get-Content examples/trips.json -Raw | ConvertFrom-Json
$body = @{trips=$trips} | ConvertTo-Json -Depth 5
Invoke-RestMethod "$api/predict/batch" -Method Post -ContentType application/json -Body $body
docker compose down
Remove-Item Env:TRIPTIME_MODEL_DIR
```

For the original experiment, expect 13.08 and 47.76 minutes in that order. Compare the full [reference response](../reports/milestone-3/example-response.json), ignoring request IDs. For the optional chat dashboard use the [assistant setup](assistant-workflow.md) and [frontend instructions](../README.md#local-browser-demo).

## 4. Respond to failures

- **422** — Check that zones are 1–263 and time is a supported NYC local timestamp. Never send final fare or trip duration.
- **503 with healthy readiness** — Check concurrent requests. Back off according to Retry-After. The worker permits four outstanding requests.
- **503 with failed readiness** — Stop traffic. Check `docker compose logs --tail 30 api`, the experiment path and digest. Keep untrusted serialized models out of the service.
- **Bad release** — Set `TRIPTIME_MODEL_DIR` to the prior verified experiment and run `docker compose up -d --force-recreate`. Recheck readiness, model identity and saved predictions before resuming traffic. See the [timed replay](../reports/milestone-10/report.md) for the separate release exercise.
- **Cloud teardown** — Follow the [Terraform guide](../deploy/aws/README.md). A closed SSH tunnel leaves AWS resources running. Destroy and verify them even after a failed deployment.
