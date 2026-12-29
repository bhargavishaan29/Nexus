import json
import os
from urllib.request import urlopen


SERVER_URL = os.getenv(
    "NEXUS_METRICS_URL",
    "http://localhost:8000"
)


def get_application_metrics():

    with urlopen(
        SERVER_URL + "/app-metrics",
        timeout=5
    ) as response:
        return json.load(response)


def get_system_metrics():

    with urlopen(
        SERVER_URL + "/metrics",
        timeout=5
    ) as response:
        return json.load(response)


TOOLS = {
    "get_application_metrics": get_application_metrics,
    "get_system_metrics": get_system_metrics
}
def get_application_logs():

    from datetime import datetime
    import math

    log_path = os.getenv(
        "NEXUS_PAYMENT_LOG",
        "logs/payment.jsonl"
    )

    with open(log_path, "rb") as logfile:

        logfile.seek(0, 2)
        size = logfile.tell()

        logfile.seek(max(0, size - 65536))

        lines = logfile.read().splitlines()

        if size > 65536:
            lines = lines[1:]

    logs = []

    for line in lines[-30:]:

        try:
            row = json.loads(line)

            status = row["status_code"]
            duration = float(row["duration_ms"])
            timestamp = datetime.fromisoformat(row["time"])

            if status not in (200, 500, 502, 503):
                continue

            if not math.isfinite(duration) or duration < 0:
                continue

            raw_stages = row.get("stage_timings_ms", {})

            stages = {}

            if isinstance(raw_stages, dict):

                for name in (
                    "application_processing",
                    "database",
                    "external_provider"
                ):

                    value = raw_stages.get(name)

                    if (
                        isinstance(value, (int, float))
                        and not isinstance(value, bool)
                        and math.isfinite(value)
                        and value >= 0
                    ):
                        stages[name] = value

            logs.append({
                "stage_timings_ms": stages,
                "telemetry_kind": (
                    row.get("telemetry_kind")
                    if row.get("telemetry_kind") in (
                        "simulated_stage_timings",
                        "mixed_real_http_and_simulated_stages",
                        "real_database_and_http_stages"
                    )
                    else "unknown"
                ),
                "provider_status_code": (
                    row.get("provider_status_code")
                    if isinstance(
                        row.get("provider_status_code"), int
                    ) and 100 <= row["provider_status_code"] <= 599
                    else None
                ),
                "database_backend_pid": (
                    row.get("database_backend_pid")
                    if isinstance(
                        row.get("database_backend_pid"), int
                    )
                    and row["database_backend_pid"] > 0
                    else None
                ),

                "database_query_started_at": (
                    row.get("database_query_started_at")
                    if isinstance(
                        row.get("database_query_started_at"), str
                    )
                    else None
                ),

                "database_query_finished_at": (
                    row.get("database_query_finished_at")
                    if isinstance(
                        row.get("database_query_finished_at"), str
                    )
                    else None
                ),

                "database_connection_ms": (
                    row.get("database_connection_ms")
                    if isinstance(
                        row.get("database_connection_ms"),
                        (int, float)
                    )
                    and math.isfinite(row["database_connection_ms"])
                    and row["database_connection_ms"] >= 0
                    else None
                ),

                "database_query_ms": (
                    row.get("database_query_ms")
                    if isinstance(
                        row.get("database_query_ms"),
                        (int, float)
                    )
                    and math.isfinite(row["database_query_ms"])
                    and row["database_query_ms"] >= 0
                    else None
                ),

                "database_error": (
                    row.get("database_error")
                    if row.get("database_error") in (
                        "query_canceled",
                        "connection_error",
                        "query_error",
                        "settings_unavailable",
                        "configuration_error"
                    )
                    else None
                ),

                "provider_error": (
                    row.get("provider_error")
                    if row.get("provider_error") in (
                        "http_error",
                        "timeout",
                        "connection_error"
                    )
                    else None
                ),
                "time": timestamp.isoformat(),
                "service": "payment",
                "operation": "payment_processing",
                "duration_ms": duration,
                "status_code": status
            })

        except (ValueError, KeyError, TypeError):
            continue

    return logs


TOOLS["get_application_logs"] = get_application_logs
def get_database_activity():

    from datetime import datetime

    payment_url = os.getenv(
        "NEXUS_PAYMENT_URL",
        "http://localhost:8001"
    )

    with urlopen(
        payment_url + "/diagnostics/database/history",
        timeout=5
    ) as response:

        raw = response.read(262145)

    if len(raw) > 262144:
        raise ValueError("Database history too large")

    records = json.loads(raw)

    history = []

    for row in records[-180:]:

        timestamp = datetime.fromisoformat(
            row["observed_at"]
        )

        if timestamp.tzinfo is None:
            continue

        if row.get("status") != "ok":

            history.append({
                "observed_at": timestamp.isoformat(),
                "status": "unavailable"
            })

            continue

        waits = []

        for wait in row.get("relation_lock_waits", [])[:30]:

            pid = wait.get("blocked_pid")

            if not isinstance(pid, int) or pid <= 0:
                continue

            blockers = [
                b for b in wait.get("blocking_pids", [])[:30]
                if isinstance(b, int) and b > 0
            ]

            if blockers:

                waits.append({
                    "blocked_pid": pid,
                    "blocking_pids": blockers
                })

        history.append({
            "observed_at": timestamp.isoformat(),
            "status": "ok",
            "active_sessions_sampled":
                row["active_sessions_sampled"],
            "blocked_sessions": row["blocked_sessions"],
            "relation_lock_waits": waits
        })

    return history


TOOLS["get_database_activity"] = get_database_activity
