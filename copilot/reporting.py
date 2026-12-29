from .recommendations import recommendations_for, select_recommendations
from .diagnosis import derive_diagnosis, validate_model_diagnosis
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

            database = summary.get("database_analytics", {})

            if database:

                print("\nPostgreSQL database:")

                print("Average connection:",
                      database["average_connection_ms"], "ms")

                print("Average query:",
                      database["average_query_ms"], "ms")

                print("Query cancellations:",
                      database["query_cancellations"])

                print("Connection errors:",
                      database["connection_errors"])

                print("Linked payment failures:",
                      database["linked_payment_failures"])

            provider = summary.get("provider_analytics", {})

            if provider:

                print("\nHTTP provider:")

                print("Observed requests:",
                      provider["observed_requests"])

                print("HTTP errors:",
                      provider["http_errors"])

                print("Timeouts:",
                      provider["timeouts"])

                print("Connection errors:",
                      provider["connection_errors"])

                print("Linked payment failures:",
                      provider.get("linked_payment_failures", 0))

                print("Average HTTP duration:",
                      provider["average_http_duration_ms"], "ms")


            comparison = summary.get(
                "component_baseline_comparison", {}
            )

            degraded = comparison.get(
                "degraded_components", []
            )

            if degraded:

                print(
                    "Degraded components:",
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

        elif item.tool == "get_database_activity":

            print("\nDatabase blocking activity:")

            print("Blocked sessions:",
                  summary.get("blocked_sessions_observed"))

            print("Relation lock observed:",
                  summary.get("relation_lock_wait_observed"))

            print("Blocking processes:",
                  summary.get("blocking_pids"))

    verified = derive_diagnosis([
        summarize_evidence(item)
        for item in evidence
    ])

    print("\n=== VERIFIED DIAGNOSIS ===")

    print("Application:", verified["application_status"])
    print("Components:", verified["component_status"])
    print("Suspected components:", verified["suspected_components"])
    print("Root cause:", verified["root_cause_status"])

    print("Dependency:", verified["dependency_status"])
    print("Immediate cause:", verified["immediate_cause"])

    print("Database:", verified["database_status"])
    print("Database activity:", verified["database_activity_status"])

    print("Database history:",
          verified["database_history_status"])

    print("Database failure mechanism:",
          verified["database_failure_mechanism"])

    correlation = verified["lock_correlation"]

    print("Canceled queries examined:",
          correlation["canceled_queries_examined"])

    print("Lock-correlated failures:",
          correlation["lock_correlated_failures"])

    if correlation["matches"]:

        blockers = sorted({
            pid
            for match in correlation["matches"]
            for pid in match["blocking_pids"]
        })

        print("Correlated blocking processes:", blockers)




    if verified["limitations"]:

        print("Limitations:", verified["limitations"])

    allowed = recommendations_for(
        verified,
        [summarize_evidence(item) for item in evidence]
    )

    print("\n=== AI RECOMMENDATIONS ===")

    valid = validate_model_diagnosis(decision, verified)

    print(
        "Structured AI diagnosis:",
        "VALIDATED" if valid else "REJECTED"
    )

    steps = select_recommendations(
        decision if valid else {},
        allowed
    )

    for step in steps:
        print("-", step)

    print("Evidence:", verified["evidence_ids"])
