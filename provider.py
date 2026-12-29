import random
import time

from fastapi import FastAPI, HTTPException


app = FastAPI()

fault = "off"


@app.get("/health")
def health():

    return {"status": "healthy"}


@app.post("/authorize")
def authorize():

    if fault == "slow":

        time.sleep(random.uniform(0.8, 1.5))

    elif fault == "error":

        raise HTTPException(
            status_code=503,
            detail="Provider unavailable"
        )

    else:

        time.sleep(random.uniform(0.02, 0.08))

    return {
        "authorized": True,
        "provider": "mock_payment_provider"
    }


@app.post("/fault/{state}")
def set_fault(state: str):

    global fault

    if state not in ("off", "slow", "error"):

        raise HTTPException(
            status_code=400,
            detail="Invalid fault state"
        )

    fault = state

    return {"fault": fault}
