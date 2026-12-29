import json
import os
import subprocess
from pathlib import Path

home = Path.home()
admin = home / ".kube/nexus-k3d-admin.yaml"
target = home / ".kube/nexus-observer.yaml"

command = ["kubectl", "--kubeconfig", str(admin)]

source = json.loads(subprocess.check_output(
    command + [
        "config", "view", "--raw",
        "--flatten", "--minify", "-o", "json"
    ],
    text=True
))

cluster = source["clusters"][0]

assert cluster["cluster"].get("certificate-authority-data")
assert not cluster["cluster"].get("insecure-skip-tls-verify")

token = subprocess.check_output(
    command + [
        "create", "token", "nexus-observer",
        "-n", "nexus", "--duration=8h"
    ],
    text=True
).strip()

config = {
    "apiVersion": "v1",
    "kind": "Config",
    "clusters": [cluster],
    "users": [{
        "name": "nexus-observer",
        "user": {"token": token}
    }],
    "contexts": [{
        "name": "nexus-observer",
        "context": {
            "cluster": cluster["name"],
            "user": "nexus-observer",
            "namespace": "nexus"
        }
    }],
    "current-context": "nexus-observer"
}

fd = os.open(
    target,
    os.O_WRONLY | os.O_CREAT | os.O_TRUNC,
    0o600
)

os.fchmod(fd, 0o600)

with os.fdopen(fd, "w") as file:
    json.dump(config, file, indent=2)

print("Restricted kubeconfig created:", target)
