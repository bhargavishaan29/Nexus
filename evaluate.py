import os
import pandas as pd
import psycopg

DB = os.getenv("DB_URL", "postgresql://nexus:nexus@localhost/nexus")

# 1. Load the bank measurements
with psycopg.connect(DB) as conn:
    rows = conn.execute(
        "SELECT time, requests, failures, avg_seconds "
        "FROM app_metrics ORDER BY time").fetchall()
df = pd.DataFrame(rows, columns=["time", "requests", "failures", "seconds"])
df["time"] = pd.to_datetime(df["time"], utc=True)

# 2. Load the fault on/off times
log = pd.read_csv(os.getenv("FAULT_LOG", "faults.log"), names=["time", "state"])
log["time"] = pd.to_datetime(log["time"], utc=True, format="ISO8601")

# 3. Mark each row: was the fault on?
df["level"] = "off"
for t, state in zip(log["time"], log["state"]):
    df.loc[df["time"] >= t, "level"] = state
df["fault"] = df["level"] != "off"
print(df["fault"].value_counts())
# 4. Test Isolation Forest
from sklearn.ensemble import IsolationForest

df["failure_rate"] = df["failures"] / df["requests"]
features = ["seconds", "failure_rate"]

normal = df[~df["fault"]]                # ~ means "not"
train = normal.iloc[:len(normal) // 2]   # first half of normal rows
test = df.drop(train.index)              # everything else

model = IsolationForest(random_state=42)
model.fit(train[features])
flagged = model.predict(test[features]) == -1   # -1 means anomaly

fault = test["fault"].to_numpy()
print("Faults caught:", flagged[fault].sum(), "of", fault.sum())
print("False alarms:", flagged[~fault].sum(), "of", (~fault).sum())
# 5. Test z-score on the same rows
from statistics import mean, stdev


FLOOR = {"seconds": 0.02, "failure_rate": 0.05}
history = train[features].tail(30).to_dict("records")
z_flags = []
# 6. What did z-score learn from first?
print(df[["time", "seconds", "failure_rate", "fault"]].head(12).to_string())
for _, row in df.iterrows():          # one row at a time, oldest first
    now = {name: row[name] for name in features}
    if len(history) < 12:             # still learning
        history.append(now)
        z_flags.append(False)
        continue
    bad = False
    for name, value in now.items():
        past = [h[name] for h in history]
        if (value - mean(past)) / max(stdev(past), FLOOR[name]) > 3:
            bad = True
    z_flags.append(bad)
    if not bad:                       # learn only from normal-looking rows
        history = (history + [now])[-30:]

z = pd.Series(z_flags, index=df.index)[test.index].to_numpy()
print("Z-score faults caught:", z[fault].sum(), "of", fault.sum())
print("Z-score false alarms:", z[~fault].sum(), "of", (~fault).sum())
# 7. Results for each level
levels = test["level"].to_numpy()
for level in ["off", "mild", "on"]:
    rows = levels == level
    print(level, "rows:", rows.sum(),
          "| forest flagged:", flagged[rows].sum(),
          "| z-score flagged:", z[rows].sum())
# 8. Look at the mistakes
result = test[["time", "seconds", "failure_rate", "level"]].copy()
result["forest"] = flagged
result["z"] = z

print("MISSED STRONG FAULTS")
print(result[(result["level"] == "on") & ~result["z"]].to_string())
print("LATEST FOREST FALSE ALARMS")
print(result[(result["level"] == "off") & result["forest"]].tail(10).to_string())
# 9. Leave out rows with wrong labels
# 26-40: logged "on" but bank was normal. 466-469: bank was down, logged "off".
excluded = result.index.isin([*range(26, 41), *range(466, 470)])
clean = result[~excluded]

print("CLEAN RESULTS")
for level in ["off", "mild", "on"]:
    part = clean[clean["level"] == level]
    print(level, "rows:", len(part),
          "| forest flagged:", part["forest"].sum(),
          "| z-score flagged:", part["z"].sum())
