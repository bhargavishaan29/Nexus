import unittest

from .diagnosis import derive_diagnosis
from .evaluate_robustness import build_cases
from .correlation import correlate_database_locks


class ApplicationTests(unittest.TestCase):

    def setUp(self):
        self.cases = dict(build_cases())

    def test_healthy_application(self):
        result = derive_diagnosis(
            self.cases["Healthy application"]
        )
        self.assertEqual(
            result["application_status"],
            "no_demo_threshold_violation"
        )

    def test_missing_logs(self):
        result = derive_diagnosis(
            self.cases["Missing logs"]
        )
        self.assertEqual(
            result["component_status"],
            "insufficient_data"
        )
        self.assertEqual(
            result["suspected_components"], []
        )

    def test_missing_component_baseline(self):
        result = derive_diagnosis(
            self.cases["Missing component baseline"]
        )
        self.assertEqual(
            result["component_status"],
            "insufficient_data"
        )

    def test_all_telemetry_unavailable(self):
        result = derive_diagnosis(
            self.cases["All telemetry unavailable"]
        )
        self.assertEqual(
            result["application_status"],
            "insufficient_data"
        )
        self.assertEqual(
            result["root_cause_status"], "unknown"
        )

    def test_multiple_degraded_components(self):
        result = derive_diagnosis(
            self.cases["Multiple degraded components"]
        )
        self.assertEqual(
            set(result["suspected_components"]),
            {"database", "external_provider"}
        )


class DatabaseCorrelationTests(unittest.TestCase):

    def setUp(self):
        self.logs = {
            "database_analytics": {
                "canceled_queries": [{
                    "backend_pid": 101,
                    "started_at": "2026-12-29T12:00:00+00:00",
                    "finished_at": "2026-12-29T12:00:02+00:00",
                }]
            }
        }
        self.activity = {
            "lock_observations": [{
                "blocked_pid": 101,
                "blocking_pids": [200],
                "observed_at": "2026-12-29T12:00:01+00:00",
            }]
        }

    def test_correct_pid_and_timestamp(self):
        result = correlate_database_locks(
            self.logs, self.activity
        )
        self.assertTrue(result["lock_contention_linked"])
        self.assertEqual(result["lock_correlated_failures"], 1)

    def test_wrong_backend_pid(self):
        self.activity["lock_observations"][0]["blocked_pid"] = 999

        result = correlate_database_locks(
            self.logs, self.activity
        )
        self.assertFalse(result["lock_contention_linked"])

    def test_observation_outside_query_window(self):
        self.activity["lock_observations"][0]["observed_at"] = (
            "2026-12-29T12:10:00+00:00"
        )

        result = correlate_database_locks(
            self.logs, self.activity
        )
        self.assertFalse(result["lock_contention_linked"])

    def test_missing_lock_observations(self):
        result = correlate_database_locks(self.logs, {})
        self.assertFalse(result["lock_contention_linked"])



from .kubernetes_analytics import summarize_kubernetes
from .kubernetes_diagnosis import derive_kubernetes_diagnosis


class KubernetesTests(unittest.TestCase):

    def diagnose(self, ready=True, waiting=None,
                 termination=None, exit_code=None, restarts=0):

        pods = [{
            "pod": "test-pod",
            "phase": "Running",
            "restart_count": restarts,
            "containers": [{
                "name": "test-container",
                "ready": ready,
                "restart_count": restarts,
                "waiting_reason": waiting,
                "last_termination_reason": termination,
                "last_exit_code": exit_code,
            }]
        }]

        deployments = [{
            "deployment": "test-deployment",
            "desired_replicas": 1,
            "available_replicas": int(ready),
        }]

        evidence = [
            {
                "id": "E1",
                "tool": "get_kubernetes_pods",
                "status": "ok",
                "summary": summarize_kubernetes(
                    "get_kubernetes_pods", pods
                ),
            },
            {
                "id": "E2",
                "tool": "get_kubernetes_deployments",
                "status": "ok",
                "summary": summarize_kubernetes(
                    "get_kubernetes_deployments", deployments
                ),
            },
        ]

        return derive_kubernetes_diagnosis(evidence)

    def mechanisms(self, result):
        return [
            item["mechanism"]
            for item in result["failure_mechanisms"]
        ]

    def test_healthy_workload(self):
        result = self.diagnose()

        self.assertEqual(
            result["workload_status"],
            "no_availability_issue_observed"
        )

    def test_explicit_crashloop(self):
        result = self.diagnose(
            ready=False, waiting="CrashLoopBackOff",
            termination="Error", exit_code=1, restarts=3
        )

        self.assertEqual(
            self.mechanisms(result),
            ["restart_backoff_observed"]
        )

    def test_crash_between_snapshots(self):
        result = self.diagnose(
            ready=False, termination="Error",
            exit_code=1, restarts=3
        )

        self.assertEqual(
            self.mechanisms(result),
            ["repeated_container_failure_observed"]
        )

    def test_missing_local_image(self):
        result = self.diagnose(
            ready=False, waiting="ErrImageNeverPull"
        )

        self.assertEqual(
            self.mechanisms(result),
            ["local_image_unavailable"]
        )

    def test_image_pull_failure(self):
        result = self.diagnose(
            ready=False, waiting="ImagePullBackOff"
        )

        self.assertEqual(
            self.mechanisms(result),
            ["image_pull_failure_observed"]
        )

    def test_oom_termination(self):
        result = self.diagnose(
            ready=False, termination="OOMKilled",
            exit_code=137, restarts=2
        )

        self.assertEqual(
            self.mechanisms(result),
            ["container_oom_termination_observed"]
        )

    def test_recovered_container(self):
        result = self.diagnose(
            ready=True, termination="Error",
            exit_code=1, restarts=3
        )

        self.assertEqual(self.mechanisms(result), [])

    def test_missing_telemetry(self):
        result = derive_kubernetes_diagnosis([])

        self.assertEqual(
            result["workload_status"],
            "insufficient_data"
        )

        self.assertEqual(
            result["root_cause_status"], "unknown"
        )

    def test_unknown_failure_mechanism(self):
        result = self.diagnose(ready=False)

        self.assertEqual(self.mechanisms(result), [])

        self.assertEqual(
            result["root_cause_status"], "unknown"
        )



import io
from contextlib import redirect_stdout
from unittest.mock import Mock, patch

from .router import select_domain
from . import investigator as application
from . import kubernetes_investigator as kubernetes


class RoutingTests(unittest.TestCase):

    def test_payment_routing(self):
        self.assertEqual(
            select_domain("Why are payments failing?"),
            "payment"
        )

    def test_kubernetes_routing(self):
        self.assertEqual(
            select_domain("Why is my pod crashing?"),
            "kubernetes"
        )

    def test_docker_routing(self):
        self.assertEqual(
            select_domain("Inspect Docker containers"),
            "payment"
        )

    def test_explicit_domain_override(self):
        self.assertEqual(
            select_domain("Check health", "kubernetes"),
            "kubernetes"
        )

    def test_invalid_domain_rejected(self):
        with self.assertRaises(ValueError):
            select_domain("Check health", "invalid")


class ToolSafetyTests(unittest.TestCase):

    def test_application_tool_fallback(self):

        fake_tools = {
            name: Mock(return_value=[])
            for name in application.TOOLS
        }

        model = Mock()
        attempts = []

        def response(system, payload):
            if system == application.SYSTEM_PROMPT:
                attempts.append(1)

                return {
                    "action": "tool",
                    "next_tool": (
                        "unauthorized_tool"
                        if len(attempts) == 1
                        else "get_application_metrics"
                    ),
                }

            return {}

        model.complete.side_effect = response

        with patch.object(
            application, "ChatModel", return_value=model
        ), patch.object(
            application, "TOOLS", fake_tools
        ), patch.object(
            application, "required_followup", return_value=None
        ), patch.object(
            application, "print_final_report"
        ), redirect_stdout(io.StringIO()):

            result = application.investigate("Check health")

        self.assertEqual(len(result), 4)

        for tool in fake_tools.values():
            self.assertEqual(tool.call_count, 1)

    def test_kubernetes_tool_fallback(self):

        fake_tools = {
            name: Mock(return_value=[])
            for name in kubernetes.TOOLS
        }

        model = Mock()

        model.complete.return_value = {
            "action": "tool",
            "next_tool": "unauthorized_tool",
        }

        with patch.object(
            kubernetes, "ChatModel", return_value=model
        ), patch.object(
            kubernetes, "TOOLS", fake_tools
        ), redirect_stdout(io.StringIO()):

            result = kubernetes.investigate_kubernetes(
                "Check Kubernetes workload health"
            )

        self.assertEqual(len(result["evidence"]), 5)

        self.assertEqual(
            result["diagnosis"]["workload_status"],
            "insufficient_data"
        )

        self.assertEqual(result["ai_validation"], "REJECTED")

        for tool in fake_tools.values():
            self.assertEqual(tool.call_count, 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
