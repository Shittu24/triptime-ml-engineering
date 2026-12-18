"""Snapshot installed ML runtime dependency closure without unrelated environment packages."""

from importlib.metadata import distribution
from pathlib import Path

from packaging.requirements import Requirement
from packaging.utils import canonicalize_name

ROOTS = ["duckdb", "numpy", "pandas", "scikit-learn", "mlflow", "joblib", "threadpoolctl"]
pending = [(name, "") for name in ROOTS]
seen, packages = set(), {}
while pending:
    name, extra = pending.pop()
    key = (canonicalize_name(name), extra)
    if key in seen:
        continue
    seen.add(key)
    metadata = distribution(name)
    packages[canonicalize_name(metadata.metadata["Name"])] = metadata.version
    for entry in metadata.requires or []:
        requirement = Requirement(entry)
        if requirement.marker is None or requirement.marker.evaluate({"extra": extra}):
            pending.append((requirement.name, ""))
            pending.extend((requirement.name, value) for value in requirement.extras)
output = Path(__file__).resolve().parents[1] / "requirements-ml.lock"
output.write_text("# Resolved ML runtime dependencies: Windows, Python 3.13.7.\n"
                  "# Regenerate deliberately after dependency updates; install with pip -r.\n" +
                  "\n".join(f"{name}=={packages[name]}" for name in sorted(packages)) + "\n", encoding="utf-8")
print(f"Recorded {len(packages)} dependencies in {output.name}")
