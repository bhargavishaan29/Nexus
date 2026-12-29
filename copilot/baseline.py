import json
from pathlib import Path
from datetime import datetime, timezone


BASELINE_FILE = (
    Path.home() / ".local/state/nexus/payment-db-http-baseline.json"
)


def capture_baseline():

    from .tools import get_application_metrics
    from .analytics import summarize_application_metrics

    rows = get_application_metrics()
    summary = summarize_application_metrics(rows)

    if "average_latency_ms" not in summary:
        raise ValueError("Insufficient baseline data")

    baseline = {
        "captured_at": datetime.now(timezone.utc).isoformat(),
        "metrics": summary
    }

    BASELINE_FILE.parent.mkdir(
        parents=True, exist_ok=True
    )

    BASELINE_FILE.write_text(
        json.dumps(baseline, indent=4)
    )

    return baseline


def compare_with_baseline(current):

    if not BASELINE_FILE.exists():
        return {"status": "baseline unavailable"}

    baseline = json.loads(
        BASELINE_FILE.read_text()
    )["metrics"]

    if (
        "average_latency_ms" not in current
        or baseline["average_latency_ms"] <= 0
    ):
        return {"status": "insufficient data"}

    ratio = (
        current["average_latency_ms"]
        / baseline["average_latency_ms"]
    )

    failure_change = (
        current["failure_rate_percent"]
        - baseline["failure_rate_percent"]
    )

    indicators = []

    if ratio >= 2:
        indicators.append("elevated_latency")

    if failure_change >= 5:
        indicators.append("elevated_failure_rate")

    classification = (
        "degradation_detected"
        if indicators
        else "no_demo_threshold_violation"
    )

    return {
        "baseline_latency_ms": baseline["average_latency_ms"],
        "current_latency_ms": current["average_latency_ms"],
        "latency_ratio": round(ratio, 2),
        "latency_change_percent": round((ratio - 1) * 100, 2),
        "baseline_failure_rate_percent": baseline["failure_rate_percent"],
        "failure_rate_change_percentage_points": round(failure_change, 2),
        "classification": classification,
        "indicators": indicators
    }


if __name__ == "__main__":
    print(capture_baseline())
COMPONENT_BASELINE_FILE = (
    Path.home()
    / ".local/state/nexus/component-db-http-baseline.json"
)


def capture_component_baseline():

    from .tools import get_application_logs
    from .analytics import summarize_application_logs

    summary = summarize_application_logs(
        get_application_logs()
    )

    if summary.get("stage_timing_samples", 0) < 20:
        raise ValueError("Insufficient component samples")

    baseline = {
        "captured_at": datetime.now(
            timezone.utc
        ).isoformat(),
        "stage_duration_ms":
            summary["average_stage_duration_ms"]
    }

    if any(
        value <= 0
        for value in baseline["stage_duration_ms"].values()
    ):
        raise ValueError("Invalid component baseline")

    COMPONENT_BASELINE_FILE.parent.mkdir(
        parents=True, exist_ok=True
    )

    COMPONENT_BASELINE_FILE.write_text(
        json.dumps(baseline, indent=4)
    )

    return baseline


def compare_component_baseline(summary):

    if not COMPONENT_BASELINE_FILE.exists():
        return {"status": "component baseline unavailable"}

    baseline = json.loads(
        COMPONENT_BASELINE_FILE.read_text()
    )["stage_duration_ms"]

    current = summary.get(
        "average_stage_duration_ms", {}
    )

    comparison = {}
    degraded_components = []

    for name, current_ms in current.items():

        baseline_ms = baseline.get(name)

        if baseline_ms is None or baseline_ms <= 0:
            continue

        ratio = current_ms / baseline_ms
        increase_ms = current_ms - baseline_ms

        degraded = (
            ratio >= 2 and increase_ms >= 100
        )

        comparison[name] = {
            "baseline_ms": baseline_ms,
            "current_ms": current_ms,
            "ratio": round(ratio, 2),
            "increase_ms": round(increase_ms, 2),
            "classification": (
                "degraded" if degraded
                else "no_demo_threshold_violation"
            )
        }

        if degraded:
            degraded_components.append(name)

    return {
        "component_comparison": comparison,
        "degraded_components": degraded_components
    }
