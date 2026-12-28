import os
import random
import time
from datetime import datetime, timezone
from fastapi import FastAPI, HTTPException

app = FastAPI()
fault = "off"
# state: (fastest delay, slowest delay, chance of failure)
SETTINGS = {"off": (0.05, 0.2, 0.01),
            "mild": (0.1, 0.3, 0.08),
            "on": (0.8, 2.0, 0.3)}

@app.post("/pay")
def pay():
    low, high, fail_chance = SETTINGS[fault]
    delay = random.uniform(low, high)
    time.sleep(delay)
    if random.random() < fail_chance:
        raise HTTPException(500, "payment failed")
    return {"status": "ok", "seconds": round(delay, 2)}

@app.post("/fault/{state}")
def set_fault(state: str):
    global fault
    fault = state if state in SETTINGS else "off"
    with open(os.getenv("FAULT_LOG", "faults.log"), "a") as f:
        f.write(f"{datetime.now(timezone.utc).isoformat()},{fault}\n")
    return {"fault": fault}
