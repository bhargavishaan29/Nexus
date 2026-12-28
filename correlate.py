import os
import pandas as pd
import psycopg

DB = os.getenv("DB_URL", "postgresql://nexus:nexus@localhost/nexus")

def load(query):
    with psycopg.connect(DB) as conn:
        cur = conn.execute(query)
        df = pd.DataFrame(cur.fetchall(), columns=[c.name for c in cur.description])
    df["time"] = pd.to_datetime(df["time"], utc=True)
    return df

bank = load("SELECT time, avg_seconds, failures, requests FROM app_metrics ORDER BY time")
system = load("SELECT time, cpu, memory FROM metrics ORDER BY time")
bank["failure_rate"] = bank["failures"] / bank["requests"]

# join each bank row with the nearest machine row in time
df = pd.merge_asof(bank, system, on="time", direction="nearest",
                   tolerance=pd.Timedelta("10s")).dropna()

print(df[["avg_seconds", "failure_rate", "cpu", "memory"]].corr().round(2))
import matplotlib
matplotlib.use("Agg")   # draw to a file, since the VM has no screen
import matplotlib.pyplot as plt

df.plot(x="time", y=["avg_seconds", "memory", "cpu"], subplots=True, figsize=(12, 8))
plt.savefig("correlation.png")
