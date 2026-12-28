import os
import time
from datetime import datetime, timezone
from statistics import mean, stdev
import psycopg

DB = os.getenv("DB_URL", "postgresql://nexus:nexus@localhost/nexus")
FLOOR = {"seconds": 0.02, "failure_rate": 0.05}
history = []
alerting = False
last = datetime.now(timezone.utc)

with psycopg.connect(DB) as conn:
    conn.execute("CREATE TABLE IF NOT EXISTS alerts (time TIMESTAMPTZ, message TEXT)")

while True:
    with psycopg.connect(DB) as conn:
        rows = conn.execute(
            "SELECT time, requests, failures, avg_seconds FROM app_metrics "
            "WHERE time > %s ORDER BY time", (last,)).fetchall()
        for when, requests, failures, seconds in rows:
            last = when
            now = {"seconds": seconds, "failure_rate": failures / requests}
            if len(history) < 12:
                history.append(now)
                print("learning...", len(history), "of 12")
                continue
            bad = []
            for name, value in now.items():
                past = [h[name] for h in history]
                if (value - mean(past)) / max(stdev(past), FLOOR[name]) > 3:
                    bad.append(f"{name}={value:.2f}")
            if bad:
                print("ANOMALY", ", ".join(bad))
                if not alerting:
                    conn.execute("INSERT INTO alerts VALUES (%s, %s)",
                                 (when, ", ".join(bad)))
            else:
                print("normal")
                history = (history + [now])[-30:]
            alerting = bool(bad)
    time.sleep(5)
