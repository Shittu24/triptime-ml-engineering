import json
import shutil

import pytest

from triptime import pipeline
from triptime.download import sha256


def test_end_to_end_repeatability_and_integrity(monkeypatch, source_factory, tmp_path):
    train = source_factory([
        ("2024-01-01 12:00:00", "2024-01-01 12:10:00", 1, 2, 1, 1),
        ("2024-01-02 12:00:00", "2024-01-02 12:20:00", 1, 2, 1, 1),
    ], "january.parquet")
    validation = source_factory([
        ("2024-02-01 12:00:00", "2024-02-01 12:25:00", 3, 4, 1, 1),
    ], "february.parquet")
    requested = []
    def local_download(url, destination):
        requested.append(url)
        source = train if "2024-01" in url else validation
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, destination)
        return {"url": url, "sha256": sha256(destination), "bytes": destination.stat().st_size}
    monkeypatch.setattr(pipeline, "download", local_download)
    root = tmp_path / "pipeline"
    first = pipeline.run(root, pipeline.Config())
    before = (first / "metrics.json").stat().st_mtime_ns
    assert pipeline.run(root, pipeline.Config()) == first
    assert (first / "metrics.json").stat().st_mtime_ns == before
    assert not any("2024-03" in url for url in requested)
    manifest = json.loads((first / "manifest.json").read_text())
    assert manifest["splits"]["train"]["sample_rows"] == 2
    report = json.loads((first / "metrics.json").read_text())
    assert report["validation"]["mae_minutes"] == 10
    (first / "metrics.json").write_text("{}")
    with pytest.raises(ValueError, match="checksum mismatch"):
        pipeline.run(root, pipeline.Config())
    assert not (root / ".pipeline.lock").exists()


def test_active_lock_prevents_second_writer(tmp_path):
    with pipeline.workspace_lock(tmp_path):
        with pytest.raises(ValueError, match="Another run"):
            with pipeline.workspace_lock(tmp_path):
                pytest.fail("Second writer acquired the lock")
