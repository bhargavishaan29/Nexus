from datetime import datetime


def parse_time(value):

    try:

        timestamp = datetime.fromisoformat(value)

        if timestamp.tzinfo is not None:
            return timestamp

    except (ValueError, TypeError):
        pass

    return None


def correlate_database_locks(
    log_summary,
    activity_summary
):

    queries = log_summary.get(
        "database_analytics", {}
    ).get("canceled_queries", [])

    observations = activity_summary.get(
        "lock_observations", []
    )

    matches = []

    for query in queries:

        started = parse_time(query["started_at"])
        finished = parse_time(query["finished_at"])

        if not started or not finished or finished < started:
            continue

        blockers = set()

        for observation in observations:

            observed = parse_time(
                observation["observed_at"]
            )

            if observed is None:
                continue

            same_process = (
                query["backend_pid"]
                == observation["blocked_pid"]
            )

            within_query = (
                started <= observed <= finished
            )

            if same_process and within_query:

                blockers.update(
                    observation["blocking_pids"]
                )

        if blockers:

            matches.append({
                "backend_pid": query["backend_pid"],
                "query_started_at": query["started_at"],
                "query_finished_at": query["finished_at"],
                "blocking_pids": sorted(blockers)
            })

    return {
        "canceled_queries_examined": len(queries),

        "lock_correlated_failures": len(matches),

        "lock_contention_linked": bool(matches),

        "matches": matches
    }
