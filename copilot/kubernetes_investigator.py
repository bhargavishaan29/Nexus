from .model import ChatModel
from . import kubernetes_tools as tools
from .kubernetes_analytics import summarize_kubernetes
from .kubernetes_diagnosis import derive_kubernetes_diagnosis


NAMES = [
    "get_kubernetes_pods",
    "get_kubernetes_deployments",
    "get_kubernetes_events",
    "get_kubernetes_logs",
    "get_kubernetes_resource_metrics",
]

TOOLS = {name: getattr(tools, name) for name in NAMES}


SYSTEM_PROMPT = """
You are a read-only Kubernetes SRE investigator.

Select relevant tools from available_tools.
Use existing evidence to decide what to investigate next.
Never request tools that are unavailable.
Never treat historical events as confirmed current failures.

Return only JSON:

{"action":"tool","next_tool":"tool_name"}

Or, when sufficient evidence exists:

{"action":"finish"}
"""


FINAL_PROMPT = """
Select appropriate recommendations from allowed_recommendations.
The verified diagnosis is authoritative.
Do not invent findings, actions or evidence.

Return only JSON:
{
  "recommendation_ids": ["R1"],
  "evidence_ids": ["E1"]
}

Include the verified evidence IDs.
Select at least one allowed recommendation.
"""


def required_tool(question, evidence, available):
    if not evidence:
        if (
            any(x in question.lower() for x in ["crash", "restart"])
            and "get_kubernetes_pods" in available
        ):
            return "get_kubernetes_pods"

        return None

    required = [
        "get_kubernetes_pods",
        "get_kubernetes_deployments",
    ]

    diagnosis = derive_kubernetes_diagnosis(evidence)
    q = question.lower()

    if (
        diagnosis["unready_pods"]
        or diagnosis["deployment_shortfalls"]
        or "event" in q
    ):
        required.append("get_kubernetes_events")

    if (
        any(x in q for x in [
            "log", "crash", "restart", "error"
        ])
        or any(
            m["mechanism"] == "restart_backoff_observed"
            for m in diagnosis["failure_mechanisms"]
        )
    ):
        required.append("get_kubernetes_logs")

    if any(x in q for x in [
        "cpu", "memory", "resource", "utilization"
    ]):
        required.append("get_kubernetes_resource_metrics")

    return next(
        (name for name in required if name in available),
        None,
    )


def investigate_kubernetes(question):

    model = ChatModel()
    evidence = []
    used = set()

    print("=== KUBERNETES INVESTIGATION ===")

    for step in range(len(TOOLS)):
        available = [n for n in NAMES if n not in used]

        if not available:
            break

        print(f"\n--- Investigation Step {step + 1} ---")

        selected = required_tool(
            question, evidence, available
        )

        if selected:
            print("Policy-required follow-up:", selected)

        else:
            try:
                decision = model.complete(
                    system=SYSTEM_PROMPT,
                    payload={
                        "question": question,
                        "available_tools": available,
                        "evidence": evidence,
                    },
                )
            except Exception:
                decision = {}

            if not isinstance(decision, dict):
                decision = {}

            if decision.get("action") == "finish" and evidence:
                break

            selected = decision.get("next_tool")

            if (
                decision.get("action") != "tool"
                or selected not in available
            ):
                selected = available[0]
                print("Safe fallback:", selected)

        used.add(selected)

        print("Selected tool:", selected)

        item = {
            "id": f"E{len(evidence) + 1}",
            "tool": selected,
            "status": "ok",
        }

        try:
            item["summary"] = summarize_kubernetes(
                selected, TOOLS[selected]()
            )
        except Exception:
            item["status"] = "unavailable"
            item["summary"] = {}

        evidence.append(item)

        print("Evidence collected:", item["id"])
        print("Status:", item["status"])

    diagnosis = derive_kubernetes_diagnosis(evidence)

    recommendations = {
        f"R{i}": action
        for i, action in enumerate(
            diagnosis["recommendations"], 1
        )
    }

    ai_status = "REJECTED"
    selected_actions = list(recommendations.values())

    try:
        response = model.complete(
            system=FINAL_PROMPT,
            payload={
                "question": question,
                "verified_diagnosis": diagnosis,
                "allowed_recommendations": recommendations,
            },
        )

        ids = response.get("recommendation_ids")
        cited = response.get("evidence_ids")

        if (
            isinstance(ids, list)
            and ids
            and all(
                isinstance(x, str) and x in recommendations
                for x in ids
            )
            and isinstance(cited, list)
            and all(isinstance(x, str) for x in cited)
            and set(cited) == set(diagnosis["evidence_ids"])
        ):
            selected_actions = [
                recommendations[x] for x in dict.fromkeys(ids)
            ]
            ai_status = "VALIDATED"

    except Exception:
        pass

    print("\n=== VERIFIED KUBERNETES DIAGNOSIS ===")
    print("Workloads:", diagnosis["workload_status"])
    print("Unready pods:", diagnosis["unready_pods"])
    print("Deployment shortfalls:", diagnosis["deployment_shortfalls"])
    print("Failure mechanisms:", diagnosis["failure_mechanisms"])
    print("Historical restarts:", diagnosis["historical_restarts"])
    print("Resource metrics:", diagnosis["resource_status"])
    print("Logs:", diagnosis["log_status"])
    print("Root cause:", diagnosis["root_cause_status"])

    for item in evidence:
        if item["tool"] == "get_kubernetes_resource_metrics":
            for c in item["summary"].get("containers", [])[:10]:
                print(
                    c["pod"], "|", c["container"],
                    "| CPU:", c["cpu_millicores"], "m",
                    "| Memory:", c["memory_mib"], "MiB",
                )

    print("\n=== AI RECOMMENDATIONS ===")
    print("Recommendation selection:", ai_status)

    for action in selected_actions:
        print("-", action)

    print("\nEvidence:", diagnosis["evidence_ids"])

    return {
        "diagnosis": diagnosis,
        "evidence": evidence,
        "recommendations": selected_actions,
        "ai_validation": ai_status,
    }
