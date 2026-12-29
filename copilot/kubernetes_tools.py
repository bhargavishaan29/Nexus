import json
import subprocess
from pathlib import Path

KUBECONFIG = Path.home() / ".kube/nexus-observer.yaml"
NAMESPACE = "nexus"


def _kubectl(*args):
    if not KUBECONFIG.is_file():
        raise RuntimeError("Observer credentials unavailable")

    command = [
        "kubectl",
        f"--kubeconfig={KUBECONFIG}",
        f"--namespace={NAMESPACE}",
        "--request-timeout=8s",
        *args,
    ]

    result = subprocess.run(
        command,
        capture_output=True,
        text=True,
        timeout=12,
        shell=False,
    )

    if result.returncode != 0:
        raise RuntimeError("Kubernetes diagnostic unavailable")

    if len(result.stdout) > 2_000_000:
        raise RuntimeError("Kubernetes response exceeds limit")

    return result.stdout


def _get_items(resource):
    response = json.loads(
        _kubectl("get", resource, "-o", "json")
    )
    return response.get("items", [])


def get_kubernetes_pods():
    results = []

    for pod in _get_items("pods")[:50]:
        metadata = pod.get("metadata", {})
        status = pod.get("status", {})
        containers = []

        for container in status.get("containerStatuses", []):
            state = container.get("state", {})
            previous = container.get("lastState", {})

            containers.append({
                "name": container.get("name"),
                "ready": container.get("ready", False),
                "restart_count": container.get("restartCount", 0),
                "state": next(iter(state), "unknown"),
                "waiting_reason": state.get(
                    "waiting", {}
                ).get("reason"),
                "terminated_reason": state.get(
                    "terminated", {}
                ).get("reason"),
                "last_termination_reason": previous.get(
                    "terminated", {}
                ).get("reason"),
                "exit_code": state.get(
                    "terminated", {}
                ).get("exitCode"),
                "last_exit_code": previous.get(
                    "terminated", {}
                ).get("exitCode"),
            })

        results.append({
            "pod": metadata.get("name"),
            "namespace": metadata.get("namespace"),
            "phase": status.get("phase"),
            "containers": containers,
            "restart_count": sum(
                c["restart_count"] for c in containers
            ),
        })

    return results


def get_kubernetes_deployments():
    results = []

    for deployment in _get_items("deployments")[:50]:
        spec = deployment.get("spec", {})
        status = deployment.get("status", {})

        results.append({
            "deployment": deployment["metadata"]["name"],
            "desired_replicas": spec.get("replicas", 1),
            "ready_replicas": status.get("readyReplicas", 0),
            "available_replicas": status.get(
                "availableReplicas", 0
            ),
            "updated_replicas": status.get("updatedReplicas", 0),
            "conditions": [
                {
                    "type": condition.get("type"),
                    "status": condition.get("status"),
                    "reason": condition.get("reason"),
                }
                for condition in status.get("conditions", [])
            ],
        })

    return results


def get_kubernetes_events():
    results = []

    for event in _get_items("events"):
        obj = event.get(
            "involvedObject", event.get("regarding", {})
        )
        series = event.get("series", {})

        results.append({
            "type": event.get("type"),
            "reason": event.get("reason"),
            "resource_kind": obj.get("kind"),
            "resource_name": obj.get("name"),
            "count": series.get(
                "count", event.get("count", 1)
            ),
            "observed_at": (
                series.get("lastObservedTime")
                or event.get("lastTimestamp")
                or event.get("eventTime")
                or event.get("metadata", {}).get(
                    "creationTimestamp"
                )
            ),
        })

    results.sort(
        key=lambda e: e["observed_at"] or "",
        reverse=True,
    )

    return results[:30]


def get_kubernetes_resource_metrics():
    response = json.loads(_kubectl(
        "get",
        "--raw",
        "/apis/metrics.k8s.io/v1beta1/namespaces/nexus/pods"
    ))

    results = []

    for pod in response.get("items", [])[:50]:
        results.append({
            "pod": pod["metadata"]["name"],
            "timestamp": pod.get("timestamp"),
            "window": pod.get("window"),
            "containers": [
                {
                    "name": container["name"],
                    "cpu": container["usage"]["cpu"],
                    "memory": container["usage"]["memory"],
                }
                for container in pod.get("containers", [])
            ],
        })

    return results


def get_kubernetes_logs():
    import re
    from collections import Counter

    results = []

    for pod in get_kubernetes_pods():
        name = pod["pod"]

        if not name or not re.fullmatch(
            r"[a-z0-9][a-z0-9.-]{0,252}", name
        ):
            continue

        for container in pod["containers"]:
            cname = container["name"]

            if not cname or not re.fullmatch(
                r"[a-z0-9][a-z0-9-]{0,62}", cname
            ):
                continue

            args = [
                "logs", name, "-c", cname,
                "--tail=40", "--limit-bytes=8192"
            ]

            previous = container["restart_count"] > 0

            if previous:
                args.append("--previous")

            record = {
                "pod": name,
                "container": cname,
                "previous_container": previous,
            }

            try:
                lines = _kubectl(*args).splitlines()

                statuses = Counter()
                errors = 0

                for line in lines:
                    match = re.search(
                        r'"\s+([1-5]\d{2})(?:\s|$)',
                        line
                    )

                    if match:
                        statuses[match.group(1)] += 1

                    if re.search(
                        r"^\s*(ERROR|CRITICAL|FATAL)\b"
                        r"|Traceback \(most recent call last\)",
                        line,
                        re.IGNORECASE,
                    ):
                        errors += 1

                record.update({
                    "status": "ok",
                    "lines_examined": len(lines),
                    "http_status_counts": dict(statuses),
                    "error_lines": errors,
                })

            except (RuntimeError, OSError,
                    subprocess.TimeoutExpired):
                record["status"] = "unavailable"

            results.append(record)

            if len(results) >= 5:
                return results

    return results
