"""One-time Windows setup. No AWS writes."""

import ipaddress
import json
import os
import subprocess
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
PRIVATE = Path(os.environ["LOCALAPPDATA"]) / "TripTime"
KEY = PRIVATE / "demo"


def aws(*args):
    return json.loads(
        subprocess.check_output(
            [
                "aws",
                *args,
                "--profile",
                "default",
                "--region",
                "us-east-1",
                "--output",
                "json",
            ],
            env={**os.environ, "AWS_CLI_OUTPUT_ENCODING": "UTF-8"},
            timeout=45,
        )
    )


def prepare():
    account = aws("sts", "get-caller-identity")["Account"]
    PRIVATE.mkdir(exist_ok=True)
    state = PRIVATE / "terraform.tfstate"
    owner = PRIVATE / "account"
    if owner.exists() and owner.read_text() != account:
        raise RuntimeError("AWS account changed. Check existing demo state first.")
    owner.write_text(account)
    subnet = aws(
        "ec2",
        "describe-subnets",
        "--filters",
        "Name=default-for-az,Values=true",
        "Name=state,Values=available",
    )["Subnets"]
    if not subnet:
        raise RuntimeError(
            "No default subnet found. Review networking before proceeding."
        )
    with urllib.request.urlopen(
        "https://checkip.amazonaws.com", timeout=15
    ) as response:
        ip = ipaddress.IPv4Address(response.read().decode().strip())
    if not KEY.exists():
        subprocess.run(
            [
                "ssh-keygen",
                "-q",
                "-t",
                "ed25519",
                "-N",
                "",
                "-C",
                "triptime",
                "-f",
                str(KEY),
            ],
            check=True,
        )
    profile = PRIVATE / "config"
    profile.write_text(
        "[profile triptime]\ncredential_process = aws configure export-credentials --profile default --format process\n"
    )
    override = {
        "terraform": {"backend": {"local": {"path": state.as_posix()}}},
        "provider": {
            "aws": {
                "allowed_account_ids": [account],
                "profile": "triptime",
                "shared_config_files": [profile.as_posix()],
            }
        },
    }
    (HERE / "local_override.tf.json").write_text(json.dumps(override))
    inputs = {
        "operator_cidr": f"{ip}/32",
        "subnet_id": sorted(s["SubnetId"] for s in subnet)[0],
        "public_key": KEY.with_suffix(".pub").read_text().strip(),
    }
    (HERE / "demo.auto.tfvars.json").write_text(json.dumps(inputs))
    print("Ready. State and SSH private key stay under LocalAppData/TripTime.")


if __name__ == "__main__":
    prepare()
