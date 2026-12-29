import time

from datetime import datetime, timezone
from urllib.request import Request, urlopen

from .tools import get_application_logs
from .analytics import summarize_application_logs
from .baseline import compare_component_baseline


def set_fault(state):

    request = Request(
        f"http://localhost:8001/fault/{state}",
        method="POST"
    )

    with urlopen(request, timeout=5) as response:
        response.read()


def evaluate_case(fault, expected, wait_time):

    print(f"\nTesting: {fault}", flush=True)

    set_fault(fault)

    started = datetime.now(timezone.utc)

    time.sleep(wait_time)

    rows = get_application_logs()

    fresh_rows = [
        row for row in rows
        if datetime.fromisoformat(row["time"]) >= started
    ]

    summary = summarize_application_logs(fresh_rows)

    comparison = compare_component_baseline(summary)

    detected = comparison.get(
        "degraded_components", []
    )

    sufficient_data = (
        summary.get("stage_timing_samples", 0) >= 20
        and len(
            comparison.get("component_comparison", {})
        ) == 3
    )

    passed = (
        sufficient_data
        and set(detected) == set(expected)
    )

    print("Expected:", expected)
    print("Detected:", detected)
    print("Valid samples:",
          summary.get("stage_timing_samples", 0))

    print("Result:", "PASS" if passed else "FAIL")

    return passed


def main():

    tests = [
        ("off", [], 30),
        ("application_slow", ["application_processing"], 75),
        ("database_slow", ["database"], 75),
        ("provider_slow", ["external_provider"], 75)
    ]

    results = []

    try:

        for fault, expected, wait_time in tests:

            passed = evaluate_case(
                fault,
                expected,
                wait_time
            )

            results.append(passed)

    finally:

        try:
            set_fault("off")
        except Exception:
            print("WARNING: Manually disable the fault.")

    passed_count = sum(results)

    print("\n=== EVALUATION SUMMARY ===")
    print("Passed:", passed_count)
    print("Total:", len(tests))
    print("Accuracy:",
          round(passed_count / len(tests) * 100, 2),
          "%")


if __name__ == "__main__":
    main()

