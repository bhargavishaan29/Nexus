import re
from decimal import Decimal


def quantity(value):
    if not isinstance(value, str):
        return None

    match = re.fullmatch(
        r"([0-9]+(?:\.[0-9]+)?)(n|u|m|Ki|Mi|Gi|Ti|k|M|G|T)?",
        value,
    )

    if not match:
        return None

    factors = {
        "n": Decimal("0.000000001"),
        "u": Decimal("0.000001"),
        "m": Decimal("0.001"),
        "Ki": 1024,
        "Mi": 1024 ** 2,
        "Gi": 1024 ** 3,
        "Ti": 1024 ** 4,
        "k": 1000,
        "M": 1000 ** 2,
        "G": 1000 ** 3,
        "T": 1000 ** 4,
        None: 1,
    }

    return Decimal(match.group(1)) * factors[match.group(2)]


def summarize_kubernetes(tool, data):

    if tool == "get_kubernetes_pods":
        unready = []
        waiting = []

        for pod in data:
            containers = pod.get("containers", [])

            if pod.get("phase") == "Succeeded":
                continue

            if (
                pod.get("phase") != "Running"
                or not containers
                or not all(c.get("ready") for c in containers)
            ):
                unready.append(pod["pod"])

            for c in containers:
                reason = c.get("waiting_reason")

                if reason:
                    waiting.append({
                        "pod": pod["pod"],
                        "container": c["name"],
                        "reason": reason,
                    })

        return {
            "pods_sampled": len(data),
            "unready_pods": unready,
            "waiting_containers": waiting,
            "termination_evidence": [
                {
                    "pod": pod["pod"],
                    "container": c["name"],
                    "restart_count": c.get("restart_count", 0),
                    "terminated_reason": c.get("terminated_reason"),
                    "last_termination_reason": c.get(
                        "last_termination_reason"
                    ),
                    "exit_code": c.get("exit_code"),
                    "last_exit_code": c.get("last_exit_code"),
                }
                for pod in data
                for c in pod.get("containers", [])
                if c.get("terminated_reason")
                or c.get("last_termination_reason")
                or c.get("exit_code") is not None
                or c.get("last_exit_code") is not None
            ],
            "total_restarts": sum(
                p.get("restart_count", 0) for p in data
            ),
        }

    if tool == "get_kubernetes_deployments":
        return {
            "deployments_sampled": len(data),
            "availability_shortfalls": [
                {
                    "deployment": d["deployment"],
                    "desired": d["desired_replicas"],
                    "available": d["available_replicas"],
                }
                for d in data
                if d["available_replicas"] < d["desired_replicas"]
            ],
            "deployments": data,
        }

    if tool == "get_kubernetes_events":
        return {
            "events_sampled": len(data),
            "warning_events": [
                e for e in data
                if e.get("type") == "Warning"
            ][:10],
        }

    if tool == "get_kubernetes_resource_metrics":
        containers = []

        for pod in data:
            for c in pod.get("containers", []):
                cpu = quantity(c.get("cpu"))
                memory = quantity(c.get("memory"))

                containers.append({
                    "pod": pod["pod"],
                    "container": c["name"],
                    "cpu_millicores": (
                        round(float(cpu * 1000), 3)
                        if cpu is not None else None
                    ),
                    "memory_mib": (
                        round(float(memory / 1024 ** 2), 2)
                        if memory is not None else None
                    ),
                    "timestamp": pod.get("timestamp"),
                    "window": pod.get("window"),
                })

        return {
            "containers_sampled": len(containers),
            "containers": containers,
        }

    if tool == "get_kubernetes_logs":
        valid = [
            r for r in data
            if r.get("status") == "ok"
        ]

        return {
            "available_log_streams": len(valid),
            "unavailable_log_streams": len(data) - len(valid),
            "lines_examined": sum(
                r["lines_examined"] for r in valid
            ),
            "error_lines": sum(
                r["error_lines"] for r in valid
            ),
            "http_5xx_responses": sum(
                count
                for r in valid
                for code, count in r[
                    "http_status_counts"
                ].items()
                if code.startswith("5")
            ),
        }

    raise ValueError("Unsupported Kubernetes diagnostic tool")
