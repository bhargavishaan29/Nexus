from .analytics import summarize_evidence
from dataclasses import asdict

from .model import ChatModel
from .tools import TOOLS
from .prompts import SYSTEM_PROMPT, FINAL_PROMPT
from .schemas import Evidence


def investigate(question):

    model = ChatModel()

    evidence = []
    used_tools = set()

    for step in range(5):

        available_tools = [
            name for name in TOOLS
            if name not in used_tools
        ]

        print(f"\n--- Investigation Step {step + 1} ---")

        try:
            decision = model.complete(
	        system=SYSTEM_PROMPT if available_tools else FINAL_PROMPT,
                payload={
                    "question": question,
                    "evidence": [
                            summarize_evidence(e) for e in evidence
                    ],
                    "available_tools": available_tools
                }
            )
        except Exception as e:
            print("Model response failed.")
            print("Error type:", type(e).__name__)
            print("Error details:", str(e))
            return evidence

        if not isinstance(decision, dict):
            print("Invalid model response.")
            return evidence

        action = decision.get("action")

        if action == "finish":

            ids = decision.get("evidence_ids", [])

            valid_ids = {
                e.id for e in evidence
                if e.status == "ok"
            }

            if (
                not isinstance(ids, list)
                or not ids
                or not all(
                    isinstance(i, str) and i in valid_ids
                    for i in ids
                )
            ):
                print("Insufficient supporting evidence.")
                return evidence

            print("\nFINAL FINDINGS:")
            print(decision.get("conclusion"))
            print("Evidence:", ids)
            print("Next steps:", decision.get("next_steps"))

            return evidence

        if action != "tool":
            print("Invalid action.")
            return evidence

        tool_name = decision.get("next_tool")

        print("Hypothesis:", decision.get("hypothesis"))
        print("Selected tool:", tool_name)

        if (
            not isinstance(tool_name, str)
            or tool_name not in available_tools
        ):
            print("Invalid or repeated tool.")
            return evidence

        used_tools.add(tool_name)

        try:
            result = TOOLS[tool_name]()

            if not isinstance(result, list):
                raise ValueError("Invalid telemetry")

            status = "ok" if result else "empty"

        except Exception:
            result = []
            status = "unavailable"

        item = Evidence(
            id=f"E{len(evidence) + 1}",
            tool=tool_name,
            status=status,
            data=result
        )

        evidence.append(item)

        print("Evidence collected:", item.id)
        print("Status:", status)
        print("Telemetry:", result)
        print("Summary:", summarize_evidence(item))
    print("Investigation limit reached.")
    return evidence
