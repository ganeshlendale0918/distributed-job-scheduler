from datetime import datetime, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.db.session import get_db
from backend.app.models.job import Job
from backend.app.schemas.job import (
    JobCreate,
    JobResponse,
    JobUpdate,
)
from backend.app.services.queue_service import QueueService


router = APIRouter(
    prefix="/api/v1/jobs",
    tags=["Jobs"],
)


# ==========================================================
# LIST JOBS
# ==========================================================

@router.get(
    "/",
    response_model=list[JobResponse],
)
def list_jobs(
    db: Session = Depends(get_db),
):
    """
    Return all jobs ordered by newest first.

    PostgreSQL is the durable source of truth.
    """

    statement = (
        select(Job)
        .order_by(Job.created_at.desc())
    )

    jobs = db.scalars(statement).all()

    return jobs


# ==========================================================
# DEAD LETTER QUEUE
# ==========================================================

@router.get(
    "/dlq",
    response_model=list[JobResponse],
)
def list_dead_letter_jobs(
    db: Session = Depends(get_db),
):
    """
    Return jobs currently present in the Redis Dead Letter Queue.

    Redis stores the ordered list of failed job IDs.

    PostgreSQL stores the complete job information.

    Therefore:

        Redis DLQ
             │
             │ job IDs
             ▼
        PostgreSQL
             │
             ▼
        JobResponse objects

    This keeps PostgreSQL as the durable source of truth while
    Redis remains responsible for DLQ coordination.
    """

    # ------------------------------------------------------
    # Get job IDs from Redis DLQ
    # ------------------------------------------------------

    dlq_job_ids = QueueService.get_dead_letter_jobs()

    if not dlq_job_ids:
        return []

    # ------------------------------------------------------
    # Convert Redis strings into UUIDs
    # ------------------------------------------------------

    job_uuids = []

    for job_id in dlq_job_ids:
        try:
            job_uuids.append(UUID(str(job_id)))
        except (
            ValueError,
            TypeError,
        ):
            # QueueService already filters invalid Redis IDs,
            # but keep the API defensive.
            continue

    if not job_uuids:
        return []

    # ------------------------------------------------------
    # Fetch complete job records from PostgreSQL
    # ------------------------------------------------------

    statement = select(Job).where(
        Job.id.in_(job_uuids)
    )

    jobs = db.scalars(statement).all()

    # ------------------------------------------------------
    # Preserve Redis DLQ order
    # ------------------------------------------------------

    jobs_by_id = {
        str(job.id): job
        for job in jobs
    }

    ordered_jobs = []

    for job_id in dlq_job_ids:
        job = jobs_by_id.get(str(job_id))

        if job is not None:
            ordered_jobs.append(job)

    return ordered_jobs


# ==========================================================
# GET JOB
# ==========================================================

@router.get(
    "/{job_id}",
    response_model=JobResponse,
)
def get_job(
    job_id: UUID,
    db: Session = Depends(get_db),
):
    """
    Return a single job.
    """

    job = db.get(
        Job,
        job_id,
    )

    if job is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Job not found",
        )

    return job


# ==========================================================
# CREATE JOB
# ==========================================================

@router.post(
    "/",
    response_model=JobResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_job(
    job_data: JobCreate,
    db: Session = Depends(get_db),
):
    """
    Create a job in PostgreSQL.

    PostgreSQL is the durable source of truth.

    Immediate jobs are placed directly into Redis.

    Scheduled jobs remain in PostgreSQL until the
    Scheduler Worker dispatches them.
    """

    # ------------------------------------------------------
    # Step 1: Create job in PostgreSQL
    # ------------------------------------------------------

    job = Job(
        name=job_data.name,
        priority=job_data.priority,
        payload=job_data.payload,
        scheduled_at=job_data.scheduled_at,
        max_attempts=job_data.max_attempts,
        status="pending",
        attempts=0,
    )

    db.add(job)

    db.commit()

    db.refresh(job)

    # ------------------------------------------------------
    # Step 2: Determine whether job is immediately runnable
    # ------------------------------------------------------

    now = datetime.now(timezone.utc)

    if (
        job.scheduled_at is None
        or job.scheduled_at <= now
    ):

        print(
            f"[QUEUE DEBUG] Attempting to enqueue job: "
            f"{job.id}"
        )

        try:

            enqueue_result = (
                QueueService.enqueue_job(
                    job.id
                )
            )

            print(
                f"[QUEUE DEBUG] Enqueue result for "
                f"{job.id}: {enqueue_result}"
            )

            queue_length = (
                QueueService.queue_length()
            )

            print(
                f"[QUEUE DEBUG] Queue length after "
                f"enqueue: {queue_length}"
            )

        except Exception as exc:

            print(
                f"[QUEUE DEBUG] Redis enqueue error "
                f"for job {job.id}: {exc}"
            )

            # PostgreSQL already contains the job.
            #
            # Do not delete the job if Redis temporarily
            # fails. The scheduler/recovery path can retry it.

    else:

        print(
            f"[QUEUE DEBUG] Job {job.id} treated as "
            f"scheduled. "
            f"scheduled_at={job.scheduled_at}, "
            f"now={now}"
        )

    return job


# ==========================================================
# UPDATE JOB
# ==========================================================

@router.patch(
    "/{job_id}",
    response_model=JobResponse,
)
def update_job(
    job_id: UUID,
    job_data: JobUpdate,
    db: Session = Depends(get_db),
):
    """
    Update a pending job.
    """

    job = db.get(
        Job,
        job_id,
    )

    if job is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Job not found",
        )

    if job.status != "pending":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"Job cannot be updated while status "
                f"is '{job.status}'. Only pending jobs "
                f"can be updated."
            ),
        )

    update_data = job_data.model_dump(
        exclude_unset=True
    )

    for field, value in update_data.items():
        setattr(
            job,
            field,
            value,
        )

    db.commit()

    db.refresh(job)

    return job


# ==========================================================
# CANCEL JOB
# ==========================================================

@router.post(
    "/{job_id}/cancel",
    response_model=JobResponse,
)
def cancel_job(
    job_id: UUID,
    db: Session = Depends(get_db),
):
    """
    Cancel a pending job.
    """

    job = db.get(
        Job,
        job_id,
    )

    if job is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Job not found",
        )

    if job.status != "pending":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"Job cannot be cancelled while status "
                f"is '{job.status}'. Only pending jobs "
                f"can be cancelled."
            ),
        )

    job.status = "cancelled"
    job.worker_id = None
    job.lease_expires_at = None
    job.last_heartbeat = None

    db.commit()

    db.refresh(job)

    return job


# ==========================================================
# REPLAY FAILED JOB
# ==========================================================

@router.post(
    "/{job_id}/replay",
    response_model=JobResponse,
)
def replay_job(
    job_id: UUID,
    db: Session = Depends(get_db),
):
    """
    Replay a permanently failed job.

    Required state:

        PostgreSQL:
            status = failed

        Redis:
            job exists in DLQ

    Replay flow:

        Redis DLQ
             │
             │ atomic replay
             ▼
        Redis pending queue
             │
             ▼
        PostgreSQL
        status = pending
        attempts = 0

    Redis queue capacity is respected by QueueService.
    """

    job = db.get(
        Job,
        job_id,
    )

    if job is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Job not found",
        )

    if job.status != "failed":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"Job cannot be replayed while status "
                f"is '{job.status}'. Only failed jobs "
                f"can be replayed."
            ),
        )

    # ------------------------------------------------------
    # Replay Redis DLQ entry first
    # ------------------------------------------------------
    #
    # This is intentionally done before modifying PostgreSQL.
    #
    # If Redis says the job does not exist in the DLQ or
    # the pending queue is full, PostgreSQL remains "failed".
    #

    try:

        replayed = (
            QueueService.replay_dead_letter_job(
                job.id
            )
        )

    except Exception as exc:

        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=(
                "Unable to communicate with Redis while "
                f"replaying job: {exc}"
            ),
        )

    if not replayed:

        queue_length = (
            QueueService.queue_length()
        )

        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                "Job could not be replayed. It may no longer "
                "exist in the Redis DLQ or the pending queue "
                f"may be full. Current pending queue length: "
                f"{queue_length}."
            ),
        )

    # ------------------------------------------------------
    # Reset PostgreSQL state
    # ------------------------------------------------------

    job.status = "pending"
    job.attempts = 0
    job.last_error = None
    job.failed_at = None
    job.worker_id = None
    job.lease_expires_at = None
    job.last_heartbeat = None

    try:

        db.commit()

        db.refresh(job)

    except Exception:

        db.rollback()

        # Redis has already moved the job into the pending
        # queue. The database transaction failed, so report
        # the inconsistency rather than pretending replay
        # succeeded.

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=(
                "Job was moved from the Redis DLQ but its "
                "PostgreSQL state could not be updated."
            ),
        )

    return job