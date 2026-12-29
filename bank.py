import json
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

SETTINGS.update({
    "application_slow": SETTINGS["off"],
    "database_slow": SETTINGS["off"],
    "provider_slow": SETTINGS["off"]
})

TARGETED_FAULTS = {
    "application_slow": "application_processing",
    "database_slow": "database",
    "provider_slow": "external_provider"
}


@app.post("/pay")
def pay():

    start_time = time.perf_counter()

    state = fault
    low, high, fail_chance = SETTINGS[state]

    base_delay = random.uniform(low, high)

    stages = {
        "application_processing": base_delay * 0.20,
        "database": base_delay * 0.35,
        "external_provider": base_delay * 0.45
    }

    affected_stage = TARGETED_FAULTS.get(state)

    if affected_stage:
        stages[affected_stage] += random.uniform(0.8, 1.5)

    stage_timings = {}

    for name, delay in stages.items():

        stage_start = time.perf_counter()

        time.sleep(delay)

        stage_timings[name] = round(
            (time.perf_counter() - stage_start) * 1000, 2
        )

    failed = random.random() < fail_chance

    elapsed_ms = round(
        (time.perf_counter() - start_time) * 1000, 2
    )

    log_entry = {
        "time": datetime.now(timezone.utc).isoformat(),
        "service": "payment",
        "operation": "payment_processing",
        "telemetry_kind": "simulated_stage_timings",
        "duration_ms": elapsed_ms,
        "status_code": 500 if failed else 200,
        "stage_timings_ms": stage_timings
    }

    log_path = os.getenv(
        "PAYMENT_LOG",
        "/app/logs/payment.jsonl"
    )

    try:
        with open(log_path, "a") as log:
            log.write(json.dumps(log_entry) + chr(10))
    except OSError:
        print("Unable to write payment log")

    if failed:
        raise HTTPException(500, "payment failed")

    return {
        "status": "ok",
        "seconds": round(elapsed_ms / 1000, 2)
    }


@app.post("/fault/{state}")
def set_fault(state: str):
    global fault
    fault = state if state in SETTINGS else "off"
    with open(os.getenv("FAULT_LOG", "faults.log"), "a") as f:
        f.write(f"{datetime.now(timezone.utc).isoformat()},{fault}\n")
    return {"fault": fault}
