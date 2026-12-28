import os
import time
from datetime import datetime, timezone
import psutil
import requests

URL = os.getenv("SERVER_URL", "http://127.0.0.1:8000") + "/metrics"
last = psutil.net_io_counters()

while True:
    cpu = psutil.cpu_percent(interval=5)
    net = psutil.net_io_counters()
    reading = {
        "time": datetime.now(timezone.utc).isoformat(),
        "cpu": cpu,
        "memory": psutil.virtual_memory().percent,
        "disk": psutil.disk_usage("/").percent,
        "sent_bytes": net.bytes_sent - last.bytes_sent,
        "recv_bytes": net.bytes_recv - last.bytes_recv,
    }
    last = net
    try:
        r = requests.post(URL, json=reading, timeout=3)
        r.raise_for_status()
        print("sent", r.json())
    except requests.RequestException as e:
        print("could not send:", e)
