from collections import deque
from threading import Thread, Event, Lock
from datetime import datetime, timezone

from database import get_database_activity


history = deque(maxlen=180)

history_lock = Lock()

stop_event = Event()

sampler_thread = None


def sample_activity():

    while not stop_event.is_set():

        try:

            snapshot = get_database_activity()[0]

            blocked = [
                s for s in snapshot["sessions"]
                if s["blocking_pids"]
            ]

            record = {
                "observed_at": snapshot["observed_at"],
                "status": "ok",

                "active_sessions_sampled":
                    snapshot["active_sessions_sampled"],

                "blocked_sessions":
                    snapshot["blocked_sessions"],

                "relation_lock_wait_observed": any(
                    s["wait_event_type"] == "Lock"
                    and s["wait_event"] == "relation"
                    for s in blocked
                ),

                "relation_lock_waits": [
                    {
                        "blocked_pid": s["pid"],
                        "blocking_pids": s["blocking_pids"]
                    }
                    for s in blocked
                    if s["wait_event_type"] == "Lock"
                    and s["wait_event"] == "relation"
                ],

                "blocked_pids": [
                    s["pid"] for s in blocked
                ],

                "blocking_pids": sorted({
                    pid
                    for s in blocked
                    for pid in s["blocking_pids"]
                })
            }

        except Exception:

            record = {
                "observed_at": datetime.now(
                    timezone.utc
                ).isoformat(),
                "status": "unavailable"
            }

        with history_lock:

            history.append(record)

        stop_event.wait(1)


def start_sampler():

    global sampler_thread

    if sampler_thread and sampler_thread.is_alive():
        return

    stop_event.clear()

    sampler_thread = Thread(
        target=sample_activity,
        daemon=True
    )

    sampler_thread.start()


def stop_sampler():

    stop_event.set()

    if sampler_thread:

        sampler_thread.join(timeout=5)


def get_recent_activity():

    now = datetime.now(timezone.utc)

    with history_lock:

        records = list(history)

    return [
        row for row in records
        if (
            now - datetime.fromisoformat(row["observed_at"])
        ).total_seconds() <= 180
    ]
