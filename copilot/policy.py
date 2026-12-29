def required_followup(diagnosis, available_tools):

    if (
        diagnosis.get(
            "database_query_cancellations_observed"
        )
        and "get_database_activity" in available_tools
    ):

        return "get_database_activity"

    if (
        diagnosis.get("dependency_status") in (
            "provider_failure_observed",
            "database_failure_observed",
            "multiple_dependency_failures_observed"
        )
        and "get_application_metrics" in available_tools
    ):

        return "get_application_metrics"

    if (
        diagnosis.get("application_status")
        == "degradation_detected"
        and "get_application_logs" in available_tools
    ):

        return "get_application_logs"

    return None
