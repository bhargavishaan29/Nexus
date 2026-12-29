import json
import subprocess
import sys
import threading
from pathlib import Path

import pandas as pd
import streamlit as st

from copilot.tools import (
    get_application_metrics,
    get_system_metrics,
)

from copilot.kubernetes_tools import (
    get_kubernetes_pods,
    get_kubernetes_deployments,
    get_kubernetes_resource_metrics,
    get_kubernetes_events,
)

from copilot.kubernetes_analytics import summarize_kubernetes


st.set_page_config(
    page_title="NEXUS | SRE Copilot",
    page_icon="📡",
    layout="wide",
)

ROOT = Path(__file__).resolve().parent


@st.cache_resource
def investigation_lock():
    return threading.Lock()


def collect(tool):
    try:
        return tool()
    except Exception:
        return None


def run_investigation(question, domain):

    result = subprocess.run(
        [sys.executable, "-m", "copilot.ui_bridge"],
        input=json.dumps({
            "question": question,
            "domain": domain,
        }),
        capture_output=True,
        text=True,
        cwd=ROOT,
        timeout=650,
        shell=False,
    )

    if result.returncode != 0:
        raise RuntimeError("Investigation execution failed")

    return json.loads(result.stdout)


st.sidebar.title("NEXUS")
st.sidebar.caption("Site Reliability Engineering Copilot")

page = st.sidebar.radio(
    "Navigation",
    ["Overview", "AI Investigator", "Kubernetes"]
)

st.sidebar.divider()
st.sidebar.caption("Read-only diagnostic operations")


if page == "Overview":

    st.title("Infrastructure overview")

    st.button("Refresh metrics")

    app = collect(get_application_metrics)
    system = collect(get_system_metrics)

    requests = sum(r["requests"] for r in app or [])
    failures = sum(r["failures"] for r in app or [])

    latency = (
        sum(
            r["avg_seconds"] * r["requests"]
            for r in app
        ) / requests * 1000
        if requests else None
    )

    failure_rate = (
        failures / requests * 100
        if requests else None
    )

    a, b, c, d = st.columns(4)

    a.metric(
        "Application latency",
        f"{latency:.1f} ms" if latency is not None else "N/A"
    )

    b.metric(
        "Failure rate",
        f"{failure_rate:.2f}%" if failure_rate is not None else "N/A"
    )

    c.metric(
        "CPU",
        f"{system[0]['cpu']}%" if system else "N/A"
    )

    d.metric(
        "Memory",
        f"{system[0]['memory']}%" if system else "N/A"
    )

    if app:
        df = pd.DataFrame(app)
        df["time"] = pd.to_datetime(df["time"], utc=True)
        df["latency_ms"] = df["avg_seconds"] * 1000

        st.subheader("Application response time")
        st.line_chart(
            df.sort_values("time"),
            x="time",
            y="latency_ms",
        )

        st.subheader("Failed requests")
        st.bar_chart(
            df.sort_values("time"),
            x="time",
            y="failures",
        )

    if system:
        df = pd.DataFrame(system)
        df["time"] = pd.to_datetime(df["time"], utc=True)

        st.subheader("System resource utilisation")
        st.line_chart(
            df.sort_values("time"),
            x="time",
            y=["cpu", "memory"],
        )

    if not app or not system:
        st.warning("Some monitoring data is unavailable.")


elif page == "AI Investigator":

    st.title("AI incident investigator")

    with st.form("investigation"):

        mode = st.selectbox(
            "Investigation domain",
            ["Automatic", "Application", "Kubernetes"],
        )

        question = st.text_area(
            "Describe the incident",
            placeholder="Why are payment requests failing?",
            max_chars=2000,
        )

        submitted = st.form_submit_button(
            "Start investigation",
            type="primary",
        )

    if submitted and question.strip():

        domain = {
            "Automatic": None,
            "Application": "payment",
            "Kubernetes": "kubernetes",
        }[mode]

        lock = investigation_lock()

        if not lock.acquire(blocking=False):
            st.warning("Another investigation is running.")

        else:
            st.session_state.pop("latest_result", None)

            try:
                with st.spinner("Collecting evidence and investigating..."):
                    st.session_state["latest_result"] = (
                        run_investigation(question, domain)
                    )
            except Exception as error:
                st.error(
                    f"Investigation unavailable: {type(error).__name__}"
                )
            finally:
                lock.release()

    result = st.session_state.get("latest_result")

    if result:
        diagnosis = result["diagnosis"]

        st.subheader("Verified diagnosis")

        st.caption(result.get("completed_at", ""))
        st.text(result.get("question", ""))

        status = diagnosis.get(
            "workload_status",
            diagnosis.get("application_status", "insufficient_data")
        )

        label = status.replace("_", " ").capitalize()

        if status in {
            "no_demo_threshold_violation",
            "no_availability_issue_observed",
        }:
            st.success(label)

        elif status == "insufficient_data":
            st.info(label)

        else:
            st.warning(label)

        a, b, c = st.columns(3)

        a.metric("Domain", result["domain"].title())

        b.metric(
            "Evidence sources",
            len(result["evidence"])
        )

        c.metric(
            "Root cause",
            diagnosis.get("root_cause_status", "unknown")
        )

        section = result["report"].partition(
            "=== AI RECOMMENDATIONS ==="
        )[2]

        actions = [
            line[2:] for line in section.splitlines()
            if line.startswith("- ")
        ]

        if actions:
            st.subheader("Recommended actions")

            for action in actions:
                st.write("• " + action)

        with st.expander("Investigation report", expanded=False):
            st.code(result["report"], language="text")

        with st.expander("Structured diagnosis"):
            st.json(diagnosis)

        with st.expander("Collected evidence"):
            st.json(result["evidence"])

        st.download_button(
            "Export investigation report",
            json.dumps(result, indent=2),
            file_name="nexus-investigation.json",
            mime="application/json",
        )


elif page == "Kubernetes":

    st.title("Kubernetes observability")
    st.caption("Namespace: nexus")

    st.button("Refresh Kubernetes telemetry")

    pods = collect(get_kubernetes_pods)
    deployments = collect(get_kubernetes_deployments)
    metrics = collect(get_kubernetes_resource_metrics)
    events = collect(get_kubernetes_events)

    a, b, c = st.columns(3)

    a.metric(
        "Pods sampled",
        len(pods) if pods is not None else "N/A"
    )

    b.metric(
        "Deployments sampled",
        len(deployments) if deployments is not None else "N/A"
    )

    c.metric(
        "Historical restarts",
        sum(p["restart_count"] for p in pods)
        if pods is not None else "N/A"
    )

    st.subheader("Pod status")

    if pods is not None:
        st.dataframe([
            {
                "Pod": p["pod"],
                "Phase": p["phase"],
                "Restarts": p["restart_count"],
                "Containers ready": sum(
                    c["ready"] for c in p["containers"]
                ),
                "Containers": len(p["containers"]),
            }
            for p in pods
        ], hide_index=True)
    else:
        st.warning("Pod telemetry unavailable.")

    st.subheader("Deployment availability")

    if deployments is not None:
        st.dataframe([
            {
                "Deployment": d["deployment"],
                "Desired": d["desired_replicas"],
                "Available": d["available_replicas"],
                "Ready": d["ready_replicas"],
            }
            for d in deployments
        ], hide_index=True)
    else:
        st.warning("Deployment telemetry unavailable.")

    st.subheader("Container resource usage")

    if metrics is not None:
        summary = summarize_kubernetes(
            "get_kubernetes_resource_metrics", metrics
        )

        st.dataframe(
            summary["containers"],
            hide_index=True
        )
    else:
        st.warning("Resource metrics unavailable.")

    st.subheader("Recent recorded warnings")

    if events is not None:
        warnings = [
            e for e in events if e["type"] == "Warning"
        ]

        if warnings:
            st.dataframe(warnings, hide_index=True)
        else:
            st.info("No warning events in sampled telemetry.")
    else:
        st.warning("Event telemetry unavailable.")
