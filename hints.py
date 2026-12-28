import os
import psycopg

DB = os.getenv("DB_URL", "postgresql://nexus:nexus@localhost/nexus")

def latest(conn, query):
    return conn.execute(query).fetchone()

def hint(seconds, failure_rate, cpu):
    if failure_rate > 0.5 and seconds < 0.05:
        return "Bank looks DOWN: requests fail instantly. Check it is running."
    if seconds > 0.22 and cpu > 80:
        return "Slow and CPU high: the machine may be overloaded."
    if seconds > 0.22:
        return "Slow but CPU not high: the bank may be waiting on something."
    if failure_rate > 0.5:
        return "Many failures at normal speed: check the bank's errors."
    return "Looks normal."

def current_hint():
    with psycopg.connect(DB) as conn:
        t, seconds, failures, requests = latest(conn,
            "SELECT time, avg_seconds, failures, requests FROM app_metrics ORDER BY time DESC LIMIT 1")
        cpu = latest(conn, "SELECT cpu FROM metrics ORDER BY time DESC LIMIT 1")[0]
    rate = failures / requests if requests else 0
    return hint(seconds, rate, cpu)

if __name__ == "__main__":
    print(current_hint())
