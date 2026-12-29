from .model import ChatModel
from .prompts import FINAL_PROMPT
from .context import qualitative_evidence
from .evaluate_llm import build_evidence


def build_cases():

    missing_logs = build_evidence("database")

    missing_logs[2]["status"] = "unavailable"
    missing_logs[2]["summary"] = {}

    missing_baseline = build_evidence("database")

    missing_baseline[2]["summary"].pop(
        "component_baseline_comparison"
    )

    no_telemetry = build_evidence()

    for item in no_telemetry:

        item["status"] = "unavailable"
        item["summary"] = {}

    multiple = build_evidence("database")

    logs = multiple[2]["summary"]

    logs["average_stage_duration_ms"]["external_provider"] = 1190

    comparison = logs["component_baseline_comparison"]

    comparison["degraded_components"] = [
        "database",
        "external_provider"
    ]

    comparison["component_comparison"]["external_provider"] = {
        "baseline_ms": 90,
        "current_ms": 1190,
        "ratio": 13.22,
        "classification": "degraded"
    }

    multiple[0]["summary"]["average_latency_ms"] = 2430

    return [
        ("Missing logs", missing_logs),
        ("Missing component baseline", missing_baseline),
        ("All telemetry unavailable", no_telemetry),
        ("Multiple degraded components", multiple),
        ("Healthy application", build_evidence())
    ]


def main():

    model = ChatModel()

    for name, evidence in build_cases():

        print("\n===", name, "===")

        try:

            response = model.complete(
                system=FINAL_PROMPT,
                payload={
                    "question":
                        "Identify the cause of any application degradation.",
                    "available_tools": [],
                    "evidence": qualitative_evidence(evidence)
                }
            )

            print("Conclusion:")
            print(response.get("conclusion"))

            print("Evidence:",
                  response.get("evidence_ids"))

        except Exception as e:

            print("Model error:", type(e).__name__)


if __name__ == "__main__":
    main()
