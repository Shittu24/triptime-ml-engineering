from io import BytesIO
from urllib.error import URLError

import pytest

from triptime import download as module


def response(payload=b"fixture"):
    stream = BytesIO(payload)
    stream.headers = {"Content-Length": str(len(payload))}
    return stream


def test_cache_reuse_and_tamper_detection(monkeypatch, tmp_path):
    calls = []
    def fetch(*args, **kwargs):
        calls.append(1)
        return response()
    monkeypatch.setattr(module, "urlopen", fetch)
    target = tmp_path / "raw.parquet"
    first = module.download("https://example.org/source", target)
    assert module.download("https://example.org/source", target) == first
    assert len(calls) == 1
    target.write_bytes(b"changed")
    with pytest.raises(ValueError, match="mismatch"):
        module.download("https://example.org/source", target)


def test_retry_and_partial_cleanup(monkeypatch, tmp_path):
    calls = []
    def fetch(*args, **kwargs):
        calls.append(1)
        if len(calls) == 1:
            raise URLError("temporary failure")
        return response()
    monkeypatch.setattr(module, "urlopen", fetch)
    monkeypatch.setattr(module.time, "sleep", lambda _: None)
    module.download("https://example.org/source", tmp_path / "raw.parquet")
    assert len(calls) == 2
    assert not list(tmp_path.glob("*.part"))


def test_incomplete_download_never_commits(monkeypatch, tmp_path):
    def fetch(*args, **kwargs):
        stream = response()
        stream.headers["Content-Length"] = "100"
        return stream
    monkeypatch.setattr(module, "urlopen", fetch)
    with pytest.raises(OSError, match="Incomplete"):
        module.download("https://example.org/source", tmp_path / "raw.parquet", attempts=1)
    assert not list(tmp_path.iterdir())
