from datetime import datetime, timedelta, timezone

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from backend.app.core.config import settings
from backend.app.models.job import Job


def get_next_pending_job(db: Session) -> Job | None:
    """
    Return the highest-priority pending job that is ready to execute.

    This function only reads a job. It does not claim it.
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
            Job.scheduled_at.asc().nulls_first(),
            Job.created_at.asc(),
        )
        .limit(1)
    )

    return db.execute(
        statement
    ).scalar_one_or_none()


def claim_next_job(
    db: Session,
    worker_id: str,
) -> Job | None:
    """
    Atomically claim the next available job.

    A job can be claimed when:

    1. It is pending and ready to execute, OR
    2. It is running but its lease has expired.

    PostgreSQL FOR UPDATE SKIP LOCKED allows multiple workers
    to safely compete for jobs without blocking each other.

    The worker_id is explicitly supplied by the worker so that
    different workers can correctly identify themselves.
    """

    now = datetime.now(timezone.utc)

    expired_running_job = (
        (Job.status == "running")
        & Job.lease_expires_at.is_not(None)
        & (Job.lease_expires_at <= now)
    )

    pending_job = (
        (Job.status == "pending")
        & (
            Job.scheduled_at.is_(None)
            | (Job.scheduled_at <= now)
        )
    )

    statement = (
        select(Job)
        .where(
            or_(
                pending_job,
                expired_running_job,
            )
        )
        .order_by(
            Job.priority.desc(),
            Job.scheduled_at.asc().nulls_first(),
            Job.created_at.asc(),
        )
        .with_for_update(skip_locked=True)
        .limit(1)
    )

    job = db.execute(
        statement
    ).scalar_one_or_none()

    if job is None:
        return None

    job.status = "running"

    job.worker_id = worker_id

    job.lease_expires_at = (
        now
        + timedelta(
            seconds=settings.job_lease_duration_seconds
        )
    )

    job.last_heartbeat = now

    job.attempts += 1

    db.commit()

    db.refresh(job)

    return job


def claim_job_by_id(
    db: Session,
    job_id,
    worker_id: str,
) -> Job | None:
    """
    Atomically claim a specific job identified by job_id.

    Redis tells the worker which job to attempt.
    PostgreSQL remains the source of truth and decides
    whether the worker can actually claim the job.

    A job can be claimed when:

    1. It is pending and ready to execute, OR
    2. It is running but its lease has expired.
    """

    now = datetime.now(timezone.utc)

    expired_running_job = (
        (Job.status == "running")
        & Job.lease_expires_at.is_not(None)
        & (Job.lease_expires_at <= now)
    )

    pending_job = (
        (Job.status == "pending")
        & (
            Job.scheduled_at.is_(None)
            | (Job.scheduled_at <= now)
        )
    )

    statement = (
        select(Job)
        .where(
            Job.id == job_id,
            or_(
                pending_job,
                expired_running_job,
            ),
        )
        .with_for_update(skip_locked=True)
    )

    job = db.execute(
        statement
    ).scalar_one_or_none()

    if job is None:
        return None

    job.status = "running"

    job.worker_id = worker_id

    job.lease_expires_at = (
        now
        + timedelta(
            seconds=settings.job_lease_duration_seconds
        )
    )

    job.last_heartbeat = now

    job.attempts += 1

    db.commit()

    db.refresh(job)

    return job


def heartbeat_job(
    db: Session,
    job_id,
    worker_id: str,
) -> bool:
    """
    Renew the lease for a running job owned by this worker.

    Returns True when the heartbeat successfully renews the lease.
    Returns False when the job is no longer owned by this worker.
    """

    now = datetime.now(timezone.utc)

    statement = (
        select(Job)
        .where(
            Job.id == job_id,
            Job.status == "running",
            Job.worker_id == worker_id,
        )
        .with_for_update()
    )

    job = db.execute(
        statement
    ).scalar_one_or_none()

    if job is None:
        return False

    job.last_heartbeat = now

    job.lease_expires_at = (
        now
        + timedelta(
            seconds=settings.job_lease_duration_seconds
        )
    )

    db.commit()

    return True


def complete_job(
    db: Session,
    job_id,
    worker_id: str,
) -> bool:
    """
    Mark a running job as completed.

    Completion is idempotent.

    Behavior:

    1. RUNNING + owned by this worker
       -> mark COMPLETED and return True

    2. Already COMPLETED
       -> safely return True

    3. Job does not exist
       -> return False

    4. Job is running but owned by another worker
       -> return False

    5. Job is in another state
       -> return False

    PostgreSQL row locking ensures that concurrent completion
    attempts are serialized safely.
    """

    statement = (
        select(Job)
        .where(
            Job.id == job_id,
        )
        .with_for_update()
    )

    job = db.execute(
        statement
    ).scalar_one_or_none()

    if job is None:
        return False

    # ------------------------------------------------------
    # Idempotency
    # ------------------------------------------------------

    if job.status == "completed":

        return True

    # ------------------------------------------------------
    # Ownership check
    # ------------------------------------------------------

    if job.status != "running":

        return False

    if job.worker_id != worker_id:

        return False

    # ------------------------------------------------------
    # Complete the job
    # ------------------------------------------------------

    job.status = "completed"

    job.worker_id = None

    job.lease_expires_at = None

    job.last_heartbeat = None

    db.commit()

    return True