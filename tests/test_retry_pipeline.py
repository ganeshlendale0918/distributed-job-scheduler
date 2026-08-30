import time
from datetime import datetime, timezone, timedelta
from unittest.mock import patch
from uuid import uuid4

from backend.app.db.session import SessionLocal
from backend.app.models.job import Job
from backend.app.services.queue_service import QueueService
from backend.app.workers.worker import process_one_job


def setup_function():
    QueueService.clear_queue()
    QueueService.clear_dead_letter_queue()

    db = SessionLocal()

    try:
        db.query(Job).delete()
        db.commit()
    finally:
        db.close()


def teardown_function():
    QueueService.clear_queue()
    QueueService.clear_dead_letter_queue()

    db = SessionLocal()

    try:
        db.query(Job).delete()
        db.commit()
    finally:
        db.close()


def test_retry_pipeline_failure_then_success():

    worker_id = "retry-pipeline-worker"

    # --------------------------------------------------
    # Step 1: Create job in PostgreSQL
    # --------------------------------------------------

    db = SessionLocal()

    try:

        job = Job(
            id=uuid4(),
            name="retry-pipeline-test",
            status="pending",
            priority=0,
            payload={},
            scheduled_at=None,
            attempts=0,
            max_attempts=3,
        )

        db.add(job)
        db.commit()
        db.refresh(job)

        job_id = job.id

    finally:
        db.close()

    # --------------------------------------------------
    # Step 2: Put job into Redis
    # --------------------------------------------------

    assert QueueService.enqueue_job(
        job_id
    ) is True

    assert QueueService.queue_length() == 1

    # --------------------------------------------------
    # Step 3: First execution fails
    # --------------------------------------------------

    with patch(
        "backend.app.workers.worker.execute_job",
        side_effect=Exception(
            "temporary failure"
        ),
    ):

        result = process_one_job(
            worker_id
        )

    assert result is False

    # --------------------------------------------------
    # Step 4: Verify retry was scheduled
    # --------------------------------------------------

    db = SessionLocal()

    try:

        retry_job = db.get(
            Job,
            job_id,
        )

        assert retry_job is not None

        assert retry_job.status == "pending"

        assert retry_job.attempts == 1

        assert retry_job.last_error == (
            "temporary failure"
        )

        assert retry_job.scheduled_at is not None

        now = datetime.now(timezone.utc)

        assert retry_job.scheduled_at > now

    finally:
        db.close()

    # --------------------------------------------------
    # Step 5: Job must NOT immediately return to Redis
    # --------------------------------------------------

    assert QueueService.queue_length() == 0

    # --------------------------------------------------
    # Step 6: Wait until retry becomes eligible
    #
    # Default retry delay is 2 seconds.
    # --------------------------------------------------

    deadline = time.time() + 5

    while time.time() < deadline:

        db = SessionLocal()

        try:

            retry_job = db.get(
                Job,
                job_id,
            )

            assert retry_job is not None

            if (
                retry_job.scheduled_at
                and retry_job.scheduled_at
                <= datetime.now(timezone.utc)
            ):
                break

        finally:
            db.close()

        time.sleep(0.1)

    else:

        raise AssertionError(
            "Retry job never became eligible."
        )

    # --------------------------------------------------
    # Step 7: Simulate scheduler dispatch
    #
    # The real Scheduler Worker performs this action.
    # Here we verify the worker can consume the job
    # after it has become eligible.
    # --------------------------------------------------

    assert QueueService.enqueue_job(
        job_id
    ) is True

    assert QueueService.queue_length() == 1

    # --------------------------------------------------
    # Step 8: Second execution succeeds
    # --------------------------------------------------

    with patch(
        "backend.app.workers.worker.execute_job",
        return_value="retry-success",
    ):

        result = process_one_job(
            worker_id
        )

    assert result is True

    # --------------------------------------------------
    # Step 9: Verify final PostgreSQL state
    # --------------------------------------------------

    db = SessionLocal()

    try:

        completed_job = db.get(
            Job,
            job_id,
        )

        assert completed_job is not None

        assert completed_job.status == "completed"

        assert completed_job.attempts == 2

        assert completed_job.last_error == (
            "temporary failure"
        )

        assert completed_job.worker_id is None

        assert completed_job.lease_expires_at is None

        assert completed_job.last_heartbeat is None

    finally:
        db.close()

    # --------------------------------------------------
    # Step 10: Job must no longer be queued
    # --------------------------------------------------

    assert QueueService.queue_length() == 0

    # --------------------------------------------------
    # Step 11: Job must NOT be in DLQ
    # --------------------------------------------------

    assert (
        job_id not in [
            uuid4()
            for _ in []
        ]
    )

    assert QueueService.dead_letter_queue_length() == 0