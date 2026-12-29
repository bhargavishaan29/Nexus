def recommendations_for(diagnosis, evidence):

    actions = {}

    available = {
        item["tool"]
        for item in evidence
        if item["status"] == "ok"
    }

    application = diagnosis["application_status"]
    components = diagnosis["component_status"]
    suspects = diagnosis["suspected_components"]

    if diagnosis.get("dependency_status") == "provider_failure_observed":

        actions["inspect_provider_errors"] = (
            "Investigate the observed provider HTTP, timeout "
            "or connection errors using provider-side telemetry."
        )

    if diagnosis.get("database_failure_mechanism") == "relation_lock_wait_correlated":

        actions["inspect_correlated_blocker"] = (
            "Inspect the identified blocking transaction, "
            "its duration and lock ownership using read-only "
            "database diagnostics."
        )

    elif diagnosis.get("database_activity_status") == "relation_lock_wait_observed":

        actions["inspect_database_blocker"] = (
            "Investigate the observed blocking transaction "
            "and its lock duration using read-only diagnostics."
        )

    elif diagnosis.get("database_status") == "database_failure_observed":

        actions["inspect_database_errors"] = (
            "Investigate database connection errors, query "
            "cancellations and statement execution."
        )

    if application == "insufficient_data":

        if "get_application_metrics" not in available:

            actions["collect_app_metrics"] = (
                "Obtain recent application metrics."
            )

        else:

            actions["verify_app_baseline"] = (
                "Verify that a valid healthy application baseline exists."
            )

    if components == "insufficient_data":

        if "get_application_logs" not in available:

            actions["collect_logs"] = (
                "Obtain recent component timing logs."
            )

        else:

            actions["verify_component_baseline"] = (
                "Verify the component baseline and its validity."
            )

    if "application_processing" in suspects:

        actions["inspect_application"] = (
            "Investigate processing-stage delays "
            "using more detailed application instrumentation."
        )

    if "database" in suspects:

        actions["inspect_database"] = (
            "Review database query duration, connection latency, "
            "query cancellations and errors. Investigate "
            "possible database-side bottlenecks."
        )

    if "external_provider" in suspects:

        actions["inspect_provider"] = (
            "Investigate the simulated provider stage. "
            "Collect actual dependency response-time "
            "telemetry when available."
        )

    if (
        application == "degradation_detected"
        and components == "no_demo_threshold_violation"
    ):

        actions["investigate_other_delays"] = (
            "Compare measurement windows and investigate "
            "delays outside the instrumented stages."
        )

    if not actions:

        actions["monitor"] = (
            "Continue monitoring. No corrective action is "
            "indicated by the available measurements."
        )

    return actions


def select_recommendations(decision, allowed):

    selected = decision.get("next_step_ids", [])

    valid = (
        isinstance(selected, list)
        and 1 <= len(selected) <= 3
        and all(
            isinstance(i, str) and i in allowed
            for i in selected
        )
        and len(set(selected)) == len(selected)
    )

    if valid:
        return [allowed[i] for i in selected]

    return list(allowed.values())[:3]
