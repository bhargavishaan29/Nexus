import json
from pathlib import Path
from datetime import datetime, timezone


BASELINE_FILE = (
    Path.home() / ".local/state/nexus/payment-baseline.json"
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
