from datetime import datetime, timezone, timedelta
from uuid import uuid4
from unittest.mock import patch

from backend.app.db.session import SessionLocal
from backend.app.models.job import Job
from backend.app.services.queue_service import QueueService
from backend.app.services.scheduler_service import SchedulerService
from backend.app.workers.worker import process_one_job


def setup_function():
    QueueService.clear_queue()
    QueueService.clear_dead_letter_queue()


def teardown_function():
    QueueService.clear_queue()
    QueueService.clear_dead_letter_queue()

    db = SessionLocal()

    try:
        db.query(Job).delete()
        db.commit()
    finally:
        db.close()


def test_scheduled_job_is_dispatched_when_due():

    worker_id = "scheduler-integration-worker"

    # --------------------------------------------------
    # Step 1: Create a future scheduled job
    # --------------------------------------------------

    scheduled_time = (
        datetime.now(timezone.utc)
        + timedelta(seconds=1)
    )

    db = SessionLocal()

    try:

        job = Job(
            id=uuid4(),
            name="scheduler-integration-test",
            status="pending",
            priority=0,
            payload={
                "message": "scheduled integration test"
            },
            scheduled_at=scheduled_time,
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
    # Step 2: Job should NOT initially be in Redis
    # --------------------------------------------------

    assert QueueService.queue_length() == 0

    # --------------------------------------------------
    # Step 3: Scheduler runs BEFORE scheduled_at
    # --------------------------------------------------

    db = SessionLocal()

    try:

        dispatched = (
            SchedulerService.dispatch_ready_jobs(
                db
            )
        )

        assert dispatched == 0

    finally:
        db.close()

    assert QueueService.queue_length() == 0

    # --------------------------------------------------
    # Step 4: Wait until scheduled time is reached
    # --------------------------------------------------

    deadline = (
        datetime.now(timezone.utc)
        + timedelta(seconds=5)
    )

    while datetime.now(timezone.utc) < deadline:

        db = SessionLocal()

        try:

            job = db.get(
                Job,
                job_id,
            )

            assert job is not None

            if (
                job.scheduled_at
                and job.scheduled_at
                <= datetime.now(timezone.utc)
            ):
                break

        finally:
            db.close()

        import time
        time.sleep(0.1)

    else:

        raise AssertionError(
            "Scheduled job never became due."
        )

    # --------------------------------------------------
    # Step 5: Scheduler dispatches the ready job
    # --------------------------------------------------

    db = SessionLocal()

    try:

        dispatched = (
            SchedulerService.dispatch_ready_jobs(
                db
            )
        )

        assert dispatched == 1

    finally:
        db.close()

    # --------------------------------------------------
    # Step 6: Job should now be in Redis
    # --------------------------------------------------

    assert QueueService.queue_length() == 1

    # --------------------------------------------------
    # Step 7: Worker executes the scheduled job
    # --------------------------------------------------

    with patch(
        "backend.app.workers.worker.execute_job",
        return_value="scheduled-success",
    ):

        result = process_one_job(
            worker_id
        )

    assert result is True

    # --------------------------------------------------
    # Step 8: Verify final PostgreSQL state
    # --------------------------------------------------

    db = SessionLocal()

    try:

        completed_job = db.get(
            Job,
            job_id,
        )

        assert completed_job is not None

        assert completed_job.status == "completed"

        assert completed_job.attempts == 1

        assert completed_job.worker_id is None

        assert completed_job.lease_expires_at is None

        assert completed_job.last_heartbeat is None

    finally:
        db.close()

    # --------------------------------------------------
    # Step 9: Redis queue must be empty
    # --------------------------------------------------

    assert QueueService.queue_length() == 0