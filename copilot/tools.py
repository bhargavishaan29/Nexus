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

            if status not in (200, 500, 502):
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
                    "mixed_real_http_and_simulated_stages"
                    if row.get("telemetry_kind")
                    == "mixed_real_http_and_simulated_stages"
                    else "simulated_stage_timings"
                ),
                "provider_status_code": (
                    row.get("provider_status_code")
                    if isinstance(
                        row.get("provider_status_code"), int
                    ) and 100 <= row["provider_status_code"] <= 599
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
