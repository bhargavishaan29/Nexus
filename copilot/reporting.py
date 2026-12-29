from .analytics import summarize_evidence


def print_final_report(evidence, decision):

    print("\n=== VERIFIED FINDINGS ===")

    for item in evidence:

        if item.status != "ok":
            continue

        summary = summarize_evidence(item)["summary"]

        if item.tool == "get_application_metrics":

            print("\nApplication performance:")

            if "average_latency_ms" in summary:
                print(
                    "Average latency:",
                    summary["average_latency_ms"],
                    "ms"
                )

                print(
                    "Failure rate:",
                    summary["failure_rate_percent"],
                    "%"
                )

            baseline = summary.get(
                "baseline_comparison", {}
            )

            if "classification" in baseline:

                print(
                    "Latency increase:",
                    baseline["latency_change_percent"],
                    "%"
                )

                print(
                    "Failure rate change:",
                    baseline[
                        "failure_rate_change_percentage_points"
                    ],
                    "percentage points"
                )

                print(
                    "Classification:",
                    baseline["classification"]
                )

        elif item.tool == "get_system_metrics":

            print("\nSystem resources:")

            print(
                "Average CPU:",
                summary["average_cpu_percent"],
                "%"
            )

            print(
                "Average memory:",
                summary["average_memory_percent"],
                "%"
            )

        elif item.tool == "get_application_logs":

            print("\nComponent investigation:")

            comparison = summary.get(
                "component_baseline_comparison", {}
            )

            degraded = comparison.get(
                "degraded_components", []
            )

            if degraded:

                print(
                    "Degraded simulated components:",
                    ", ".join(degraded)
                )

            elif comparison.get("component_comparison"):

                print("No component threshold violation.")

            else:

                print("Component baseline unavailable.")

            for name, data in comparison.get(
                "component_comparison", {}
            ).items():

                print(
                    name,
                    "| baseline:", data["baseline_ms"], "ms",
                    "| current:", data["current_ms"], "ms",
                    "| ratio:", data["ratio"], "x"
                )

    print("\n=== AI INTERPRETATION ===")

    conclusion = decision.get("conclusion")

    if (
        isinstance(conclusion, str)
        and conclusion.strip()
        and not any(c.isdigit() for c in conclusion)
    ):
        print(conclusion)

    else:
        print(
            "Model interpretation did not meet "
            "the qualitative reporting requirements."
        )

    print("\n=== SUGGESTED NEXT STEPS ===")

    steps = decision.get("next_steps", [])

    if isinstance(steps, list):

        for step in steps[:3]:

            if isinstance(step, str):
                print("-", step)

    print("\nEvidence:", decision.get("evidence_ids", []))
