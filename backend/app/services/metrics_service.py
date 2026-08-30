from backend.app.core.redis import redis_client


class MetricsService:
    """
    Distributed operational metrics backed by Redis.

    PostgreSQL remains the durable source of truth for jobs.
    Redis stores shared operational metrics so that all API,
    scheduler, recovery, and worker processes see the same values.
    """

    METRICS_KEY = "scheduler:metrics"

    COUNTERS = (
        "jobs_completed",
        "jobs_failed",
        "jobs_retried",
    )

    GAUGES = (
        "jobs_running",
    )

    # ==================================================
    # INTERNAL
    # ==================================================

    @classmethod
    def _increment(
        cls,
        metric: str,
        amount: int = 1,
    ) -> None:
        """
        Atomically increment a Redis metric.
        """

        redis_client.hincrby(
            cls.METRICS_KEY,
            metric,
            amount,
        )

    # ==================================================
    # COUNTERS
    # ==================================================

    @classmethod
    def increment_completed(cls) -> None:
        cls._increment("jobs_completed")

    @classmethod
    def increment_failed(cls) -> None:
        cls._increment("jobs_failed")

    @classmethod
    def increment_retried(cls) -> None:
        cls._increment("jobs_retried")

    # ==================================================
    # RUNNING JOBS
    # ==================================================

    @classmethod
    def job_started(cls) -> None:
        """
        Increment the number of currently running jobs.
        """

        cls._increment("jobs_running")

    @classmethod
    def job_finished(cls) -> None:
        """
        Decrement the number of currently running jobs.

        Redis HINCRBY is atomic. If the gauge somehow becomes
        negative, correct it back to zero.
        """

        result = redis_client.hincrby(
            cls.METRICS_KEY,
            "jobs_running",
            -1,
        )

        if result < 0:
            redis_client.hset(
                cls.METRICS_KEY,
                "jobs_running",
                0,
            )

    # ==================================================
    # READ
    # ==================================================

    @classmethod
    def get(cls, metric: str) -> int:
        """
        Return one metric from Redis.
        """

        value = redis_client.hget(
            cls.METRICS_KEY,
            metric,
        )

        if value is None:
            return 0

        if isinstance(value, bytes):
            value = value.decode("utf-8")

        return int(value)

    @classmethod
    def snapshot(cls) -> dict[str, int]:
        """
        Return all known metrics.

        All processes read from the same Redis hash.
        """

        values = redis_client.hgetall(
            cls.METRICS_KEY
        )

        snapshot: dict[str, int] = {}

        for metric in (
            *cls.COUNTERS,
            *cls.GAUGES,
        ):
            value = values.get(metric)

            if value is None:
                value = 0

            elif isinstance(value, bytes):
                value = value.decode("utf-8")

            snapshot[metric] = int(value)

        return snapshot

    # ==================================================
    # TESTING / DEVELOPMENT
    # ==================================================

    @classmethod
    def reset(cls) -> None:
        """
        Reset all distributed metrics.
        """

        redis_client.delete(
            cls.METRICS_KEY
        )