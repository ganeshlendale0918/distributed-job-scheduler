from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.models.job import Job
from backend.app.services.queue_service import QueueService


class RecoveryService:

    @staticmethod
    def recover_pending_jobs(db: Session) -> int:
        """
        Recover pending jobs that are ready to execute.

        Future scheduled jobs are NOT placed into Redis.
        They remain in PostgreSQL until Scheduler Worker
        dispatches them.

        PostgreSQL remains the source of truth.
        """

        now = datetime.now(timezone.utc)

        statement = (
            select(Job)
            .where(
                Job.status == "pending",
                (
                    Job.scheduled_at.is_(None)
                    | (Job.scheduled_at <= now)
                ),
            )
            .order_by(
                Job.priority.desc(),
                Job.created_at.asc(),
            )
        )

        jobs = db.execute(statement).scalars().all()

        recovered = 0

        for job in jobs:
            QueueService.enqueue_job(job.id)
            recovered += 1

        return recovered

    @staticmethod
    def recover_expired_jobs(db: Session) -> int:
        """
        Recover jobs whose worker lease has expired.

        Worker crash scenario:

            Worker-1 claims job
                    ↓
            Worker-1 crashes
                    ↓
            lease expires
                    ↓
            Recovery Worker detects it
                    ↓
            job becomes pending
                    ↓
            job is re-enqueued
                    ↓
            another worker can claim it

        PostgreSQL remains the source of truth.
        """

        now = datetime.now(timezone.utc)

        statement = (
            select(Job)
            .where(
                Job.status == "running",
                Job.worker_id.is_not(None),
                Job.lease_expires_at.is_not(None),
                Job.lease_expires_at <= now,
            )
            .with_for_update(
                skip_locked=True
            )
        )

        jobs = db.execute(
            statement
        ).scalars().all()

        recovered = 0

        for job in jobs:

            print(
                f"Recovering expired job: "
                f"{job.id} ({job.name}) "
                f"previous_worker={job.worker_id}"
            )

            # Return ownership to the system.
            job.status = "pending"

            job.worker_id = None
            job.lease_expires_at = None
            job.last_heartbeat = None

            # IMPORTANT:
            # Commit the PostgreSQL state before
            # putting the job into Redis.
            db.commit()

            # Only immediately executable jobs go
            # into the Redis worker queue.
            #
            # If a future scheduled time exists,
            # Scheduler Worker will dispatch it later.
            if (
                job.scheduled_at is None
                or job.scheduled_at <= now
            ):
                QueueService.enqueue_job(
                    job.id
                )

                print(
                    f"Re-enqueued expired job: "
                    f"{job.id}"
                )

            else:
                print(
                    f"Expired job {job.id} remains "
                    f"scheduled for "
                    f"{job.scheduled_at}"
                )

            recovered += 1

        return recovered