# PyTorch experiment workflow

This optional experiment lives alongside the frozen service. See [the protocol](pytorch-experiment-plan.md) for the fixed data and model-selection rules. Installing PyTorch is unnecessary for the original API or its container.

## Environment

From the `triptime` project directory in PowerShell, using Python 3.13.7:

```powershell
.\.venv\Scripts\python.exe -E -m venv .venv-pytorch
.\.venv-pytorch\Scripts\python.exe -E -m pip install -r requirements-pytorch.lock
.\.venv-pytorch\Scripts\python.exe -E -m pip install --no-deps -e .
.\.venv-pytorch\Scripts\python.exe -E -m pip check
.\.venv-pytorch\Scripts\python.exe -E -m pytest -q
```

Use `-E` in this workspace: a machine-level PYTHONPATH points at an unrelated Spark installation. Ignoring Python environment variables prevents those global packages from leaking into the experiment; it does not change the machine settings. The isolated lock targets Windows/CPU. The CPU wheel source follows the [official PyTorch installation guide](https://pytorch.org/get-started/locally/). No CUDA toolkit, torchvision or torchaudio is needed for this tabular regression exercise. The core requirements files remain unchanged. Core CI without PyTorch skips the optional neural test module; run the isolated suite to exercise it.

## Stages

Run each stage separately and inspect its evidence. The runner records source, dependency, protocol and output hashes and refuses changed or partial experiments instead of silently overwriting results.

```powershell
.\.venv-pytorch\Scripts\python.exe -E scripts/pytorch_experiment.py prepare-train
.\.venv-pytorch\Scripts\python.exe -E scripts/pytorch_experiment.py pilot
.\.venv-pytorch\Scripts\python.exe -E scripts/pytorch_experiment.py train
.\.venv-pytorch\Scripts\python.exe -E scripts/pytorch_experiment.py test
.\.venv-pytorch\Scripts\python.exe -E scripts/pytorch_experiment.py benchmark
.\.venv-pytorch\Scripts\python.exe -E scripts/pytorch_experiment.py snapshot
```

`prepare-train` downloads April only. `pilot` uses 10,000 April rows for two epochs and fixes the runtime limits without May data. `train` then obtains May, fits two classical comparators and eight neural runs, and seals the winning configuration and fixed seed-42 artifact. `test` verifies this seal before downloading June. June becomes observed after that stage; do not tune against it. `benchmark` uses fixed April examples, not a new accuracy evaluation. `snapshot` copies aggregate JSON evidence, never trip-level Parquet or model binaries, to reports/milestone-7.

Artifacts: `artifacts/neural/milestone7-v1`. Separate local MLflow tracking: `artifacts/neural/tracking/mlflow.db`. An existing completed stage is verified and reused; it does not retrain. A partial search requires investigation and an explicit repair record, not automatic retry. Do not remove locks while another run is active. Only load trusted local model artifacts.

To inspect the recorded runs locally, start the existing MLflow UI on a separate port and stop it with Ctrl+C afterward:

```powershell
.\.venv-pytorch\Scripts\python.exe -E -m mlflow ui --backend-store-uri sqlite:///artifacts/neural/tracking/mlflow.db --host 127.0.0.1 --port 5001
```

Open http://127.0.0.1:5001 and select `TripTime-PyTorch-April-June`. Compare validation runs using their epoch metrics and inspect the three final-test records separately. The [milestone report](../reports/milestone-7/report.md) provides the aggregate comparison, slices, latency and decision. The protocol is retained as the preregistered plan; execution status belongs in the report and progress tracker.

After all stages finish, verify the recorded MLflow metrics/checkpoint and generate the aggregate report and learning-curve chart:

```powershell
.\.venv-pytorch\Scripts\python.exe -E scripts/verify_pytorch_evidence.py
.\.venv\Scripts\python.exe -E scripts/build_pytorch_report.py
```

The verification command expects the local frozen artifacts and the recorded original-service check. The report command uses the aggregate snapshot and passing test XML files; it neither trains models nor accesses trip records.
