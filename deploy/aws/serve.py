"""Terraform creation hook and interactive SSH tunnel for the local demo."""

import gzip
import ipaddress
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time

from prepare import HERE, KEY, PRIVATE, aws

ROOT = HERE.parents[1]
MODEL = ROOT / "artifacts/experiments/213cefaae46efd68"
IMAGE = "triptime:demo"
KNOWN = PRIVATE / "known_hosts"


def ssh(host, *args, tunnel=False, **kwargs):
    options = [
        "-i",
        str(KEY),
        "-o",
        "IdentitiesOnly=yes",
        "-o",
        "ServerAliveInterval=15",
        "-o",
        "BatchMode=yes",
        "-o",
        "StrictHostKeyChecking=yes",
        "-o",
        "ConnectTimeout=10",
        "-o",
        f"UserKnownHostsFile={KNOWN.as_posix()}",
    ]
    if tunnel:
        options += [
            "-o",
            "ExitOnForwardFailure=yes",
            "-N",
            "-L",
            "127.0.0.1:18000:127.0.0.1:8000",
        ]
    return subprocess.run(
        ["ssh", *options, "ec2-user@" + host, *args], check=True, **kwargs
    )


def package(folder):
    if not (MODEL / "experiment.json").is_file():
        raise RuntimeError("Missing frozen model")
    subprocess.run(
        ["docker", "build", "--target", "runtime", "-t", IMAGE, "."],
        cwd=ROOT,
        check=True,
        timeout=420,
    )
    with tarfile.open(folder / "model.tar.gz", "w:gz") as tar:
        tar.add(MODEL, arcname="model")
    with gzip.open(folder / "image.gz", "wb", compresslevel=1) as out:
        with subprocess.Popen(
            ["docker", "save", IMAGE], stdout=subprocess.PIPE
        ) as proc:
            shutil.copyfileobj(proc.stdout, out, 1024 * 1024)
            if proc.wait():
                raise RuntimeError("Image export failed")


def authenticate(host, instance):
    for _ in range(28):
        console = aws(
            "ec2", "get-console-output", "--instance-id", instance, "--latest"
        )
        match = re.search(
            r"TRIPTIME_KEY (ssh-ed25519 [A-Za-z0-9+/=]+)", console.get("Output") or ""
        )
        if match:
            KNOWN.write_text(host + " " + match[1] + "\n")
            return
        time.sleep(5)
    raise RuntimeError("Host key unavailable. Destroy demo and inspect boot logs.")


RUN = """docker run -d --name triptime --init --read-only --tmpfs /tmp:rw,nosuid,size=64m
--security-opt no-new-privileges --cap-drop ALL --cpus 2 --memory 2g
--log-opt max-size=2m --log-opt max-file=2
-p 127.0.0.1:8000:8000 -v "$PWD/model:/models/experiment:ro" triptime:demo""".replace(
    "\n", " "
)


def image_matches(host, folder):
    with tarfile.open(folder / "image.gz", "r:gz") as image:
        manifest = json.load(image.extractfile("manifest.json"))
        digest = manifest[0]["Config"].split("/")[-1].removesuffix(".json")
    if not re.fullmatch("[0-9a-f]{64}", digest):
        raise RuntimeError("Unexpected Docker config digest")
    remote = ssh(
        host,
        "sudo docker image inspect --format '{{.Id}}' triptime:demo 2>/dev/null || true",
        capture_output=True,
        text=True,
        timeout=20,
    )
    return remote.stdout.strip() == "sha256:" + digest


def deploy():
    host = str(ipaddress.IPv4Address(os.environ["DEMO_HOST"]))
    with tempfile.TemporaryDirectory(dir=PRIVATE) as tmp:
        from pathlib import Path

        folder = Path(tmp)
        package(folder)
        authenticate(host, os.environ["DEMO_ID"])
        ssh(
            host,
            "cloud-init status --wait >/dev/null && sudo docker info >/dev/null",
            timeout=480,
        )
        if not image_matches(host, folder):
            with (folder / "image.gz").open("rb") as stream:
                ssh(host, "sudo docker load", stdin=stream, timeout=900)
            if not image_matches(host, folder):
                raise RuntimeError("Remote image differs from the local build")
        with (folder / "model.tar.gz").open("rb") as stream:
            ssh(host, "tar xzf -", stdin=stream, timeout=90)
        ssh(
            host,
            "sudo docker rm -f triptime >/dev/null 2>&1 || true; sudo " + RUN,
            timeout=60,
        )
        ssh(
            host,
            "for i in $(seq 1 60); do curl -fsS http://127.0.0.1:8000/ready 2>/dev/null && exit 0; sleep 2; done; exit 1",
            timeout=140,
        )
        payload = json.dumps(
            {
                "trips": json.loads((ROOT / "examples/trips.json").read_text()),
                "expected": json.loads(
                    (ROOT / "reports/milestone-3/example-response.json").read_text()
                ),
            }
        )
        result = ssh(
            host,
            "sudo docker exec -i -e CHECK_BASE=http://127.0.0.1:8000 triptime python - "
            + shlex.quote(payload),
            input=(HERE.parent / "local/check.py").read_bytes(),
            capture_output=True,
            timeout=45,
        )
        print(result.stdout.decode())
        (PRIVATE / "verification.json").write_bytes(result.stdout)


if __name__ == "__main__":
    if sys.argv[1:] == ["show"]:
        host = subprocess.check_output(
            ["terraform", "output", "-raw", "demo_host"], cwd=HERE, text=True
        )
        print(
            "Open http://127.0.0.1:18000/docs in your browser. Ctrl+C closes the tunnel."
        )
        ssh(str(ipaddress.IPv4Address(host.strip())), tunnel=True)
    else:
        deploy()
