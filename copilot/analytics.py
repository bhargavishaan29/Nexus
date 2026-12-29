from .baseline import compare_with_baseline
def summarize_application_metrics(rows):

    total_requests = sum(row["requests"] for row in rows)
    total_failures = sum(row["failures"] for row in rows)

    if total_requests <= 0:
        return {"message": "No requests observed"}

    weighted_latency = sum(
        row["avg_seconds"] * row["requests"]
        for row in rows
    ) / total_requests

    return {
        "samples": len(rows),
        "total_requests": total_requests,
        "total_failures": total_failures,
        "failure_rate_percent": round(
            total_failures / total_requests * 100, 2
        ),
        "average_latency_ms": round(
            weighted_latency * 1000, 2
        )
    }


def summarize_system_metrics(rows):

    return {
        "samples": len(rows),
        "average_cpu_percent": round(
            sum(row["cpu"] for row in rows) / len(rows), 2
        ),
        "maximum_cpu_percent": max(
            row["cpu"] for row in rows
        ),
        "average_memory_percent": round(
            sum(row["memory"] for row in rows) / len(rows), 2
        ),
        "maximum_memory_percent": max(
            row["memory"] for row in rows
        ),
        "disk_usage_percent": rows[0]["disk"],
        "scope": "Agent measurements; service attribution unknown"
    }


def summarize_evidence(evidence):

    result = {
        "id": evidence.id,
        "tool": evidence.tool,
        "status": evidence.status
    }

    if evidence.status != "ok" or not evidence.data:
        result["summary"] = "No usable telemetry"
        return result

    if evidence.tool == "get_application_metrics":
        summary = summarize_application_metrics(evidence.data)
        summary["baseline_comparison"] = compare_with_baseline(summary)

    elif evidence.tool == "get_system_metrics":
        summary = summarize_system_metrics(evidence.data)

    else:
        summary = {"message": "Unknown telemetry type"}

    result["summary"] = summary

    return result
