FAILURE_MECHANISMS = {
    "CrashLoopBackOff": "restart_backoff_observed",
    "ImagePullBackOff": "image_pull_failure_observed",
    "ErrImagePull": "image_pull_failure_observed",
    "ErrImageNeverPull": "local_image_unavailable",
    "CreateContainerConfigError": "configuration_failure_observed",
    "CreateContainerError": "container_creation_failure_observed",
}


def derive_kubernetes_diagnosis(evidence):

    summaries = {
        item["tool"]: item["summary"]
        for item in evidence
        if item.get("status") == "ok"
    }

    pods = summaries.get("get_kubernetes_pods", {})
    deployments = summaries.get(
        "get_kubernetes_deployments", {}
    )
    events = summaries.get("get_kubernetes_events", {})
    metrics = summaries.get(
        "get_kubernetes_resource_metrics", {}
    )
    logs = summaries.get("get_kubernetes_logs", {})

    unready = pods.get("unready_pods", [])
    shortfalls = deployments.get(
        "availability_shortfalls", []
    )
    waiting = pods.get("waiting_containers", [])

    mechanisms = []

    for container in waiting:
        mechanism = FAILURE_MECHANISMS.get(
            container.get("reason")
        )

        if mechanism:
            mechanisms.append({
                **container,
                "mechanism": mechanism,
            })

    for item in pods.get("termination_evidence", []):
        if item["pod"] not in unready:
            continue

        reason = (
            item.get("terminated_reason")
            or item.get("last_termination_reason")
        )

        exit_code = item.get("exit_code")

        if exit_code is None:
            exit_code = item.get("last_exit_code")

        already_identified = any(
            m["pod"] == item["pod"]
            and m["container"] == item["container"]
            for m in mechanisms
        )

        if already_identified:
            continue

        if reason == "OOMKilled":
            mechanism = "container_oom_termination_observed"

        elif item.get("restart_count", 0) > 0 and (
            reason == "Error"
            or isinstance(exit_code, int) and exit_code != 0
        ):
            mechanism = "repeated_container_failure_observed"

        else:
            continue

        mechanisms.append({
            "pod": item["pod"],
            "container": item["container"],
            "reason": reason or "NonZeroExitCode",
            "exit_code": exit_code,
            "mechanism": mechanism,
        })

    if shortfalls:
        workload_status = "availability_shortfall_observed"

    elif unready:
        workload_status = "unready_workloads_observed"

    elif (
        pods.get("pods_sampled", 0) > 0
        and deployments.get("deployments_sampled", 0) > 0
    ):
        workload_status = "no_availability_issue_observed"

    else:
        workload_status = "insufficient_data"

    if logs.get("available_log_streams", 0) == 0:
        log_status = "insufficient_data"

    elif (
        logs.get("error_lines", 0) > 0
        or logs.get("http_5xx_responses", 0) > 0
    ):
        log_status = "error_indicators_observed"

    elif logs.get("unavailable_log_streams", 0) > 0:
        log_status = "partial_data"

    else:
        log_status = "no_error_indicators_observed"

    recommendations = []

    if mechanisms:
        for item in mechanisms:
            recommendations.append(
                f"Inspect {item['pod']} container "
                f"{item['container']} for "
                f"{item['reason']} using read-only diagnostics."
            )

    if shortfalls:
        recommendations.append(
            "Review deployment availability, rollout "
            "conditions and affected pod status."
        )

    if log_status == "error_indicators_observed":
        recommendations.append(
            "Review application errors and affected requests."
        )

    if workload_status == "insufficient_data":
        recommendations.append(
            "Collect additional pod and deployment telemetry."
        )

    if not recommendations:
        recommendations.append(
            "Continue monitoring readiness, availability "
            "and application behaviour."
        )

    return {
        "workload_status": workload_status,
        "unready_pods": unready,
        "deployment_shortfalls": shortfalls,
        "failure_mechanisms": mechanisms,
        "historical_restarts": pods.get("total_restarts"),
        "warning_events": events.get("warning_events", []),
        "resource_status": (
            "measurements_observed"
            if metrics.get("containers_sampled", 0) > 0
            else "insufficient_data"
        ),
        "log_status": log_status,
        "root_cause_status": "unknown",
        "evidence_ids": [
            item["id"] for item in evidence
            if item.get("status") == "ok"
        ],
        "recommendations": recommendations,
        "limitations": [
            "Pod and deployment observations are snapshots.",
            "Historical warnings and restarts do not prove current causation.",
            "Resource usage alone does not establish saturation.",
        ],
    }
