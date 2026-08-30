import time

from backend.app.core.config import settings
from backend.app.db.session import SessionLocal
from backend.app.services.recovery_service import RecoveryService


RECOVERY_INTERVAL_SECONDS = 5


def recover_jobs() -> None:
    """
    Find expired running jobs and put them back
    into the Redis pending queue.
    """

    db = SessionLocal()

    try:
        recovered = RecoveryService.recover_expired_jobs(db)

        if recovered:
            print(
                f"Recovery cycle completed. "
                f"Recovered {recovered} expired job(s)."
            )

    except Exception as exc:
        db.rollback()

        print(
            f"Recovery error: {exc}"
        )

    finally:
        db.close()


def run_recovery_worker() -> None:

    print(
        "Starting Job Recovery Worker..."
    )

    print(
        f"Recovery interval: "
        f"{RECOVERY_INTERVAL_SECONDS} seconds"
    )

    try:

        while True:

            recover_jobs()

            time.sleep(
                RECOVERY_INTERVAL_SECONDS
            )

    except KeyboardInterrupt:

        print(
            "\nRecovery worker shutting down..."
        )


if __name__ == "__main__":
    run_recovery_worker()