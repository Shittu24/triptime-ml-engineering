"""Summarize verified API tests and benchmark repetitions for milestone 3."""

import json
from pathlib import Path
import xml.etree.ElementTree as ET

from triptime.download import sha256, write_json

ROOT = Path(__file__).resolve().parents[1]
output = ROOT / "reports/milestone-3"
benchmark = json.loads((output / "benchmark.json").read_text(encoding="utf-8"))
suites = ET.parse(output / "tests.xml").getroot().findall("testsuite")
tests = sum(int(suite.get("tests", 0)) for suite in suites)
failed = sum(int(suite.get("failures", 0)) + int(suite.get("errors", 0)) for suite in suites)
assert failed == 0, "Do not publish passing-test claims when tests failed"
assert benchmark["api_source_sha256"] == sha256(ROOT / "src/triptime/api.py")
assert benchmark["benchmark_source_sha256"] == sha256(ROOT / "scripts/benchmark_api.py")
rows = benchmark["results"]
assert all(set(row["status_counts"]) == {"200"} for row in rows)
lines = ["# Milestone 3: prediction service", "", "## Delivered", "",
         "A FastAPI service around the unchanged frozen milestone-2 model, with single and ordered batch inference, readiness/liveness, metadata, OpenAPI documentation, strict request validation, bounded CPU work, request IDs, and structured request logs.", "",
         f"**{tests} automated tests passed.** API tests cover valid predictions, batch order, bad inputs, malformed JSON, limits, failed startup, unavailable artifacts, inference failure, and overload behavior. The full suite also retains data/model checks. One upstream Starlette warning notes future migration from httpx to httpx2; the current pinned test client works.", "",
         "The real loopback HTTP check matched single and batch predictions to the frozen artifact within 1e-12. The model was not retrained, and March accuracy was not re-evaluated.", "",
         "## HTTP contract", "", "| Endpoint | Result |", "|---|---|",
         "| GET /health | Process liveness |", "| GET /ready | Model readiness, 503 if unavailable |",
         "| GET /model | Frozen model identity and supported inputs |",
         "| POST /predict | One prediction with model hash and request ID |",
         "| POST /predict/batch | 1-100 predictions in request order |", "",
         "API input rules: integer zone IDs 1-263, NYC local ISO timestamp with a T separator, years 2007-2099, no timezone offset, no DST transition dates, and no extra fields. Requests over 256 KiB receive 413; invalid inputs receive 422. Batch validation is all-or-nothing.", "",
         "Four prediction requests at most may be outstanding per process. A single executor runs inference with two native computation threads. Excess work receives 503 with Retry-After. Unexpected model failure returns 500 and marks readiness unavailable. A disconnected caller's unfinished work retains its slot. Liveness remains responsive during blocked inference.", "",
         "## Local HTTP benchmark", "",
         f"Measured: {benchmark['measured_at_utc']}. Model: `{benchmark['model_name']}`.", "",
         f"Model SHA-256: `{benchmark['model_sha256']}`.", "",
         f"Machine: {benchmark['machine']['platform']}; {benchmark['machine']['processor']}; {benchmark['machine']['logical_cpus']} logical CPUs.", "",
         "Runtime: " + ", ".join(f"{name} {value}" for name, value in benchmark["runtime"].items()) + ".", "",
         f"Startup-to-ready observation: {benchmark['startup_to_ready_seconds']:.2f} seconds, including imports, checksum verification, model loading, warmup, and readiness polling. This is one observation, not a cold-start distribution.", "",
         "Workload: repeated synthetic examples, local loopback HTTP/1.1 with persistent connections, one Uvicorn worker, one inference worker, two native threads. Each scenario ran three repetitions with 10 excluded warmup requests per repetition. Percentiles below are end-to-end client latency of successful requests.", "",
         "| Endpoint | Concurrency | Trips/request | Repeat | Requests | p50 ms | p95 ms | p99 ms | Requests/s | Trips/s |",
         "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
for row in rows:
    m = row["latency_ms"]
    lines.append(f"| {row['endpoint']} | {row['concurrency']} | {row['trips_per_request']} | {row['repetition']} | {row['requests']} | {m['p50']:.2f} | {m['p95']:.2f} | {m['p99']:.2f} | {row['successful_requests_per_second']:.2f} | {row['successful_trips_per_second']:.2f} |")
total = sum(row["requests"] for row in rows)
lines += ["", f"All **{total:,} measured requests** returned HTTP 200. Warmups and smoke checks are excluded from that count. Overload rejection is tested separately; this benchmark does not estimate the maximum sustainable capacity.", "",
          "## Limits and reproduction", "", benchmark["limitations"], "",
          "The service is not deployed publicly and has no authentication, TLS, rate limiting across clients, or production monitoring. Large batches may delay single predictions. Local timings vary with machine load, power state, and logging. No service-level guarantee is implied.", "",
          "Run/start and benchmark instructions: [API guide](../../docs/api.md). The benchmark owns and stops its temporary local server; no background server is left running. `openapi.json`, `example-response.json`, `benchmark.json`, and `tests.xml` preserve the API contract and verification evidence.", ""]
(output / "report.md").write_text("\n".join(lines), encoding="utf-8")
write_json(output / "manifest.json", {"outputs": {path.name: sha256(path) for path in sorted(output.iterdir())
                                              if path.is_file() and path.name != "manifest.json"}})
print(f"Published milestone 3 report: {tests} tests, {total} measured requests")
