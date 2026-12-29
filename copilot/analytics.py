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

    elif evidence.tool == "get_database_activity":
        summary = summarize_database_activity(evidence.data)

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
        row.get("stage_timings_ms", {})
        for row in rows
    ]

    complete_rows = [
        row for row in stage_rows
        if all(name in row for name in stage_names)
    ]

    averages = {}
    sample_counts = {}

    for name in stage_names:

        measurements = [
            row[name]
            for row in stage_rows
            if name in row
        ]

        sample_counts[name] = len(measurements)

        if measurements:

            averages[name] = round(
                sum(measurements) / len(measurements),
                2
            )

    summary["stage_timing_samples"] = len(complete_rows)
    summary["stage_sample_counts"] = sample_counts

    if averages:

        summary["average_stage_duration_ms"] = averages

    if complete_rows and len(complete_rows) == len(rows):

        dominant = max(averages, key=averages.get)
        total_stage_time = sum(averages.values())

        summary["dominant_stage"] = dominant

        if total_stage_time > 0:

            summary["dominant_stage_share_percent"] = round(
                averages[dominant] / total_stage_time * 100,
                2
            )

    summary["telemetry_kind"] = kind

    if kind in (
        "mixed_real_http_and_simulated_stages",
        "real_database_and_http_stages"
    ):

        provider_rows = [
            row for row in rows
            if row.get("provider_status_code") is not None
            or row.get("provider_error")
        ]

        provider_errors = [
            row for row in provider_rows
            if row.get("provider_error")
        ]

        summary["provider_analytics"] = {
            "observed_requests": len(provider_rows),

            "successful_responses": sum(
                row.get("provider_status_code") == 200
                for row in provider_rows
            ),

            "total_errors": len(provider_errors),

            "linked_payment_failures": sum(
                row["status_code"] == 502
                for row in provider_errors
            ),

            "http_errors": sum(
                row.get("provider_error") == "http_error"
                for row in provider_rows
            ),

            "timeouts": sum(
                row.get("provider_error") == "timeout"
                for row in provider_rows
            ),

            "connection_errors": sum(
                row.get("provider_error") == "connection_error"
                for row in provider_rows
            ),

            "average_http_duration_ms": summary.get(
                "average_stage_duration_ms", {}
            ).get("external_provider")
        }

    if kind == "real_database_and_http_stages":

        connections = [
            row["database_connection_ms"]
            for row in rows
            if row.get("database_connection_ms") is not None
        ]

        queries = [
            row["database_query_ms"]
            for row in rows
            if row.get("database_query_ms") is not None
        ]

        database_errors = [
            row for row in rows
            if row.get("database_error")
        ]

        summary["database_analytics"] = {
            "observed_requests": len(rows),

            "connection_samples": len(connections),
            "query_samples": len(queries),

            "average_connection_ms": (
                round(sum(connections) / len(connections), 2)
                if connections else None
            ),

            "average_query_ms": (
                round(sum(queries) / len(queries), 2)
                if queries else None
            ),

            "total_errors": len(database_errors),

            "linked_payment_failures": sum(
                row["status_code"] == 503
                for row in database_errors
            ),

            "canceled_queries": [
                {
                    "backend_pid": row["database_backend_pid"],
                    "started_at": row["database_query_started_at"],
                    "finished_at": row["database_query_finished_at"]
                }
                for row in rows
                if row.get("database_error") == "query_canceled"
                and row["status_code"] == 503
                and row.get("database_backend_pid")
                and row.get("database_query_started_at")
                and row.get("database_query_finished_at")
            ],

            "query_cancellations": sum(
                row.get("database_error") == "query_canceled"
                for row in rows
            ),

            "connection_errors": sum(
                row.get("database_error") == "connection_error"
                for row in rows
            ),

            "query_errors": sum(
                row.get("database_error") == "query_error"
                for row in rows
            ),

            "configuration_errors": sum(
                row.get("database_error") == "configuration_error"
                for row in rows
            )
        }

    return summary
def summarize_database_activity(rows):

    if not rows:
        return {"message": "No database history available"}

    valid = [
        row for row in rows
        if row["status"] == "ok"
    ]

    observations = []

    for row in valid:

        for wait in row["relation_lock_waits"]:

            observations.append({
                "observed_at": row["observed_at"],
                "blocked_pid": wait["blocked_pid"],
                "blocking_pids": wait["blocking_pids"]
            })

    latest = rows[-1]

    latest_available = latest["status"] == "ok"

    return {
        "snapshots": len(rows),
        "valid_snapshots": len(valid),

        "latest_snapshot_status": latest["status"],

        "blocked_sessions_observed": sum(
            row["blocked_sessions"]
            for row in valid
        ),

        "relation_lock_wait_observed": (
            bool(latest.get("relation_lock_waits"))
            if latest_available else None
        ),

        "historical_relation_lock_wait_observed":
            bool(observations),

        "blocking_pids": sorted({
            pid
            for observation in observations
            for pid in observation["blocking_pids"]
        }),

        "lock_observations": observations,

        "observed_at": latest["observed_at"],

        "scope": "Bounded database activity history"
    }
