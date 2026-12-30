# Local release, replay and rollback demonstration

Roadmap: MLOps/monitoring. Reuses the existing Python environment, MLflow experiment identities, FastAPI/Uvicorn, HTTPX, DuckDB and pytest. No new packages or services. Docker and GitHub Actions remain the existing packaging/CI foundation; this milestone's actual recovery demonstration runs local processes, not containers or AWS.

## Run and evidence

From the `triptime` directory in PowerShell:

```powershell
.\.venv\Scripts\python.exe -E scripts/mlops_demo.py
```

The driver refuses to overwrite an existing run. Its frozen protocol is in `docs/mlops-plan.md`, with a pre-run hash in `reports/milestone-10/plan.json`. Results are in `reports/milestone-10`; local release bundles, runtime copies, historical request rows and server logs are in ignored `artifacts/mlops/milestone10-v1`. It needs the original milestone-2 artifact, February sample and preserved milestone-7/8/9 evidence already available in this workspace. Nothing downloads or trains.

Reproduce in a separate clean workspace with the same dependencies, source revision, original model/data and earlier evidence, retaining the frozen plan but no existing milestone-10 run/results. Do not delete or overwrite the recorded demonstration to rerun it. Check the recorded result without replaying the fault using:

```powershell
.\.venv\Scripts\python.exe -E scripts/build_mlops_report.py
```

That command verifies existing evidence and regenerates the Markdown report/manifest; it does not launch services or rerun inference.

## What is released

Release A and B contain the identical original boosted model and compatible preprocessing. A allows four outstanding inference requests; B allows two. Each has a content-derived release identity, model hash, code/dependency/runtime identities and original MLflow run reference. They are configuration releases, not competing model versions or a throughput experiment. The assistant is not included in these service releases.

`triptime.release_api:create_app` wraps the unchanged API and adds `/release` metadata. The loader verifies the manifest, files, runtime and code before loading trusted artifacts. Hashes detect changes relative to the local manifest; they do not authenticate an untrusted publisher or make pickle files safe. A changed artifact leaves `/health` available while readiness and inference are unavailable. Code must match the manifest: this demonstration does not implement automatic code checkout or cross-environment migration.

The active-state pointer changes only after the running service passes readiness, release/config identity and exact saved-example checks. The driver owns one temporary loopback endpoint and restarts only its own subprocesses. It stops all owned processes at the end, leaving the restored release identity in the local record. It does not change or stop unrelated user services.

## Rejection and recovery sequence

1. Verify release A and make it the active demo release.
2. Verify the selected neural artifact and existing June evaluation/benchmark evidence. Reapply the original MAE/P90/latency gates. A rejected candidate cannot proceed through the eligibility guard; record that the active state remains unchanged. This enforces an already-known result, not a fresh accuracy evaluation.
3. Verify B and activate it. Replay the first ten chronologically sorted records from the existing February sample, with source row as the tie-breaker. Check model identity and exact agreement with direct frozen-model predictions.
4. Stop B, flip one byte in its disposable runtime model copy, and restart on the same endpoint. Pristine bundles and original artifacts remain intact. Detect two consecutive prediction HTTP 5xx responses with readiness 503 and emit one local JSON alert. Stop fault replay immediately.
5. Restore a fresh copy of verified A, restart the same endpoint and confirm release identity, original model hash, four request slots, saved-example values and exact predictions for all ten replay requests. Record one recovery-time observation, then stop the demo service.

The driver saves public aggregate phase counts, one alert, one rejection and one rollback. It keeps historical rows and individual historical predictions local. API middleware logs IDs/status/timing, not request bodies. A deliberately corrupted disposable artifact remains as failed-run evidence and must never be reused as a verified release.

## Limits and finish line

One operational fault demonstrates only artifact-corruption detection and recovery. This does not cover statistical drift, delayed labels, production availability, concurrency, cloud capacity, online accuracy, retraining or external notifications. The failure monitor is a small stateful counter with a fixed condition, not a monitoring platform. Recovery timing includes a local process restart and verification; it is not an SLA.

Completion requires one rejected model, one historical replay scenario, one detected fault/alert and one verified rollback. Stop after the evidence and progress PDF are updated. Deployment is milestone 5 and requires a separately agreed temporary AWS design, budget and runtime. The planned study guide will explain release identity, gate enforcement, readiness versus liveness, replay limits and rollback.
