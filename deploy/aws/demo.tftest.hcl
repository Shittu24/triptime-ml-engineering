mock_provider "aws" {}

variables {
  operator_cidr = "192.0.2.10/32"
  subnet_id     = "subnet-0123456789abcdef0"
  public_key    = "ssh-ed25519 example-only"
}

run "bounded_demo" {
  command = plan
  assert {
    condition = length(aws_security_group.demo.ingress) == 1 && alltrue([
      for r in aws_security_group.demo.ingress :
      r.protocol == "tcp" && r.from_port == 22 && r.to_port == 22 && length(r.cidr_blocks) == 1 && contains(r.cidr_blocks, var.operator_cidr)
    ])
    error_message = "Only operator SSH should be reachable."
  }
  assert {
    condition     = aws_instance.demo.instance_type == "t3.medium" && aws_instance.demo.credit_specification[0].cpu_credits == "standard" && aws_instance.demo.instance_initiated_shutdown_behavior == "terminate"
    error_message = "Unexpected compute or termination policy."
  }
  assert {
    condition     = alltrue([for d in aws_instance.demo.root_block_device : d.encrypted && d.delete_on_termination && d.volume_size == 16 && d.volume_type == "gp3"]) && length(aws_instance.demo.root_block_device) == 1
    error_message = "Expected one encrypted disposable disk."
  }
}

run "reject_public_ssh" {
  command = plan
  variables {
    operator_cidr = "0.0.0.0/0"
  }
  expect_failures = [var.operator_cidr]
}
