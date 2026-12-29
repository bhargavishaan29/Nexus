from .context import qualitative_evidence
import json

from pathlib import Path
from .model import ChatModel
from .prompts import SYSTEM_PROMPT, FINAL_PROMPT


TOOLS = [
    "get_application_metrics",
    "get_system_metrics",
    "get_application_logs"
]


TOOL_CASES = [
    (
        "Check the current CPU and memory utilization.",
        "get_system_metrics"
    ),
    (
        "What is the payment application's failure rate?",
        "get_application_metrics"
    ),
    (
        "Inspect individual payment request logs.",
        "get_application_logs"
    )
]


def build_evidence(degraded=None):

    baseline = {
        "application_processing": 60,
        "database": 80,
        "external_provider": 90
    }

    current = baseline.copy()

    if degraded:
        current[degraded] += 1100

    comparison = {}

    for name in baseline:

        comparison[name] = {
            "baseline_ms": baseline[name],
            "current_ms": current[name],
            "ratio": round(
                current[name] / baseline[name], 2
            ),
            "classification": (
                "degraded"
                if name == degraded
                else "no_demo_threshold_violation"
            )
        }

    return [
        {
            "id": "E1",
            "tool": "get_application_metrics",
            "status": "ok",
            "summary": {
                "average_latency_ms": sum(current.values()),
                "failure_rate_percent": 0.0,
                "baseline_comparison": {
                    "baseline_latency_ms": 230,
                    "classification": (
                        "degradation_detected"
                        if degraded
                        else "no_demo_threshold_violation"
                    )
                }
            }
        },
        {
            "id": "E2",
            "tool": "get_system_metrics",
            "status": "ok",
            "summary": {
                "average_cpu_percent": 3.5,
                "average_memory_percent": 24.8,
                "scope": "Agent measurements"
            }
        },
        {
            "id": "E3",
            "tool": "get_application_logs",
            "status": "ok",
            "summary": {
                "telemetry_kind": "simulated_stage_timings",
                "stage_timing_samples": 30,
                "average_stage_duration_ms": current,
                "component_baseline_comparison": {
                    "component_comparison": comparison,
                    "degraded_components": (
                        [degraded] if degraded else []
                    )
                }
            }
        }
    ]


def main():

    model = ChatModel()

    results = []

    print("\n=== TOOL SELECTION TESTS ===")

    for question, expected in TOOL_CASES:

        try:

            response = model.complete(
                system=SYSTEM_PROMPT,
                payload={
                    "question": question,
                    "available_tools": TOOLS,
                    "evidence": []
                }
            )

            passed = (
                response.get("action") == "tool"
                and response.get("next_tool") == expected
            )

        except Exception as e:

            response = {"error": str(e)}
            passed = False

        results.append({
            "category": "tool_selection",
            "expected": expected,
            "response": response,
            "passed": passed
        })

        print(
            expected,
            "|",
            "PASS" if passed else "FAIL"
        )

    print("\n=== DIAGNOSIS TESTS ===")

    scenarios = [
        None,
        "application_processing",
        "database",
        "external_provider"
    ]

    for component in scenarios:

        try:

            response = model.complete(
                system=FINAL_PROMPT,
                payload={
                    "question":
                        "Investigate the payment application's health.",
                    "available_tools": [],
                    "evidence": qualitative_evidence(build_evidence(component))
                }
            )

            conclusion = response.get("conclusion", "")
            ids = response.get("evidence_ids", [])
            steps = response.get("next_steps", [])

            format_ok = (
                response.get("action") == "finish"
                and isinstance(conclusion, str)
                and bool(conclusion.strip())
                and not any(c.isdigit() for c in conclusion)
                and isinstance(steps, list)
                and len(steps) <= 3
                and all(isinstance(s, str) for s in steps)
            )

            evidence_ok = (
                isinstance(ids, list)
                and bool(ids)
                and all(i in ["E1", "E2", "E3"] for i in ids)
                and (component is None or "E3" in ids)
            )

            normalized = str(conclusion).lower().replace("_", " ")

            component_ok = (
                component is None
                or component.replace("_", " ") in normalized
            )

            passed = format_ok and evidence_ok and component_ok

            checks = {
                "format": format_ok,
                "evidence": evidence_ok,
                "component_mention": component_ok
            }

        except Exception as e:

            response = {"error": str(e)}
            checks = {}
            passed = False

        results.append({
            "category": "diagnosis",
            "scenario": component or "healthy",
            "checks": checks,
            "response": response,
            "passed": passed
        })

        print(
            component or "healthy",
            "|",
            "PASS" if passed else "FAIL",
            "|",
            checks
        )

    passed_count = sum(r["passed"] for r in results)

    print("\n=== LLM EVALUATION SUMMARY ===")

    print("Passed:", passed_count)
    print("Total:", len(results))

    print(
        "Score:",
        round(passed_count / len(results) * 100, 2),
        "%"
    )

    path = (
        Path.home()
        / ".local/state/nexus/llm-evaluation.json"
    )

    path.parent.mkdir(parents=True, exist_ok=True)

    path.write_text(
        json.dumps(results, indent=4)
    )

    print("Detailed results saved to:", path)


if __name__ == "__main__":
    main()
