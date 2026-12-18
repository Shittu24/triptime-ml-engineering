"""Verify an owned container using a synthetic or real, read-only model mount."""

import argparse
from datetime import datetime, timezone
import hashlib
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
TRIPS = [{"pickup_zone": 161, "dropoff_zone": 236, "pickup_at": "2024-04-15T08:30:00"},
         {"pickup_zone": 132, "dropoff_zone": 161, "pickup_at": "2024-04-15T17:00:00"}]


def docker(*arguments):
    return subprocess.run(["docker", *arguments], check=True, text=True, capture_output=True).stdout.strip()


def http(base, path, payload=None):
    body = json.dumps(payload).encode() if payload is not None else None
    request = Request(base + path, data=body, headers={"Content-Type": "application/json"})
    try:
        with urlopen(request, timeout=10) as response:
            return response.status, json.load(response)
    except HTTPError as response:
        return response.code, json.load(response)


def exercise(image, artifact, expected=None, should_be_ready=True):
    name = "triptime-smoke-" + uuid4().hex[:12]
    command = ["run", "--detach", "--name", name, "--read-only", "--tmpfs", "/tmp:rw,nosuid,size=64m",
               "--cap-drop", "ALL", "--security-opt", "no-new-privileges", "--cpus", "2", "--memory", "2g",
               "--publish", "127.0.0.1::8000"]
    if artifact is not None:
        command += ["--mount", f"type=bind,source={artifact.resolve()},target=/models/experiment,readonly"]
    command.append(image)
    try:
        docker(*command)
        port = docker("port", name, "8000/tcp").splitlines()[0].rsplit(":", 1)[1]
        base = "http://127.0.0.1:" + port
        deadline = time.monotonic() + 150
        while True:
            try:
                if http(base, "/health")[0] == 200:
                    break
            except (URLError, TimeoutError, ConnectionError):
                pass
            if time.monotonic() >= deadline:
                raise RuntimeError("Container never became live: " + docker("logs", name))
            time.sleep(.25)
        readiness, _ = http(base, "/ready")
        if not should_be_ready:
            assert readiness == 503
            assert http(base, "/predict", TRIPS[0])[0] == 503
            return {"health": 200, "readiness": readiness, "prediction": 503}
        if readiness != 200:
            raise RuntimeError("Container is not ready: " + docker("logs", name))
        metadata = http(base, "/model")[1]
        single_status, single = http(base, "/predict", TRIPS[0])
        batch_status, batch = http(base, "/predict/batch", {"trips": TRIPS})
        assert single_status == batch_status == 200
        assert math.isclose(single["duration_minutes"], batch["duration_minutes"][0], abs_tol=1e-12, rel_tol=0)
        if expected is not None:
            assert all(math.isclose(a, b, abs_tol=1e-10, rel_tol=0) for a, b in zip(batch["duration_minutes"], expected, strict=True))
        assert http(base, "/predict", {**TRIPS[0], "pickup_zone": 264})[0] == 422
        uid = docker("exec", name, "id", "-u")
        assert uid == "10001"
        security = json.loads(docker("inspect", name))[0]
        assert security["HostConfig"]["ReadonlyRootfs"]
        assert not security["Mounts"][0]["RW"]
        deadline = time.monotonic() + 35
        while docker("inspect", "--format", "{{.State.Health.Status}}", name) != "healthy":
            if time.monotonic() >= deadline:
                raise RuntimeError("Docker readiness healthcheck never became healthy")
            time.sleep(.5)
        return {"health": 200, "readiness": 200, "single_prediction": single["duration_minutes"],
                "batch_predictions": batch["duration_minutes"], "model_version": metadata["model_version"],
                "non_root_uid": uid, "read_only_rootfs": True, "read_only_model_mount": True,
                "invalid_input_status": 422, "docker_health": "healthy"}
    finally:
        subprocess.run(["docker", "rm", "--force", name], capture_output=True, text=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--image", default="triptime:local")
    parser.add_argument("--checks-image", default="triptime:checks")
    parser.add_argument("--artifact", type=Path)
    parser.add_argument("--expected", type=Path, help="Saved example-response JSON for parity against a real artifact")
    parser.add_argument("--output", type=Path, default=Path("reports/ci/container-smoke.json"))
    args = parser.parse_args()
    owned_root = ROOT / "tmp/container-checks"
    owned_root.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="smoke-", dir=owned_root) as temporary:
        temporary = Path(temporary)
        artifact = args.artifact
        expected = None
        if artifact is None:
            artifact = temporary / "synthetic"
            artifact.mkdir()
            # Native Linux bind mounts preserve ownership. Match the host user
            # so TemporaryDirectory can remove the generated fixture afterward.
            identity = ["--user", f"{os.getuid()}:{os.getgid()}"] if os.name == "posix" else []
            docker("run", "--rm", *identity, "--mount", f"type=bind,source={artifact.resolve()},target=/output",
                   args.checks_image, "python", "scripts/make_smoke_artifact.py", "--output", "/output")
            expected = [15.0, 15.0]
        elif args.expected:
            expected = json.loads(args.expected.read_text(encoding="utf-8"))["duration_minutes"]
        valid = exercise(args.image, artifact, expected=expected)
        missing = exercise(args.image, None, should_be_ready=False)
        corrupted = temporary / "corrupted"
        shutil.copytree(artifact, corrupted)
        selection = json.loads((corrupted / "selection.json").read_text(encoding="utf-8"))
        (corrupted / selection["selected_model"] / "model.joblib").write_bytes(b"deliberately corrupted in isolated copy")
        corrupt = exercise(args.image, corrupted, should_be_ready=False)
        image = json.loads(docker("image", "inspect", args.image))[0]
        report = {"verified_at_utc": datetime.now(timezone.utc).isoformat(), "image_id": image["Id"],
                  "image_size_bytes": image["Size"], "python": docker("run", "--rm", args.image, "python", "--version"),
                  "fixture": "real frozen milestone-2 artifact" if args.artifact else "synthetic CI packaging model",
                  "valid_artifact": valid, "missing_artifact": missing, "corrupt_artifact": corrupt,
                  "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                  "owned_containers_removed": True, "parity_checked": expected is not None}
    # Publish success only after temporary fixture cleanup has also succeeded.
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"Container smoke checks passed; evidence: {args.output}")


if __name__ == "__main__":
    main()
