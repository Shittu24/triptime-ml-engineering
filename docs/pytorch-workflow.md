# PyTorch experiment workflow and learning guide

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

## What to understand before moving on

1. **Inputs and embeddings:** each batch has two integer zone indices plus two scaled time values. Each zone index selects a learned vector. Unknown valid zones map to an all-zero reserved vector; invalid zone IDs are rejected.
2. **Forward pass:** concatenate the two zone embeddings and time values; pass them through linear layers, ReLU and optional dropout; Softplus gives a positive duration in minutes.
3. **Loss and gradients:** MAE compares predicted minutes with actual minutes. `backward()` computes derivatives; Adam updates weights. `zero_grad()` prevents unintentional accumulation between batches.
4. **Training versus evaluation:** dropout is active in training and disabled for validation/inference. Early stopping watches May; fitting vocabularies or weights never uses May labels. June is withheld entirely until the selection seal.
5. **Checkpoint choice:** save the lowest validation-error epoch, rank configurations by the average of both fixed seeds, and use seed 42 for the selected artifact. Do not pick a lucky seed on the test set.
6. **Engineering judgment:** a neural network can lose to gradient boosting on tabular inputs. Explain aggregate and unfamiliar-route errors alongside artifact size and latency. The existing API does not change just because a neural model was trained.

Hands-on review: identify tensor shapes for a batch of 32; trace one batch through forward/loss/backward/update; explain the difference between an unseen zone and unseen route; find one learning curve showing improvement or overfitting; reproduce the synthetic deterministic-training test; explain why the selected model should or should not be proposed for a later release.

For the small configuration, a batch of 32 has zone indices shaped `(32, 2)` and scaled time values shaped `(32, 2)`. Each zone embedding produces `(32, 8)`, so concatenation produces `(32, 18)`. The hidden layers produce `(32, 64)` then `(32, 32)`; the final layer and Softplus produce 32 positive duration estimates. Averaging the 32 absolute errors produces a scalar loss. Backpropagation computes parameter gradients; Adam uses them for the next update. Evaluation disables dropout and gradient tracking but uses the same vocabulary and feature conversion.

To reproduce the small deterministic training/reload exercise without accessing taxi data:

```powershell
.\.venv-pytorch\Scripts\python.exe -E -m pytest tests/test_neural.py::test_determinism_reload_batch_parity_and_unknown -q
```

These are review exercises, not a claim that the owner has already demonstrated mastery. No cloud deployment, assistant, or new monitoring platform is part of milestone 7.
