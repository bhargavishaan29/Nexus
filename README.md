# NEXUS — AI-Powered Site Reliability Engineering Copilot

NEXUS is a local, evidence-driven SRE copilot that monitors applications and Kubernetes workloads, investigates incidents using natural-language questions, and produces verified diagnoses with safe recommendations.

## Features

- Application and infrastructure monitoring
- Natural-language incident investigation
- Autonomous diagnostic tool selection
- Deterministic baseline comparison
- Real PostgreSQL and HTTP dependency diagnostics
- Database lock and failed-query correlation
- Kubernetes pod, deployment, event, log and resource monitoring
- Read-only Kubernetes RBAC
- Structured AI output validation
- Safe fallback for invalid or repeated tool selections
- Interactive monitoring and investigation dashboard
- Exportable JSON investigation reports

## Architecture

```mermaid
flowchart TD
    User[User] --> UI[Streamlit Dashboard]
    UI --> Router[Investigation Router]
    Router --> App[Application Investigator]
    Router --> K8s[Kubernetes Investigator]
    App --> Telemetry[Metrics and Logs]
    App --> DB[PostgreSQL Diagnostics]
    App --> HTTP[HTTP Dependency Diagnostics]
    K8s --> Cluster[Read-only Kubernetes API]
    App --> Analytics[Deterministic Analytics]
    K8s --> Analytics
    Analytics --> Diagnosis[Verified Diagnosis]
    Model[Local Ollama LLM] <--> App
    Model <--> K8s
    Diagnosis --> Report[Safe Recommendations and Report]
```

## Technology stack

| Component | Technology |
|---|---|
| Investigation engine | Python |
| Local language model | Qwen2.5 1.5B through Ollama |
| Application APIs | FastAPI |
| Database | PostgreSQL 18 |
| Container infrastructure | Docker Compose |
| Kubernetes | k3d / K3s |
| Dashboard | Streamlit |
| Development environment | Ubuntu Multipass on macOS ARM64 |

## Investigation workflow

1. Accept a natural-language incident description.
2. Route the request to the appropriate investigation domain.
3. Select approved diagnostic tools.
4. Collect live telemetry and assign evidence identifiers.
5. Apply policy-required follow-up diagnostics.
6. Compute deterministic summaries and classifications.
7. Validate AI-generated diagnosis or recommendation selections.
8. Return verified findings and safe recommendations.

Unverified underlying root causes remain classified as unknown.

## Application diagnostics

NEXUS monitors payment request latency, failures, system resources, application logs and individual dependency stages.

The demonstration payment application integrates:

- An actual PostgreSQL connection and read-only settings query.
- An actual HTTP request to a mock payment provider.
- Artificial application-processing delays for controlled experiments.

Database lock correlation matches failed query backend PIDs and query time windows against historical lock observations.

## Kubernetes diagnostics

NEXUS uses a namespace-scoped observer service account to collect:

- Pod readiness and container states
- Container restart and termination evidence
- Deployment replica availability
- Kubernetes events
- Bounded container log summaries
- Actual CPU and memory measurements

The Kubernetes observer cannot delete workloads, execute container commands, retrieve secrets or inspect workloads outside its assigned namespace.

## Running the configured development environment

Start the local Ollama service on the Mac and ensure the model is available:

```bash
ollama pull qwen2.5:1.5b
OLLAMA_HOST=192.168.252.1:11434 ollama serve
```

The host IP shown is specific to the development environment.

Open the Ubuntu VM:

```bash
multipass shell nexus
cd ~/nexus
docker compose start
```

Start the existing Kubernetes cluster if it is stopped:

```bash
k3d cluster start nexus
```

Refresh the observer credentials when needed:

```bash
python3 k8s/create_observer_config.py
```

Launch the dashboard:

```bash
./scripts/start_dashboard.sh
```

Open the URL printed in the terminal.

The original monitoring dashboard uses port 8501.
The interactive NEXUS Copilot dashboard uses port 8502.

## Configuration and provisioning

A new installation requires Docker Compose, Python, Ollama, Streamlit, k3d and a compatible kubectl binary.

The payment application requires a separate PostgreSQL database named nexus_payment, a login role named nexus_payment_reader, and a payment_settings table with id, enabled and currency fields.

The payment role requires permission to connect and read the settings table. Its password must be supplied using secrets/payment_db_password, which is excluded from Git.

After configuring the database and starting the application, collect healthy baselines:

```bash
python3 - <<'PY'
from copilot.baseline import (
    capture_baseline,
    capture_component_baseline,
)

capture_baseline()
capture_component_baseline()
PY
```

Kubernetes manifests are available in k8s/. The cluster requires the nexus namespace, the imported nexus-app:latest image and the observer RBAC configuration.

Administrator and observer kubeconfig files are stored outside the repository under ~/.kube/.

Fresh environment provisioning is currently a manual process. The startup commands above assume the development environment has already been configured.

## Example investigations

Application:

```python
from copilot.investigator import investigate

investigate("Why are payments failing?")
```

Kubernetes:

```python
from copilot.investigator import investigate

investigate("Why is my Kubernetes pod crashing?")
```

The same questions can be submitted through the web dashboard.

## Evaluation

Run the consolidated deterministic evaluation suite:

```bash
python3 -m copilot.evaluate_final
```

| Test category | Passed |
|---|---:|
| Application diagnostics | 5/5 |
| Database lock correlation | 4/4 |
| Kubernetes diagnostics | 9/9 |
| Investigation routing | 5/5 |
| Tool-selection safety | 2/2 |
| Total | 25/25 |

The 25-case suite achieved a 100% deterministic test pass rate.

Additional controlled live demonstrations verified:

- Real provider HTTP failures linked to payment failures.
- PostgreSQL query cancellations caused by observed lock contention.
- Correlation of seven out of seven canceled queries with a blocking process in one controlled test.
- Kubernetes missing-local-image failure diagnosis.
- Autonomous Kubernetes container crash diagnosis.
- Both investigation domains operating through the web dashboard.

These results do not establish general LLM accuracy or production reliability.

## Security and limitations

- The LLM selects from an approved diagnostic tool registry.
- No arbitrary shell execution is exposed to the model.
- Kubernetes observer access is read-only and namespace-scoped.
- Recommendations require human verification.
- Secrets and kubeconfig credentials are not committed.
- The dashboard is intended for local development and is not authenticated.
- Kubernetes snapshots and sampled logs may miss short-lived events.
- Database activity history is bounded and retained in memory.
- Baseline thresholds are demonstration thresholds, not production SLOs.
- Application and Kubernetes investigations are separate domains.
- Automatic cross-domain incident correlation is not implemented.
- Fresh environment provisioning is not fully automated.
- The system does not fine-tune or train its language model.

NEXUS is an educational and portfolio SRE copilot prototype, not a certified production incident-response system.
