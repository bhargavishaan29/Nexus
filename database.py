from datetime import datetime, timezone
import os
import time
import psycopg

from pathlib import Path


def check_payment_settings():

    result = {
        "connection_ms": None,
        "query_ms": None,
        "backend_pid": None,
        "query_started_at": None,
        "query_finished_at": None,
        "error": None
    }

    try:

        password = Path(
            os.environ["PAYMENT_DB_PASSWORD_FILE"]
        ).read_text().strip()

        connection_start = time.perf_counter()

        with psycopg.connect(
            host=os.environ["PAYMENT_DB_HOST"],
            dbname=os.environ["PAYMENT_DB_NAME"],
            user=os.environ["PAYMENT_DB_USER"],
            password=password,
            connect_timeout=3,
            autocommit=True,
            options="-c statement_timeout=2000"
        ) as conn:

            result["connection_ms"] = round(
                (time.perf_counter() - connection_start)
                * 1000,
                2
            )

            result["backend_pid"] = conn.info.backend_pid

            result["query_started_at"] = datetime.now(
                timezone.utc
            ).isoformat()

            query_start = time.perf_counter()

            try:

                row = conn.execute("""
                    SELECT enabled, currency
                    FROM payment_settings
                    WHERE id = 1
                """).fetchone()

            finally:

                result["query_finished_at"] = datetime.now(
                    timezone.utc
                ).isoformat()

                result["query_ms"] = round(
                    (time.perf_counter() - query_start)
                    * 1000,
                    2
                )

            if row is None or not row[0]:

                result["error"] = "settings_unavailable"

    except psycopg.errors.QueryCanceled:

        result["error"] = "query_canceled"

    except psycopg.Error:

        result["error"] = (
            "connection_error"
            if result["connection_ms"] is None
            else "query_error"
        )

    except (KeyError, OSError):

        result["error"] = "configuration_error"

    return result
def get_database_activity():

    from datetime import datetime, timezone

    password = Path(
        os.environ["PAYMENT_DB_PASSWORD_FILE"]
    ).read_text().strip()

    with psycopg.connect(
        host=os.environ["PAYMENT_DB_HOST"],
        dbname=os.environ["PAYMENT_DB_NAME"],
        user=os.environ["PAYMENT_DB_USER"],
        password=password,
        connect_timeout=3,
        autocommit=True,
        options="-c statement_timeout=2000"
    ) as conn:

        rows = conn.execute("""
            SELECT
                pid,
                wait_event_type,
                wait_event,
                pg_blocking_pids(pid)
            FROM pg_stat_activity
            WHERE datname = current_database()
              AND usename = current_user
              AND pid <> pg_backend_pid()
              AND state = 'active'
            ORDER BY pid
            LIMIT 30
        """).fetchall()

    sessions = [
        {
            "pid": row[0],
            "wait_event_type": row[1],
            "wait_event": row[2],
            "blocking_pids": row[3]
        }
        for row in rows
    ]

    return [
        {
            "observed_at": datetime.now(
                timezone.utc
            ).isoformat(),

            "active_sessions_sampled": len(sessions),

            "blocked_sessions": sum(
                bool(s["blocking_pids"])
                for s in sessions
            ),

            "sessions": sessions
        }
    ]
