def required_followup(diagnosis, available_tools):

    if (
        diagnosis.get("dependency_status")
        == "provider_failure_observed"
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
