import os
from datetime import datetime
import psycopg
from psycopg.rows import dict_row
from fastapi import FastAPI
from pydantic import BaseModel

DB = os.getenv("DB_URL", "postgresql://nexus:nexus@localhost/nexus")
app = FastAPI()

with psycopg.connect(DB) as conn:
    conn.execute("""CREATE TABLE IF NOT EXISTS metrics (
        time TIMESTAMPTZ, cpu REAL, memory REAL, disk REAL,
        sent_bytes BIGINT, recv_bytes BIGINT)""")

class Reading(BaseModel):
    time: datetime
    cpu: float
    memory: float
    disk: float
    sent_bytes: int
    recv_bytes: int

@app.post("/metrics")
def add_metric(r: Reading):
    with psycopg.connect(DB) as conn:
        conn.execute(
            "INSERT INTO metrics VALUES (%s, %s, %s, %s, %s, %s)",
            (r.time, r.cpu, r.memory, r.disk, r.sent_bytes, r.recv_bytes))
        count = conn.execute("SELECT COUNT(*) FROM metrics").fetchone()[0]
    return {"stored": count}

@app.get("/metrics")
def get_metrics():
    with psycopg.connect(DB, row_factory=dict_row) as conn:
        return conn.execute(
            "SELECT * FROM metrics ORDER BY time DESC LIMIT 10").fetchall()

with psycopg.connect(DB) as conn:
    conn.execute("""CREATE TABLE IF NOT EXISTS app_metrics (
        time TIMESTAMPTZ, requests INT, failures INT, avg_seconds REAL)""")

class AppReading(BaseModel):
    time: datetime
    requests: int
    failures: int
    avg_seconds: float

@app.post("/app-metrics")
def add_app_metric(r: AppReading):
    with psycopg.connect(DB) as conn:
        conn.execute("INSERT INTO app_metrics VALUES (%s, %s, %s, %s)",
                     (r.time, r.requests, r.failures, r.avg_seconds))
    return {"ok": True}
@app.get("/app-metrics")
def get_app_metrics():
    with psycopg.connect(DB, row_factory=dict_row) as conn:
        return conn.execute("""
            SELECT time, requests, failures, avg_seconds
            FROM app_metrics
            ORDER BY time DESC
            LIMIT 10
        """).fetchall()
