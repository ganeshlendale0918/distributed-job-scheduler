from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.core.config import settings
from backend.app.models.job import Job
from backend.app.services.queue_service import QueueService


class SchedulerService:
    """
    Finds PostgreSQL jobs that are ready to execute
    and dispatches them to Redis.

    PostgreSQL:
        Durable source of truth.

    Redis:
        Temporary dispatch queue.

    Backpressure:
        When Redis reaches max_queue_size, jobs remain
        pending in PostgreSQL and will be retried by a
        later scheduler cycle.
    """

    @staticmethod
    def dispatch_ready_jobs(
        db: Session,
        limit: int = 100,
    ) -> int:
        """
        Dispatch ready pending jobs to Redis.

        Returns:
            Number of jobs successfully dispatched.
        """

        now = datetime.now(timezone.utc)

        # ==================================================
        # FIND READY JOBS
        # ==================================================

        statement = (
            select(Job)
            .where(
                Job.status == "pending",
                (
                    Job.scheduled_at.is_(None)
                    | (
                        Job.scheduled_at <= now
                    )
                ),
            )
            .order_by(
                Job.priority.desc(),
                Job.scheduled_at.asc(),
                Job.created_at.asc(),
            )
            .limit(limit)
        )

        jobs = (
            db.execute(statement)
            .scalars()
            .all()
        )

        dispatched = 0

        # ==================================================
        # DISPATCH JOBS
        # ==================================================

        for job in jobs:

            queued = QueueService.enqueue_job(
                job.id
            )

            if queued:

                dispatched += 1

                continue

            # --------------------------------------------------
            # Backpressure detection
            # --------------------------------------------------
            #
            # enqueue_job(False) can mean:
            #
            # 1. job is already queued
            # 2. queue is full
            #
            # If queue has reached capacity, stop this cycle.
            #
            # The PostgreSQL job remains pending.
            # --------------------------------------------------

            if (
                QueueService.queue_length()
                >= settings.max_queue_size
            ):

                print(
                    "Scheduler backpressure: "
                    "Redis queue is full. "
                    "Stopping dispatch for this cycle."
                )

                break

            # --------------------------------------------------
            # Otherwise the job was probably already queued.
            #
            # Continue with the next job.
            # --------------------------------------------------

        return dispatched