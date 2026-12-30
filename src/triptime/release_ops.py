"""Small local release manifests, eligibility checks and replay alert policy."""

from dataclasses import dataclass
import hashlib
from importlib.metadata import version
import json
import math
from pathlib import Path
import platform
import shutil

ROOT = Path(__file__).resolve().parents[2]
SERVING_MODEL = "e0d720e47ecef0414de0b2bebaf8b2eeabef6b6304bc068cc7e7ccc274089e24"
CODE = ["api.py", "release_api.py", "release_ops.py", "training.py", "data.py", "features.py", "models.py",
        "download.py", "evaluation.py", "pipeline.py", "baseline.py"]


def sha(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def write_new(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(value, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()).hexdigest()


def runtime():
    return {"python": platform.python_version(), **{n: version(n) for n in
            ("duckdb", "scikit-learn", "pandas", "numpy", "mlflow", "joblib", "threadpoolctl", "fastapi", "uvicorn", "pydantic")}}


def contained(root, name):
    root = Path(root).resolve()
    path = (root / name).resolve()
    if not path.is_relative_to(root) or path == root:
        raise ValueError("Manifest path must remain inside its root")
    return path


def verify_outputs(root, outputs):
    if not outputs:
        raise ValueError("Empty artifact manifest")
    for name, expected in outputs.items():
        if sha(contained(root, name)) != expected:
            raise ValueError(f"Artifact mismatch: {name}")


def build_release(experiment, destination, label, max_pending):
    experiment, destination = Path(experiment), Path(destination)
    selection = read(experiment / "selection.json")
    verify_outputs(experiment, read(experiment / "experiment.json")["outputs"])
    if selection["selected_model_sha256"] != SERVING_MODEL or max_pending not in (2, 4):
        raise ValueError("This demonstration only packages the verified serving model and planned configurations")
    destination.mkdir(parents=True, exist_ok=False)
    shutil.copytree(experiment, destination / "experiment")
    outputs = {p.relative_to(destination).as_posix(): sha(p) for p in sorted((destination / "experiment").rglob("*")) if p.is_file()}
    manifest = {"schema_version": 1, "label": label, "max_pending": max_pending,
                "model_name": selection["selected_model"], "model_sha256": SERVING_MODEL,
                "experiment": "experiment", "mlflow_run_id": selection["mlflow_runs"][selection["selected_model"]],
                "assistant": None, "runtime": runtime(), "outputs": outputs,
                "code": {"src/triptime/" + n: sha(ROOT / "src/triptime" / n) for n in CODE},
                "dependency_locks": {n: sha(ROOT / n) for n in ("requirements-ml.lock", "requirements-dev.lock")}}
    manifest["release_id"] = digest(manifest)
    write_new(destination / "release.json", manifest)
    return manifest


def verify_release(folder):
    folder = Path(folder)
    manifest = read(folder / "release.json")
    identity = {k: v for k, v in manifest.items() if k != "release_id"}
    if manifest["release_id"] != digest(identity) or manifest["schema_version"] != 1:
        raise ValueError("Release manifest identity mismatch")
    if manifest["model_sha256"] != SERVING_MODEL or manifest["max_pending"] not in (2, 4):
        raise ValueError("Unsupported release configuration")
    if manifest["runtime"] != runtime():
        raise ValueError("Release runtime differs")
    verify_outputs(ROOT, manifest["code"])
    verify_outputs(ROOT, manifest["dependency_locks"])
    verify_outputs(folder, manifest["outputs"])
    return manifest


def evaluate_candidate(test, benchmark, multiplier=2.0):
    """Reapply the already-frozen milestone-7 gates; no new model evaluation."""
    candidate = test["results"]["neural"]["overall"]
    comparator = test["results"]["hist_gradient_boosting_31"]["overall"]
    measures = {"candidate_mae": candidate["mae_minutes"], "comparator_mae": comparator["mae_minutes"],
                "candidate_p90": candidate["p90_absolute_error_minutes"], "comparator_p90": comparator["p90_absolute_error_minutes"]}
    latency = {}
    for batch in (1, 32):
        latency[str(batch)] = {}
        for model in ("neural", "hist_gradient_boosting_31"):
            rows = [r["p95_ms"] for r in benchmark["results"] if r["batch_size"] == batch and r["model"] == model]
            if len(rows) != 3:
                raise ValueError("Expected three latency repetitions per model/workload")
            if any(not math.isfinite(v) or v <= 0 for v in rows):
                raise ValueError("Invalid latency measurement")
            latency[str(batch)][model] = max(rows)
    if any(not math.isfinite(v) or v <= 0 for v in measures.values()) or not math.isfinite(multiplier) or multiplier <= 0:
        raise ValueError("Invalid release-gate measurement")
    gates = {"mae_improves": measures["candidate_mae"] < measures["comparator_mae"],
             "p90_no_worse": measures["candidate_p90"] <= measures["comparator_p90"],
             "latency_within_2x": all(v["neural"] <= multiplier * v["hist_gradient_boosting_31"] for v in latency.values())}
    return {"eligible": all(gates.values()), "gates": gates, "measurements": measures, "worst_p95_ms": latency}


def require_eligible(decision):
    if decision.get("eligible") is not True or not decision.get("gates") or not all(decision["gates"].values()):
        raise ValueError("Candidate rejected by release gate; activation forbidden")


def commit_active(path, manifest, verification):
    """Update local state only after the running service has been verified."""
    if verification.get("passed") is not True or verification.get("release_id") != manifest["release_id"]:
        raise ValueError("Unverified service cannot become active")
    path = Path(path)
    previous = read(path)["active"] if path.exists() else None
    state = {"active": manifest["release_id"], "previous": previous, "max_pending": manifest["max_pending"]}
    temporary = path.with_suffix(".tmp")
    write_new(temporary, state)
    temporary.replace(path)
    return state


@dataclass
class FailureMonitor:
    threshold: int = 2
    consecutive: int = 0
    alerted: bool = False

    def __post_init__(self):
        if self.threshold < 1:
            raise ValueError("Positive alert threshold required")

    def observe(self, status, readiness):
        self.consecutive = self.consecutive + 1 if 500 <= status <= 599 and readiness == 503 else 0
        if self.consecutive >= self.threshold and not self.alerted:
            self.alerted = True
            return {"event": "alert", "condition": "consecutive_prediction_5xx_and_readiness_503",
                    "threshold": self.threshold, "consecutive_failures": self.consecutive}
        return None
