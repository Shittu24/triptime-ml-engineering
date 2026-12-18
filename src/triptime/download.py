"""Download immutable, checksummed source files with retry and cache validation."""

import hashlib
from http.client import HTTPException
import json
import logging
import os
from pathlib import Path
import tempfile
import time
from urllib.error import URLError
from urllib.request import Request, urlopen

LOGGER = logging.getLogger(__name__)


def sha256(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def write_json(path: Path, value: object) -> None:
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def download(url: str, destination: Path, attempts: int = 3) -> dict:
    """Reuse verified bytes; never silently accept changed or untracked raw data.

    The pipeline serializes writers using a workspace lock. A crash between the
    raw-file and receipt renames leaves an untracked file and fails closed.
    """
    if attempts < 1:
        raise ValueError("attempts must be positive")
    destination.parent.mkdir(parents=True, exist_ok=True)
    receipt_path = destination.with_suffix(destination.suffix + ".json")
    if destination.exists() or receipt_path.exists():
        if not (destination.exists() and receipt_path.exists()):
            raise ValueError(f"Incomplete cache at {destination}; move the file/receipt aside and retry")
        receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
        if receipt["url"] != url or receipt["sha256"] != sha256(destination):
            raise ValueError(f"Source cache mismatch: {destination}; preserve it and use a new data directory")
        LOGGER.info("Verified cached source %s", destination.name)
        return receipt

    for attempt in range(attempts):
        descriptor, name = tempfile.mkstemp(dir=destination.parent, suffix=".part")
        temporary = Path(name)
        try:
            LOGGER.info("Downloading %s (attempt %d)", url, attempt + 1)
            with os.fdopen(descriptor, "wb") as output:
                with urlopen(Request(url, headers={"User-Agent": "TripTime/0.1"}), timeout=60) as response:
                    expected = response.headers.get("Content-Length")
                    while chunk := response.read(1024 * 1024):
                        output.write(chunk)
            size = temporary.stat().st_size
            if size == 0 or (expected is not None and size != int(expected)):
                raise OSError("Incomplete download")
            receipt = {"url": url, "sha256": sha256(temporary), "bytes": size}
            temporary.replace(destination)
            receipt_temp = receipt_path.with_suffix(".json.part")
            write_json(receipt_temp, receipt)
            receipt_temp.replace(receipt_path)
            return receipt
        except (OSError, URLError, HTTPException) as error:
            # Once the source is committed, do not overwrite it on a receipt failure.
            if destination.exists() or attempt + 1 == attempts:
                raise
            LOGGER.warning("Download failed: %s; retrying", error)
            time.sleep(2 ** attempt)
        finally:
            temporary.unlink(missing_ok=True)
    raise RuntimeError("Download attempts exhausted")
