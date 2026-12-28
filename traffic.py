import os
import time
from datetime import datetime, timezone
import requests

while True:
    start, times, failures = time.time(), [], 0
    while time.time() - start < 5:
        t = time.time()
        try:
            requests.post(os.getenv("BANK_URL", "http://127.0.0.1:8001") + "/pay", timeout=5).raise_for_status()
        except requests.RequestException:
            failures += 1
        times.append(time.time() - t)
        time.sleep(0.2)

    summary = {
        "time": datetime.now(timezone.utc).isoformat(),
        "requests": len(times),
        "failures": failures,
        "avg_seconds": sum(times) / len(times),
    }
    print(summary)
    try:
        requests.post(os.getenv("SERVER_URL", "http://127.0.0.1:8000") + "/app-metrics", json=summary, timeout=3).raise_for_status()
    except requests.RequestException as e:
        print("could not send:", e)
