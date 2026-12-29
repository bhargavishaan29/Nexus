from .correlation import correlate_database_locks
STAGES = {
    "application_processing",
    "database",
    "external_provider"
}


def derive_diagnosis(evidence):

    diagnosis = {
        "application_status": "insufficient_data",
        "component_status": "insufficient_data",
        "suspected_components": [],
        "root_cause_status": "unknown",
        "dependency_status": "insufficient_data",
        "immediate_cause": "unknown",
        "database_status": "insufficient_data",
        "database_activity_status": "insufficient_data",
        "database_failure_mechanism": "unknown",
        "database_history_status": "insufficient_data",
        "database_query_cancellations_observed": False,
        "evidence_ids": [],
        "limitations": []
    }

    log_summary = {}
    activity_summary = {}

    for item in evidence:

        if item["status"] != "ok":

            diagnosis["limitations"].append(
                item["tool"] + " unavailable"
            )

            continue

        diagnosis["evidence_ids"].append(item["id"])

        summary = item.get("summary", {})

        if item["tool"] == "get_application_metrics":

            comparison = summary.get(
                "baseline_comparison", {}
            )

            classification = comparison.get(
                "classification"
            )

            if classification in (
                "degradation_detected",
                "no_demo_threshold_violation"
            ):

                diagnosis["application_status"] = classification

        elif item["tool"] == "get_application_logs":

            log_summary = summary


            provider = summary.get("provider_analytics", {})

            if provider.get("linked_payment_failures", 0) > 0:

                diagnosis["dependency_status"] = (
                    "provider_failure_observed"
                )

                diagnosis["immediate_cause"] = (
                    "provider_request_failed"
                )

            elif provider.get("observed_requests", 0) > 0:

                diagnosis["dependency_status"] = (
                    "no_linked_provider_failure_observed"
                )


            database = summary.get("database_analytics", {})

            diagnosis["database_query_cancellations_observed"] = (
                database.get("query_cancellations", 0) > 0
            )

            if database.get("linked_payment_failures", 0) > 0:

                diagnosis["database_status"] = (
                    "database_failure_observed"
                )

                if diagnosis["dependency_status"] == "provider_failure_observed":

                    diagnosis["dependency_status"] = (
                        "multiple_dependency_failures_observed"
                    )

                    diagnosis["immediate_cause"] = (
                        "multiple_dependency_failures"
                    )

                else:

                    diagnosis["dependency_status"] = (
                        "database_failure_observed"
                    )

                    diagnosis["immediate_cause"] = (
                        "database_operation_failed"
                    )

            elif database.get("observed_requests", 0) > 0:

                diagnosis["database_status"] = (
                    "no_linked_database_failure_observed"
                )

            comparison = summary.get(
                "component_baseline_comparison", {}
            )

            components = comparison.get(
                "component_comparison", {}
            )

            if set(components) != STAGES:

                diagnosis["limitations"].append(
                    "Complete component baseline comparison unavailable"
                )

                continue

            degraded = [
                name
                for name, data in components.items()
                if data.get("classification") == "degraded"
            ]

            valid = all(
                data.get("classification") in (
                    "degraded",
                    "no_demo_threshold_violation"
                )
                for data in components.values()
            )

            if not valid:
                continue

            diagnosis["suspected_components"] = sorted(degraded)

            diagnosis["component_status"] = (
                "degradation_detected"
                if degraded
                else "no_demo_threshold_violation"
            )

        elif item["tool"] == "get_database_activity":

            activity_summary = summary

            if summary.get("latest_snapshot_status") == "ok":

                diagnosis["database_activity_status"] = (
                    "relation_lock_wait_observed"
                    if summary.get("relation_lock_wait_observed")
                    else "no_relation_lock_wait_observed"
                )

            if summary.get("valid_snapshots", 0) > 0:

                diagnosis["database_history_status"] = (
                    "historical_relation_lock_wait_observed"
                    if summary.get("historical_relation_lock_wait_observed")
                    else "no_historical_relation_lock_wait_observed"
                )

    correlation = correlate_database_locks(
        log_summary,
        activity_summary
    )

    diagnosis["lock_correlation"] = correlation

    if correlation["lock_contention_linked"]:

        diagnosis["database_failure_mechanism"] = (
            "relation_lock_wait_correlated"
        )

    return diagnosis
def validate_model_diagnosis(decision, verified):

    if not isinstance(decision, dict):
        return False

    if decision.get("action") != "finish":
        return False

    fields = [
        "application_status",
        "component_status",
        "root_cause_status",
        "dependency_status",
        "immediate_cause",
        "database_status",
        "database_activity_status",
        "database_failure_mechanism",
        "database_history_status"
    ]

    for field in fields:

        if decision.get(field) != verified[field]:
            return False

    suspects = decision.get("suspected_components")

    if not isinstance(suspects, list):
        return False

    if not all(isinstance(s, str) for s in suspects):
        return False

    if set(suspects) != set(verified["suspected_components"]):
        return False

    ids = decision.get("evidence_ids")

    if not isinstance(ids, list):
        return False

    if not all(
        isinstance(i, str) and i in verified["evidence_ids"]
        for i in ids
    ):
        return False

    if verified["evidence_ids"] and not ids:
        return False

    return True
