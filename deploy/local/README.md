# TripTime local Kubernetes exercise

Phase 5B applies the Stage 7 MLOps skills to the existing FastAPI prediction image.
It uses Docker Desktop in Linux container mode, kubectl and standalone kind
(tested with v0.33.0). Put kind on PATH or in .venv/Scripts/kind.exe.
Docker Desktop's built-in Kubernetes feature can stay disabled.
The browser assistant stays in its existing environment. No AWS resources
or publication of the application image are needed.

From the TripTime repository root, with the original experiment available locally:

```powershell
docker build --target runtime -t triptime:5b .
.\.venv\Scripts\python.exe -E deploy/local/run.py
```

The runner creates a single-node kind cluster with a unique name and a private
temporary kubeconfig. It loads the local image and maps only the frozen experiment
into the node at /triptime-model. The model is mounted read-only. The API runs as UID 10001
with a read-only root, writable temporary memory, a two-CPU limit and 2 GiB of
memory. Startup and readiness use /ready. Liveness uses /health.

After rollout, check.py runs inside the pod and sends requests to the Service
DNS name on port 80. It checks both model identifiers, the two saved predictions
within 1e-10 minutes, and the runtime mount flags. These checks establish serving
consistency. Predictive accuracy is evaluated separately in milestone 2.

The runner removes its namespace and cluster in cleanup blocks, checks removal
and prints aggregate results on success. If interrupted, use `kind get clusters`
and match the generated triptime name against the creation log before running
`kind delete cluster --name <generated-name>`. Leave other clusters alone.
