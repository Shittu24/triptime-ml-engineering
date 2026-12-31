"""Read-only confirmation after terraform destroy, using the prepared default profile."""

import subprocess

from prepare import HERE, PRIVATE, aws


def main():
    if (
        aws("sts", "get-caller-identity")["Account"]
        != (PRIVATE / "account").read_text()
    ):
        raise RuntimeError("Default AWS account changed.")
    state = subprocess.check_output(["terraform", "state", "list"], cwd=HERE, text=True)
    if state.strip():
        raise RuntimeError(
            "Terraform state still has entries. Review terraform destroy."
        )
    filters = [
        "Name=tag:Project,Values=TripTime",
        "Name=tag:Purpose,Values=temporary-demo",
    ]
    reservations = aws("ec2", "describe-instances", "--filters", *filters)[
        "Reservations"
    ]
    instances = [i for r in reservations for i in r["Instances"]]
    counts = {
        "active_or_stopped_instances": sum(
            i["State"]["Name"] != "terminated" for i in instances
        )
    }
    for operation, field in [
        ("describe-volumes", "Volumes"),
        ("describe-security-groups", "SecurityGroups"),
        ("describe-key-pairs", "KeyPairs"),
    ]:
        counts[field] = len(aws("ec2", operation, "--filters", *filters)[field])
    print("Terraform state empty. Remaining TripTime demo resources:", counts)
    if any(counts.values()):
        raise RuntimeError("Check AWS for resources before closing the demo.")


if __name__ == "__main__":
    main()
