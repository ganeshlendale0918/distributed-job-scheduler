import time

from backend.app.db.session import SessionLocal
from backend.app.services.scheduler_service import SchedulerService


SCHEDULER_INTERVAL_SECONDS = 2


def run_scheduler():
    print("Starting Job Scheduler Worker...")
    print(
        f"Scheduler interval: "
        f"{SCHEDULER_INTERVAL_SECONDS} seconds"
    )

    try:
        while True:

            db = SessionLocal()

            try:
                # ------------------------------------------
                # Dispatch scheduled jobs that are ready
                # ------------------------------------------

                dispatched = (
                    SchedulerService.dispatch_ready_jobs(
                        db
                    )
                )

                if dispatched > 0:
                    print(
                        f"Scheduler dispatched "
                        f"{dispatched} ready job(s)."
                    )

            except Exception as exc:
                db.rollback()

                print(
                    f"Scheduler error: {exc}"
                )

            finally:
                db.close()

            time.sleep(
                SCHEDULER_INTERVAL_SECONDS
            )

    except KeyboardInterrupt:
        print(
            "\nScheduler shutting down..."
        )


if __name__ == "__main__":
    run_scheduler()