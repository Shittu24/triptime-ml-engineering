# TripTime on AWS from Windows

This is a short, operator-led demo of the prediction API. The local chat
assistant is separate. Run from this directory in PowerShell.

## First use on a new machine

Install Terraform 1.9+, AWS CLI v2, Python 3.13, Windows OpenSSH and Docker
Desktop in Linux container mode. Restore the **trusted** frozen experiment
at `artifacts/experiments/213cefaae46efd68` under the project root. It is
intentionally excluded from Git. Use the intended default AWS account with
a default public subnet in us-east-1. Sign in again when the session expires.

```powershell
aws login
python -E prepare.py
```

Preparation reads the default account, subnet and operator IPv4 address.
It creates a local SSH key if needed and pins the account. The generated
override and inputs are ignored by Git. State, private key and host verification
live under `%LOCALAPPDATA%\TripTime`. Use this same directory and machine for
destroy. Repeat preparation if your IP changes. Never commit state, credentials,
private keys, saved plans, or the trained model.

## Each demo

```powershell
terraform init
terraform plan
terraform apply
```

Review the interactive apply plan before typing yes. Expect one EC2 instance,
a security group, an EC2 key pair and a local Terraform deployment step.
Apply builds the Linux image locally, checks the instance SSH key against
the authenticated console, uploads the image and experiment, starts the
container and verifies readiness and both reference predictions.

```powershell
python -E serve.py show
```

Keep the terminal open. Visit http://127.0.0.1:18000/docs and try POST
/predict with the first object from [examples](../../examples/trips.json).
Expect about 13.08 minutes. The tunnel is local to your machine. Share
your screen for a demonstration. Ctrl+C ends the tunnel only.

```powershell
terraform destroy
terraform state list
python -E verify_cleanup.py
```

Destroy immediately after the demo, including after a failed apply. Confirm
the destroy plan targets only this demo. An empty state list is expected.
The read-only verifier also checks the default account for any remaining
TripTime demo instances, volumes, security groups or key pairs in us-east-1.
Check EC2 for termination, removal of the attached volume, security group
and key pair, and release of the public IP. If interrupted, sign in again
and retry destroy. Preserve state until cleanup succeeds.

## Limits and cost

Start a one-hour timer at apply. The VM requests termination 50 minutes
after startup. Guest shutdown can fail or be cancelled. It leaves the security
group and key pair behind. Always run destroy.

Using [EC2 Linux](https://aws.amazon.com/ec2/instance-types/t3/) at $0.0418/h,
[public IPv4](https://aws.amazon.com/vpc/pricing/) at $0.005/h and the
[gp3 example](https://aws.amazon.com/ebs/pricing/) at $0.08/GB-month,
the estimate is $0.0486 for one hour or $34.98 for 720 hours.
Recheck regional rates, taxes, data transfer and account constraints before
approval. Assume no credits. The $1 planning threshold cannot stop billing.

## Reproducibility

The demo uses a disposable Amazon Linux 2023 x86 host, the locked AWS
provider, Docker runtime target, release A metadata and frozen experiment.
AMI and Docker package updates can change the host. Verify the model digest
and example responses each time. For offline tests use a clean checkout
without a generated override, terraform init -backend=false, terraform
validate and terraform test.
