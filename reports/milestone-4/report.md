# Milestone 4: Container and continuous integration

## Scope

Package the existing frozen-model API for Linux and verify delivery checks from a clean repository checkout. Training, features, and the observed March evaluation are unchanged.

## Local verification

- Windows and Linux: 52 tests passed on each platform, plus Ruff lint checks. One upstream Starlette test-client deprecation warning remains.
- The shared CI entrypoint rejected one deliberately failing assertion in an isolated source copy with exit code 1. The original tests were untouched.
- The real frozen artifact ran in the Linux runtime image and returned 13.079699433885159 and 47.75518994054594 minutes for the two saved examples, matching the Windows API outputs within 1e-10 minutes.
- Synthetic packaging checks returned the expected 15-minute median predictions.
- Both smoke runs checked UID 10001, read-only root/model mounts, healthy Docker readiness, single/batch consistency, and invalid-input status 422.
- Missing and corrupted artifacts kept liveness at 200 while readiness and prediction returned 503. Each smoke driver removed its own containers.
- Compose configuration validated. Runtime inspection confirmed data, artifacts, local environments, credentials file, and tests were absent from `/app`.

The test scratch directory is explicitly project-local so clean Linux checkouts do not depend on a pre-existing cache parent and Windows does not depend on the permissions of an old shared pytest temporary directory.

## Hosted verification

[GitHub Actions run 50220882326](https://github.com/Shittu24/triptime-ml-engineering/actions/runs/50220882326) completed successfully on commit `30e41972e0c188c9f7a3a1b0a4f2646b8edf85f2`. All 52 hosted tests passed. Run metadata and step outcomes are recorded in `ci-run.json`; the downloaded JUnit, rejection proof, and smoke evidence are preserved as `hosted-*` files after verifying the artifact ZIP SHA-256. The workflow checks out the repository, builds the checks image, runs the shared gate, verifies rejection, builds the runtime, and exercises synthetic container behavior. It uploads evidence even if a step fails.

An earlier hosted run passed all prediction and failure checks but exposed root-owned synthetic fixture files during cleanup. The fixture-generating container now uses the host UID/GID on Linux, and success evidence is written only after cleanup completes. See [the diagnostic run](https://github.com/Shittu24/triptime-ml-engineering/actions/runs/50220567317).

## Reproduction

See [container and CI commands](../../docs/container-ci.md). The repository contains no taxi records or trained model binary. Fresh clones can run synthetic checks without those files; real-model inference needs a trusted reproduced artifact mounted separately.

## Boundaries

This milestone implements continuous integration, not cloud deployment. There is no registry push, public endpoint, authentication, production load result, monitoring service, or rollback mechanism. The runtime retains MLflow to match the frozen loading environment. Python and package versions are pinned, but package hashes and OS repository snapshots are not, so byte-identical rebuilds are not claimed. CI's synthetic model is not evidence of taxi prediction accuracy.

The local image IDs and timestamps identify the measured images. Later README or reporting-only changes can alter image metadata without changing the model or API implementation. The frozen model's checksum remains `e0d720e47ecef0414de0b2bebaf8b2eeabef6b6304bc068cc7e7ccc274089e24`.
