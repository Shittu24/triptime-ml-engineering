"""Run inside the API pod via kubectl exec -i, using the Service DNS name."""

import json
import math
import os
import sys
from urllib.request import ProxyHandler, Request, build_opener

client = build_opener(ProxyHandler({}))
statuses = {}


def call(path, body=None):
    data = json.dumps(body).encode() if body else None
    request = Request(
        os.environ.get("CHECK_BASE", "http://triptime") + path, data, {"Content-Type": "application/json"}
    )
    with client.open(request, timeout=10) as response:
        statuses[path] = response.status
        if response.status != 200:
            raise RuntimeError(path)
        return json.load(response)


inputs = json.loads(sys.argv[1])
expected = inputs["expected"]
call("/health")
call("/ready")
metadata = call("/model")
batch = call("/predict/batch", {"trips": inputs["trips"]})
identity = {key: expected[key] for key in ("model_name", "model_version")}
for result in (metadata, batch):
    if any(result[key] != value for key, value in identity.items()):
        raise RuntimeError("Unexpected serving model")
pairs = list(zip(batch["duration_minutes"], expected["duration_minutes"], strict=True))
if len(pairs) != 2 or not all(
    math.isclose(a, b, abs_tol=1e-10, rel_tol=0) for a, b in pairs
):
    raise RuntimeError("Saved predictions did not match")
for path in ("/", "/models/experiment"):
    if not os.statvfs(path).f_flag & os.ST_RDONLY:
        raise RuntimeError(f"Writable mount at {path}")
if os.getuid() != 10001:
    raise RuntimeError("Unexpected UID")
print(
    json.dumps(
        dict(
            identity,
            http=statuses,
            matches=len(pairs),
            uid=os.getuid(),
            max_absolute_error_minutes=max(abs(a - b) for a, b in pairs),
            read_only_mounts=["/", "/models/experiment"],
        )
    )
)
