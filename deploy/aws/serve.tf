resource "terraform_data" "serve" {
  triggers_replace = [
    aws_instance.demo.id, local.release.model_sha256,
    filesha256("serve.py"), filesha256("../local/check.py"),
    filesha256("../../Dockerfile"), filesha256("../../requirements-linux.lock"),
    filesha256("../../pyproject.toml"),
    { for f in fileset("../../src/triptime", "*.py") : f => filesha256("../../src/triptime/${f}") }
  ]
  provisioner "local-exec" {
    command = "python -E serve.py"
    environment = {
      DEMO_HOST = aws_instance.demo.public_ip
      DEMO_ID   = aws_instance.demo.id
    }
  }
}

output "demo_host" {
  value     = aws_instance.demo.public_ip
  sensitive = true
}
