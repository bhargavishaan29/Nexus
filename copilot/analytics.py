from .baseline import compare_component_baseline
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

    elif evidence.tool == "get_application_logs":
        summary = summarize_application_logs(evidence.data)
        summary["component_baseline_comparison"] = (
            compare_component_baseline(summary)
        )

    else:
        summary = {"message": "Unknown telemetry type"}
    result["summary"] = summary

    return result
def summarize_application_logs(rows):

    if not rows:
        return {"message": "No logs available"}

    kind = rows[-1].get(
        "telemetry_kind",
        "simulated_stage_timings"
    )

    rows = [
        row for row in rows
        if row.get("telemetry_kind", "simulated_stage_timings")
        == kind
    ]

    durations = [
        row["duration_ms"] for row in rows
    ]

    failures = [
        row for row in rows
        if row["status_code"] >= 400
    ]

    summary = {
        "operation": "payment_processing",
        "total_log_entries": len(rows),
        "successful_requests": len(rows) - len(failures),
        "failed_requests": len(failures),
        "average_duration_ms": round(
            sum(durations) / len(durations), 2
        ),
        "maximum_duration_ms": round(max(durations), 2)
    }

    stage_names = [
        "application_processing",
        "database",
        "external_provider"
    ]

    stage_rows = [
        row["stage_timings_ms"]
        for row in rows
        if all(
            name in row.get("stage_timings_ms", {})
            for name in stage_names
        )
    ]

    if stage_rows:

        averages = {
            name: round(
                sum(row[name] for row in stage_rows)
                / len(stage_rows), 2
            )
            for name in stage_names
        }

        dominant = max(averages, key=averages.get)

        total_stage_time = sum(averages.values())

        summary["stage_timing_samples"] = len(stage_rows)
        summary["average_stage_duration_ms"] = averages
        summary["dominant_stage"] = dominant
        summary["telemetry_kind"] = kind

        if total_stage_time > 0:
            summary["dominant_stage_share_percent"] = round(
                averages[dominant] / total_stage_time * 100,
                2
            )

    summary["telemetry_kind"] = kind

    if kind == "mixed_real_http_and_simulated_stages":

        provider_errors = [
            row for row in rows
            if row.get("provider_error")
        ]

        summary["provider_analytics"] = {
            "observed_requests": len(rows),

            "successful_responses": sum(
                row.get("provider_status_code") == 200
                for row in rows
            ),

            "total_errors": len(provider_errors),

            "linked_payment_failures": sum(
                row["status_code"] == 502
                and bool(row.get("provider_error"))
                for row in rows
            ),

            "http_errors": sum(
                row.get("provider_error") == "http_error"
                for row in rows
            ),

            "timeouts": sum(
                row.get("provider_error") == "timeout"
                for row in rows
            ),

            "connection_errors": sum(
                row.get("provider_error") == "connection_error"
                for row in rows
            ),

            "average_http_duration_ms": summary.get(
                "average_stage_duration_ms", {}
            ).get("external_provider")
        }

    return summary
