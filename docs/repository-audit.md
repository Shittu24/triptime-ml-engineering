# Milestone 5A | Repository audit

The repository contains source, dependency locks, test fixtures, aggregate reports and the progress PDF. The NYC zone lookup is public reference data. The example requests and assistant cases are synthetic. Historical replay rows, trained models, local environments, tracking stores and infrastructure state stay outside Git.

For publication, the new JUnit reports use a generic hostname and relative project paths. The Python package inventory uses a relative editable-install location. The original byte streams remain in the ignored local archive. Published checksums and dependent manifest references reflect those metadata edits. Model decisions, numerical results and sealed candidate code were preserved.

## Reproducing the checks

Use the core environment described in the README and run `python scripts/ci_check.py`. Optional neural, transformer and assistant tests require their documented environments. GitHub Actions builds the checks image, exercises deliberate failure detection and tests the runtime using a synthetic model.

## Deployment boundary

The existing Dockerfile packages the prediction API. It expects an external trusted model directory and exposes health and readiness checks. The browser demo also requires web assets, local reports, MiniLM, the retrieval index and the assistant dependencies. FLAN-T5 needs its own local cache for generation. The web demo is outside the current image. Plan the first Kubernetes exercise around the API and confirm its model version and example predictions.
