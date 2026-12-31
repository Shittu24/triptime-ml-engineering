"""Run the TripTime exercise against local kind."""

import json
import subprocess
import uuid
import tempfile
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
LOCAL = ROOT / "deploy/local"
MODEL = ROOT / "artifacts/experiments/213cefaae46efd68"


def main():
    if not (MODEL / "experiment.json").is_file():
        raise RuntimeError("Missing frozen experiment")
    kind = shutil.which("kind") or str(ROOT / ".venv/Scripts/kind.exe")
    name = "triptime-" + uuid.uuid4().hex[:10]
    with tempfile.TemporaryDirectory() as folder:
        config = Path(folder) / "kubeconfig"
        spec = {
            "kind": "Cluster",
            "apiVersion": "kind.x-k8s.io/v1alpha4",
            "nodes": [
                {
                    "role": "control-plane",
                    "extraMounts": [
                        {
                            "hostPath": str(MODEL.resolve()),
                            "containerPath": "/triptime-model",
                            "readOnly": True,
                        }
                    ],
                }
            ],
        }
        args = ["--name", name, "--kubeconfig", str(config)]
        try:
            subprocess.run(
                [kind, "create", "cluster", *args, "--config", "-", "--wait", "150s"],
                input=json.dumps(spec),
                text=True,
                check=True,
            )
            subprocess.run(
                [kind, "load", "docker-image", "triptime:5b", "--name", name],
                check=True,
            )
            result = verify(config, name)
        finally:
            subprocess.run([kind, "delete", "cluster", *args], check=True)
            if (
                name
                in subprocess.check_output(
                    [kind, "get", "clusters"], text=True
                ).splitlines()
            ):
                raise RuntimeError("Demo cluster remains")
        result["cluster_removed"] = True
        print(json.dumps(result, indent=2))


def verify(config, namespace):
    def kube(*args, stdin=None):
        return subprocess.check_output(
            [
                "kubectl",
                "--kubeconfig",
                str(config),
                "--context",
                "kind-" + namespace,
                "-n",
                namespace,
                *args,
            ],
            input=stdin,
            text=True,
            encoding="utf-8",
        ).strip()

    manifest = (LOCAL / "api.yaml").read_text()
    payload = json.dumps(
        {
            "trips": json.loads((ROOT / "examples/trips.json").read_text()),
            "expected": json.loads(
                (ROOT / "reports/milestone-3/example-response.json").read_text()
            ),
        }
    )
    kube("create", "namespace", namespace)
    try:
        kube("create", "-f", "-", stdin=manifest)
        kube("rollout", "status", "deployment/triptime", "--timeout=180s")
        result = json.loads(
            kube(
                "exec",
                "-i",
                "deployment/triptime",
                "--",
                "python",
                "-",
                payload,
                stdin=(LOCAL / "check.py").read_text(),
            )
        )
        result["kubernetes"] = json.loads(kube("version", "-o", "json"))[
            "serverVersion"
        ]["gitVersion"]
        result["service"] = json.loads(
            kube("get", "service", "triptime", "-o", "json")
        )["spec"]["type"]
    finally:
        kube("delete", "namespace", namespace, "--timeout=120s")
        if kube("get", "namespace", namespace, "--ignore-not-found", "-o", "name"):
            raise RuntimeError("Demo namespace remains")
    result["namespace_removed"] = True
    return result


if __name__ == "__main__":
    main()
