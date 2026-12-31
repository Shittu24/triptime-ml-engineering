variable "operator_cidr" {
  type = string
  validation {
    condition     = can(cidrnetmask(var.operator_cidr)) && endswith(var.operator_cidr, "/32")
    error_message = "Supply one IPv4 address with a /32 prefix."
  }
}

variable "subnet_id" {
  type = string
}

variable "public_key" {
  type = string
}

data "aws_subnet" "demo" {
  id = var.subnet_id
}

data "aws_ami" "linux" {
  owners      = ["amazon"]
  most_recent = true
  filter {
    name   = "name"
    values = ["al2023-ami-2023.*-kernel-6.1-x86_64"]
  }
}

locals {
  release = jsondecode(file("${path.module}/../../reports/milestone-10/release-A.json"))
  tags = {
    Project     = "TripTime"
    Purpose     = "temporary-demo"
    MLflowRun   = local.release.mlflow_run_id
    ModelSHA256 = local.release.model_sha256
  }
}

resource "aws_security_group" "demo" {
  name_prefix = "triptime-demo-"
  vpc_id      = data.aws_subnet.demo.vpc_id
  tags        = local.tags
  ingress {
    protocol    = "tcp"
    from_port   = 22
    to_port     = 22
    cidr_blocks = [var.operator_cidr]
  }
  egress {
    protocol    = "tcp"
    from_port   = 443
    to_port     = 443
    cidr_blocks = ["0.0.0.0/0"]
  }
}

resource "aws_key_pair" "demo" {
  key_name_prefix = "triptime-demo-"
  public_key      = var.public_key
  tags            = local.tags
}

resource "aws_instance" "demo" {
  ami                                  = data.aws_ami.linux.id
  instance_type                        = "t3.medium"
  subnet_id                            = var.subnet_id
  associate_public_ip_address          = true
  vpc_security_group_ids               = [aws_security_group.demo.id]
  key_name                             = aws_key_pair.demo.key_name
  tags                                 = local.tags
  volume_tags                          = local.tags
  instance_initiated_shutdown_behavior = "terminate"
  credit_specification {
    cpu_credits = "standard"
  }
  metadata_options {
    http_tokens                 = "required"
    http_put_response_hop_limit = 1
  }
  root_block_device {
    volume_type           = "gp3"
    volume_size           = 16
    encrypted             = true
    delete_on_termination = true
  }
  user_data_replace_on_change = true
  user_data                   = <<-BOOT
    #!/bin/bash
    set -eu
    shutdown -h +50
    echo "TRIPTIME_KEY $(cat /etc/ssh/ssh_host_ed25519_key.pub)" >/dev/console
    dnf install -y docker
    systemctl enable --now docker
  BOOT

  lifecycle {
    precondition {
      condition     = local.release.model_sha256 == jsondecode(file("${path.module}/../../reports/milestone-3/example-response.json")).model_version && local.release.release_id == jsondecode(file("${path.module}/../../reports/milestone-10/rollback.json")).to_release
      error_message = "The reference model or rollback target changed."
    }
  }
}
