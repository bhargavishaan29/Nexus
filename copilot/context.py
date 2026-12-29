from .analytics import summarize_evidence


def qualitative_evidence(summaries):

    result = []

    for item in summaries:

        entry = {
            "id": item["id"],
            "tool": item["tool"],
            "status": item["status"]
        }

        summary = item.get("summary", {})

        if item["status"] != "ok":

            entry["finding"] = "Telemetry unavailable"

        elif item["tool"] == "get_application_metrics":

            comparison = summary.get(
                "baseline_comparison", {}
            )

            entry["classification"] = comparison.get(
                "classification", "unknown"
            )

            entry["indicators"] = comparison.get(
                "indicators", []
            )

            rate = summary.get("failure_rate_percent")

            entry["failed_requests_observed"] = (
                rate > 0 if rate is not None else None
            )

        elif item["tool"] == "get_system_metrics":

            entry["scope"] = (
                "System agent measurements; "
                "service attribution unknown."
            )

            entry["limitation"] = (
                "No configured system resource thresholds. "
                "Do not infer resource saturation."
            )

        elif item["tool"] == "get_application_logs":

            comparison = summary.get(
                "component_baseline_comparison", {}
            )

            entry["component_baseline_available"] = bool(
                comparison.get("component_comparison")
            )

            entry["degraded_components"] = comparison.get(
                "degraded_components", []
            )

            entry["telemetry_kind"] = summary.get(
                "telemetry_kind",
                "unknown"
            )

            provider = summary.get("provider_analytics", {})

            entry["provider_failure_observed"] = (
                provider.get("linked_payment_failures", 0) > 0
            )

            entry["provider_error_types"] = [
                name for name in (
                    "http_errors",
                    "timeouts",
                    "connection_errors"
                )
                if provider.get(name, 0) > 0
            ]

            database = summary.get("database_analytics", {})

            entry["database_failure_observed"] = (
                database.get("linked_payment_failures", 0) > 0
            )

            entry["query_cancellations_observed"] = (
                database.get("query_cancellations", 0) > 0
            )

            entry["root_cause_status"] = "unknown"

        elif item["tool"] == "get_database_activity":

            entry["relation_lock_wait_observed"] = (
                summary.get("relation_lock_wait_observed", False)
            )

            entry["scope"] = "Live database activity snapshot"


        result.append(entry)

    return result


def prepare_evidence(evidence, available_tools):

    summaries = [
        summarize_evidence(item)
        for item in evidence
    ]

    if available_tools:
        return summaries

    return qualitative_evidence(summaries)
