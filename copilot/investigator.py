from .policy import required_followup
from .recommendations import recommendations_for
from .model import ChatModel
from .tools import TOOLS
from .prompts import SYSTEM_PROMPT, FINAL_PROMPT
from .schemas import Evidence
from .analytics import summarize_evidence
from .context import prepare_evidence
from .diagnosis import derive_diagnosis
from .reporting import print_final_report


def investigate(question, verbose=False, domain=None):

    from .router import select_domain

    selected_domain = select_domain(question, domain)

    print("Investigation domain:", selected_domain)

    if selected_domain == "kubernetes":
        from .kubernetes_investigator import investigate_kubernetes
        return investigate_kubernetes(question)


    model = ChatModel()

    evidence = []
    used_tools = set()

    for step in range(4):

        available_tools = [
            name for name in TOOLS
            if name not in used_tools
        ]

        if not available_tools:
            break

        print(f"\n--- Investigation Step {step + 1} ---")

        verified = derive_diagnosis([
            summarize_evidence(item)
            for item in evidence
        ])

        followup = required_followup(
            verified,
            available_tools
        )

        if followup is not None:

            tool_name = followup

            decision = {
                "action": "tool",
                "hypothesis": "Policy-required evidence collection"
            }

            print("Policy-required follow-up:", tool_name)

        else:

            try:

                decision = model.complete(
                    system=SYSTEM_PROMPT,
                    payload={
                        "question": question,
                        "available_tools": available_tools,
                        "evidence": prepare_evidence(
                            evidence, available_tools
                        )
                    }
                )

            except Exception as e:

                print("Model error:", type(e).__name__)
                break

            if not isinstance(decision, dict):
                break

            if decision.get("action") == "finish":
                break

            if decision.get("action") != "tool":
                print("Invalid action.")
                break

            tool_name = decision.get("next_tool")

        if (
            not isinstance(tool_name, str)
            or tool_name not in available_tools
        ):
            print("Invalid tool selection. Applying safe fallback.")

            if not available_tools:
                break

            priority = [
                "get_application_metrics",
                "get_application_logs",
                "get_system_metrics",
                "get_database_activity",
            ]

            tool_name = next(
                (t for t in priority if t in available_tools),
                None,
            )

            if tool_name is None:
                break

            decision = {
                "action": "tool",
                "next_tool": tool_name,
                "hypothesis": "Collect remaining diagnostic evidence.",
            }

            print("Fallback tool:", tool_name)

        used_tools.add(tool_name)

        if verbose:
            print("Hypothesis:", decision.get("hypothesis"))

        print("Selected tool:", tool_name)

        try:

            rows = TOOLS[tool_name]()

            if not isinstance(rows, list):
                raise ValueError("Invalid telemetry")

            status = "ok" if rows else "empty"

        except Exception:

            rows = []
            status = "unavailable"

        item = Evidence(
            id=f"E{len(evidence) + 1}",
            tool=tool_name,
            status=status,
            data=rows
        )

        evidence.append(item)

        print("Evidence collected:", item.id)
        print("Status:", status)

        if verbose:
            print("Summary:", summarize_evidence(item))

    summaries = [
        summarize_evidence(item)
        for item in evidence
    ]

    verified = derive_diagnosis(summaries)

    print("\n--- Final Diagnosis ---")

    try:

        decision = model.complete(
            system=FINAL_PROMPT,
            payload={
                "question": question,
                "available_tools": [],
                "evidence": prepare_evidence(evidence, []),
                "verified_diagnosis": {
                    k: v for k, v in verified.items()
                    if k != "lock_correlation"
                },
                "allowed_next_steps": recommendations_for(verified, summaries)
            }
        )

    except Exception as e:

        print("Final model response failed:", type(e).__name__)

        decision = {}

    print_final_report(evidence, decision)

    return evidence
