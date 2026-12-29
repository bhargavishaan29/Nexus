from contextlib import asynccontextmanager
from activity_history import start_sampler, stop_sampler, get_recent_activity
from database import check_payment_settings
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError
import json
import os
import random
import time
from datetime import datetime, timezone
from fastapi import FastAPI, HTTPException

@asynccontextmanager
async def lifespan(app):

    start_sampler()

    try:
        yield
    finally:
        stop_sampler()


app = FastAPI(lifespan=lifespan)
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

    provider_url = os.getenv("PROVIDER_URL")

    database_enabled = bool(
        os.getenv("PAYMENT_DB_HOST")
    )

    database_result = {
        "connection_ms": None,
        "query_ms": None,
        "error": None
    }


    provider_status = None
    provider_error = None

    stage_timings = {}

    for name, delay in stages.items():

        stage_start = time.perf_counter()

        if name == "database" and database_enabled:

            database_result = check_payment_settings()

        elif name == "external_provider" and database_result["error"]:

            continue

        elif name == "external_provider" and provider_url:

            request = Request(
                provider_url + "/authorize",
                method="POST"
            )

            try:

                with urlopen(request, timeout=3) as response:

                    provider_status = response.status
                    response.read(1024)

            except HTTPError as e:

                provider_status = e.code
                provider_error = "http_error"

            except TimeoutError:

                provider_error = "timeout"

            except URLError:

                provider_error = "connection_error"

        else:

            time.sleep(delay)

        stage_timings[name] = round(
            (time.perf_counter() - stage_start) * 1000, 2
        )

    failed = random.random() < fail_chance

    status_code = (
        503 if database_result["error"]
        else 502 if provider_error
        else 500 if failed
        else 200
    )

    elapsed_ms = round(
        (time.perf_counter() - start_time) * 1000, 2
    )

    log_entry = {
        "time": datetime.now(timezone.utc).isoformat(),
        "service": "payment",
        "operation": "payment_processing",
        "telemetry_kind": (
            "real_database_and_http_stages"
            if database_enabled and provider_url
            else "mixed_real_http_and_simulated_stages"
            if provider_url
            else "simulated_stage_timings"
        ),
        "duration_ms": elapsed_ms,
        "status_code": status_code,
        "stage_timings_ms": stage_timings,
        "provider_status_code": provider_status,
        "provider_error": provider_error,
        "database_connection_ms": database_result["connection_ms"],
        "database_query_ms": database_result["query_ms"],
        "database_error": database_result["error"],
        "database_backend_pid": database_result.get("backend_pid"),
        "database_query_started_at": database_result.get("query_started_at"),
        "database_query_finished_at": database_result.get("query_finished_at")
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

    if database_result["error"]:
        raise HTTPException(503, "Database operation failed")

    if provider_error:
        raise HTTPException(502, "Provider request failed")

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


@app.get("/diagnostics/database")
def database_diagnostics():

    from database import get_database_activity

    try:

        return get_database_activity()

    except Exception:

        raise HTTPException(
            status_code=503,
            detail="Database diagnostics unavailable"
        )


@app.get("/diagnostics/database/history")
def database_activity_history():

    return get_recent_activity()
