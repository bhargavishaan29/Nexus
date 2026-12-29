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
        "evidence_ids": [],
        "limitations": []
    }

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
        "immediate_cause"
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
