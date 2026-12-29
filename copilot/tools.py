import json
import os
from urllib.request import urlopen


SERVER_URL = os.getenv(
    "NEXUS_METRICS_URL",
    "http://localhost:8000"
)


def get_application_metrics():

    with urlopen(
        SERVER_URL + "/app-metrics",
        timeout=5
    ) as response:
        return json.load(response)


def get_system_metrics():

    with urlopen(
        SERVER_URL + "/metrics",
        timeout=5
    ) as response:
        return json.load(response)


TOOLS = {
    "get_application_metrics": get_application_metrics,
    "get_system_metrics": get_system_metrics
}
