from sqlalchemy import text

from backend.app.core.redis import redis_client
from backend.app.db.session import SessionLocal
from backend.app.services.redis_service import RedisService


class HealthService:
    """
    Infrastructure health checks for the distributed
    job scheduler.

    PostgreSQL:
        Durable source of truth.

    Redis:
        Queue, DLQ, metrics, and worker heartbeats.

    Worker health:
        Determined from Redis heartbeat keys.
    """

    # ==================================================
    # DATABASE
    # ==================================================

    @staticmethod
    def check_database() -> str:
        """
        Verify PostgreSQL connectivity.
        """

        db = SessionLocal()

        try:

            db.execute(
                text("SELECT 1")
            )

            return "healthy"

        except Exception:

            return "unhealthy"

        finally:

            db.close()

    # ==================================================
    # REDIS
    # ==================================================

    @staticmethod
    def check_redis() -> str:
        """
        Verify Redis connectivity.
        """

        try:

            redis_client.ping()

            return "healthy"

        except Exception:

            return "unhealthy"

    # ==================================================
    # WORKERS
    # ==================================================

    @staticmethod
    def get_workers() -> list[dict]:
        """
        Return currently alive workers.
        """

        try:

            return (
                RedisService.get_active_workers()
            )

        except Exception:

            return []

    # ==================================================
    # COMPLETE HEALTH CHECK
    # ==================================================

    @classmethod
    def check(cls) -> dict:
        """
        Return complete infrastructure health status.
        """

        database_status = (
            cls.check_database()
        )

        redis_status = (
            cls.check_redis()
        )

        if redis_status == "healthy":

            workers = cls.get_workers()

        else:

            workers = []

        workers_status = (
            "healthy"
            if len(workers) > 0
            else "unhealthy"
        )

        # --------------------------------------------------
        # Overall status
        # --------------------------------------------------

        if (
            database_status == "healthy"
            and redis_status == "healthy"
            and workers_status == "healthy"
        ):

            overall_status = "healthy"

        elif (
            database_status == "unhealthy"
            or redis_status == "unhealthy"
        ):

            overall_status = "unhealthy"

        else:

            overall_status = "degraded"

        return {
            "status": overall_status,

            "services": {
                "api": "healthy",
                "database": database_status,
                "redis": redis_status,
            },

            "workers": {
                "status": workers_status,
                "count": len(workers),
                "active": workers,
            },
        }