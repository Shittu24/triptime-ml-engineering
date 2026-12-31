# TripTime

[![TripTime CI](https://github.com/Shittu24/triptime-ml-engineering/actions/workflows/ci.yml/badge.svg)](https://github.com/Shittu24/triptime-ml-engineering/actions/workflows/ci.yml)

**How long will a taxi ride take?** TripTime estimates metered travel time from a pickup zone, an intended destination and a New York departure time. On 100,000 held-out March 2024 trips, its mean absolute error was **4.118 minutes**, down **50.8%** from a training-median baseline.

[Watch the captioned demo](https://github.com/Shittu24/triptime-ml-engineering/raw/refs/heads/main/reports/milestone-6/triptime.webm) · [Run locally](docs/runbook.md) · [Review benchmarks](docs/portfolio.md) · [Inspect the model card](docs/model-card.md)

![Local dashboard with model error by departure hour and the prediction form](docs/dashboard.png)

The dashboard combines a live local predictor and assistant with saved evaluation and recovery results. The AWS demonstration has been torn down. There is no public inference endpoint.

## Architecture

![Offline training, online inference and separate local and cloud deployments](docs/architecture.svg)

| Component | Implementation | Engineering decision |
|---|---|---|
| Data | DuckDB, SQL, Parquet | Validate source files, reject labels crossing the split boundary and sample deterministically. |
| Training | scikit-learn, MLflow, PyTorch | Fit preprocessing on training data and track each candidate. Require a challenger to pass every release gate. |
| Serving | FastAPI, Docker | Load a verified read-only model, validate requests and bound outstanding inference work. |
| Assistant | MiniLM, LangChain, LangGraph, FLAN-T5 | Retrieve project evidence locally. Route numeric estimates through the prediction API. |
| Delivery | GitHub Actions, pytest, Ruff | Test the core service and containers without private data. Check Terraform using a mock provider. |
| Infrastructure | kind, Kubernetes, Terraform, EC2 | Exercise probes and Service routing locally. Use one temporary EC2 host for a private cloud demo. |

## Reproduce the service checks

From the repository root, with Docker running Linux containers and Python 3.13 installed:

```sh
docker build --target runtime -t triptime:local .
docker build --target checks -t triptime:checks .
docker run --rm triptime:checks python scripts/ci_check.py
python -E scripts/container_smoke.py
```

These commands use a **synthetic model** that returns 15 minutes. They check packaging, input validation, readiness and failure handling without AWS, taxi files or a pretrained model. See the [synthetic results](reports/milestone-6/smoke.json) and [separate frozen-model results](reports/milestone-6/frozen.json).

For real estimates, follow the [training and serving runbook](docs/runbook.md) to download public data, train the pipeline and start Compose. Use the experiment directory printed by training. Fitted models, credentials and trip-level data stay outside Git.

## Prediction API

With the trained service running, open [interactive API docs](http://127.0.0.1:8000/docs). This example uses a Monday morning trip from Midtown Center to Upper East Side North.

```http
POST /predict HTTP/1.1
Content-Type: application/json

{"pickup_zone":161,"dropoff_zone":236,"pickup_at":"2024-04-15T08:30:00"}
```

The original model returned **13.08 minutes** rounded for display. The response includes the model version and a request ID. [Batch inference](docs/api.md) accepts up to 100 trips. Compare the [example requests](examples/trips.json) with the [recorded response](reports/milestone-3/example-response.json).

## Model selection and limits

The project uses [NYC TLC yellow taxi records](https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page). Training uses historical drop-off zone as a proxy for intended destination. Fare, actual trip distance and drop-off time are unavailable at prediction time and excluded from inputs.

| Evaluation | Baseline or comparator MAE | Candidate MAE | Decision |
|---|---:|---:|---|
| [March holdout](reports/milestone-2/report.md) | Median 8.365 min | Boosting 4.118 min | Serve the January fit selected in February |
| [June holdout](reports/milestone-7/report.md) | Refit boosting 4.395 min | PyTorch MLP 4.467 min | Retain the original serving model |

The neural challenger passed the CPU latency gate but missed both error gates. Its April training and May selection used a separate timeline. Comparing March and June directly would mix different test populations.

**Route coverage.** March MAE rose from 3.488 minutes on frequent routes to 13.021 on unseen pairs. Results cover eligible trips lasting 1–120 minutes. The service cannot account for live congestion, exact street addresses or pickup wait. See [data rules](docs/data-decisions.md) and [experiment tracking](docs/model-workflow.md).

## Local browser demo

The optional dashboard requires the [assistant environment and index](docs/assistant-workflow.md), [local embedding assets](docs/transformers-workflow.md) and the trusted original experiment. The source-only checkout supports the synthetic checks above. The full browser demo uses the recorded artifact identity.

```powershell
.\.venv-assistant\Scripts\python.exe -E scripts/frontend.py
```

Open [TripTime](http://127.0.0.1:8010/). Ask what TripTime does, then ask how accuracy was measured. Use the structured form for an estimate. The browser remembers the previous documentation topic for short follow-ups.

The [original retrieval workflow](reports/milestone-9/report.md) missed its documentation gate. Grouping adjacent paragraphs and filtering unsuitable supplementary passages before selection helped the [revision](reports/milestone-9/revision-1/report.md) pass 30/30 authored regression cases. The [chat pilot](reports/milestone-10.6/report.md) was evaluated separately. All ten reviewed responses used source wording. These checks do not establish general chatbot accuracy.

## Reliability and deployment

| Check | Observed result |
|---|---|
| [Local API benchmark](reports/milestone-3/report.md) | 1,050 successful requests. Single-client p95 ranged from 39.72 to 45.65 ms across three warm runs. |
| [Container failure handling](reports/milestone-6/frozen.json) | Missing and corrupted artifacts left liveness available while readiness and predictions returned 503. |
| [Release recovery](reports/milestone-10/report.md) | A deliberately corrupted runtime copy triggered one alert. Local rollback restored ten replayed predictions in 11.42 seconds. |
| [Local Kubernetes](deploy/local/README.md) | Verified the model digest and two estimates through a ClusterIP Service. Removed the temporary cluster. |
| [AWS deployment](deploy/aws/README.md) | Terraform provisioned a temporary EC2 host with encrypted EBS. Both predictions matched through a private SSH tunnel. [Cleanup checks](reports/milestone-5/aws.json) found no remaining tagged resources. |

### Implementation challenges

- **Slow startup.** An early request arrived before the model finished loading. Readiness checks now separate an available process from a usable predictor.
- **Container ownership.** A hosted run passed inference checks but left root-owned fixture files. Linux fixture creation now uses the host user's UID and GID, and success is recorded after cleanup.
- **Interrupted deployment.** After an SSH reset, the remote image already existed. The deployment hook compares image identities before repeating the transfer. The AWS CLI subprocess uses UTF-8 for console output.

The [operations runbook](docs/mlops-workflow.md) describes the local replay. The [Terraform guide](deploy/aws/README.md) covers prerequisites, cost assumptions, private access and teardown. The assistant stays local. No managed cloud Kubernetes cluster is required.

## Engineering references

[Training protocol](docs/model-plan.md) · [PyTorch experiment](docs/pytorch-workflow.md) · [Transformer evaluation](docs/transformers-workflow.md) · [Container CI](docs/container-ci.md) · [Release gates](docs/mlops-plan.md) · [Test suite](tests) · [Source code](src/triptime)
