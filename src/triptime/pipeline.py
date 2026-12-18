"""Orchestrate a repeatable local baseline run without touching the test month."""

from contextlib import contextmanager
from dataclasses import asdict, dataclass
import hashlib
import json
import logging
from pathlib import Path
import platform
import tempfile

import duckdb

from triptime.baseline import evaluate, markdown
from triptime.data import month_bounds, prepare
from triptime.download import download, sha256, write_json

LOGGER = logging.getLogger(__name__)
SOURCE_BASE = "https://d37ci6vzurychx.cloudfront.net/trip-data"


@dataclass(frozen=True)
class Config:
    train_month: str = "2024-01"
    validation_month: str = "2024-02"
    sample_size: int = 100_000
    seed: int = 42

    def validate(self) -> None:
        _, train_end = month_bounds(self.train_month)
        validation_start, _ = month_bounds(self.validation_month)
        if train_end > validation_start:
            raise ValueError("Training must precede validation without overlap")
        if self.sample_size < 1:
            raise ValueError("sample_size must be positive")


@contextmanager
def workspace_lock(root: Path):
    root.mkdir(parents=True, exist_ok=True)
    lock = root / ".pipeline.lock"
    try:
        stream = lock.open("x", encoding="utf-8")
    except FileExistsError as error:
        raise ValueError(f"Another run may be active: {lock}. Remove a stale lock only after checking processes.") from error
    try:
        with stream:
            stream.write("TripTime baseline pipeline is running\n")
        yield
    finally:
        lock.unlink(missing_ok=True)


def code_fingerprint() -> str:
    digest = hashlib.sha256()
    for path in sorted(Path(__file__).parent.glob("*.py")):
        digest.update(path.name.encode())
        digest.update(path.read_bytes())
    return digest.hexdigest()


def run(root: Path, config: Config) -> Path:
    config.validate()
    root = root.resolve()
    with workspace_lock(root):
        sources = {}
        paths = {}
        for split, month in (("train", config.train_month), ("validation", config.validation_month)):
            name = f"yellow_tripdata_{month}.parquet"
            paths[split] = root / "raw" / name
            sources[split] = download(f"{SOURCE_BASE}/{name}", paths[split])
        provenance = {
            "config": asdict(config), "sources": sources,
            "code_sha256": code_fingerprint(),
            "runtime": {"python": platform.python_version(), "duckdb": duckdb.__version__},
            "sampling": "lowest MD5(seed:physical_source_row), source row tie-break; after filtering",
            "filter_policy": "exclusive ordered reasons; known zones 1..263; 1..120 minute duration",
            "timezone_policy": "naive NYC local time; exclude either endpoint on DST transition dates",
        }
        run_id = hashlib.sha256(json.dumps(provenance, sort_keys=True).encode()).hexdigest()[:16]
        target = root / "runs" / run_id
        if target.exists():
            manifest = json.loads((target / "manifest.json").read_text(encoding="utf-8"))
            if manifest["provenance"] != provenance:
                raise ValueError("Run provenance mismatch")
            for name, expected in manifest["outputs"].items():
                if sha256(target / name) != expected:
                    raise ValueError(f"Run output checksum mismatch: {name}")
            LOGGER.info("Reusing verified run %s", run_id)
            return target

        target.parent.mkdir(parents=True, exist_ok=True)
        # All derived files become visible together only after the run succeeds.
        with tempfile.TemporaryDirectory(prefix=".building-", dir=target.parent) as temporary:
            staging = Path(temporary) / "run"
            staging.mkdir()
            splits = {}
            with duckdb.connect() as connection:
                connection.execute("SET threads = 2")
                connection.execute("SET memory_limit = '1GB'")
                for split, month in (("train", config.train_month), ("validation", config.validation_month)):
                    LOGGER.info("Validating and sampling %s", month)
                    splits[split] = prepare(connection, paths[split], month,
                                            staging / f"{split}.parquet", config.sample_size, config.seed)
                report = evaluate(connection, staging / "train.parquet", staging / "validation.parquet")
            write_json(staging / "metrics.json", report)
            (staging / "report.md").write_text(markdown(report, splits), encoding="utf-8")
            outputs = {path.name: sha256(path) for path in sorted(staging.iterdir())}
            write_json(staging / "manifest.json", {
                "run_id": run_id, "provenance": provenance, "splits": splits, "outputs": outputs,
            })
            staging.rename(target)
        LOGGER.info("Completed run %s", run_id)
        return target
