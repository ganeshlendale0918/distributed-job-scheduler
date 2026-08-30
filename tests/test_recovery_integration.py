from datetime import datetime, timezone, timedelta
from unittest.mock import patch
from uuid import uuid4

from backend.app.db.session import SessionLocal
from backend.app.models.job import Job
from backend.app.services.queue_service import QueueService
from backend.app.services.recovery_service import RecoveryService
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


def test_expired_running_job_is_recovered_and_completed():

    crashed_worker_id = "crashed-worker-1"
    recovery_worker_id = "recovery-worker-1"

    # --------------------------------------------------
    # Step 1: Create a running job whose lease has expired
    # --------------------------------------------------

    expired_lease = (
        datetime.now(timezone.utc)
        - timedelta(seconds=5)
    )

    db = SessionLocal()

    try:

        job = Job(
            id=uuid4(),
            name="recovery-integration-test",
            status="running",
            priority=0,
            payload={
                "message": "recovery integration test"
            },
            scheduled_at=None,
            attempts=1,
            max_attempts=3,
            worker_id=crashed_worker_id,
            lease_expires_at=expired_lease,
            last_heartbeat=(
                datetime.now(timezone.utc)
                - timedelta(seconds=10)
            ),
        )

        db.add(job)
        db.commit()
        db.refresh(job)

        job_id = job.id

    finally:
        db.close()

    # --------------------------------------------------
    # Step 2: Job is initially running and NOT in Redis
    # --------------------------------------------------

    db = SessionLocal()

    try:

        job = db.get(
            Job,
            job_id,
        )

        assert job is not None
        assert job.status == "running"
        assert job.worker_id == crashed_worker_id

    finally:
        db.close()

    assert QueueService.queue_length() == 0

    # --------------------------------------------------
    # Step 3: Recovery worker detects expired lease
    # --------------------------------------------------

    db = SessionLocal()

    try:

        recovered = (
            RecoveryService.recover_expired_jobs(
                db
            )
        )

        assert recovered == 1

    finally:
        db.close()

    # --------------------------------------------------
    # Step 4: Verify PostgreSQL recovery state
    # --------------------------------------------------

    db = SessionLocal()

    try:

        recovered_job = db.get(
            Job,
            job_id,
        )

        assert recovered_job is not None

        assert recovered_job.status == "pending"

        assert recovered_job.worker_id is None

        assert recovered_job.lease_expires_at is None

        assert recovered_job.last_heartbeat is None

        # Recovery must NOT reset attempts.
        assert recovered_job.attempts == 1

    finally:
        db.close()

    # --------------------------------------------------
    # Step 5: Recovered job must be back in Redis
    # --------------------------------------------------

    assert QueueService.queue_length() == 1

    # --------------------------------------------------
    # Step 6: Another worker executes the recovered job
    # --------------------------------------------------

    with patch(
        "backend.app.workers.worker.execute_job",
        return_value="recovered-success",
    ):

        result = process_one_job(
            recovery_worker_id
        )

    assert result is True

    # --------------------------------------------------
    # Step 7: Verify final PostgreSQL state
    # --------------------------------------------------

    db = SessionLocal()

    try:

        completed_job = db.get(
            Job,
            job_id,
        )

        assert completed_job is not None

        assert completed_job.status == "completed"

        # One previous execution + one recovered execution.
        assert completed_job.attempts == 2

        assert completed_job.worker_id is None

        assert completed_job.lease_expires_at is None

        assert completed_job.last_heartbeat is None

        assert completed_job.last_error is None

    finally:
        db.close()

    # --------------------------------------------------
    # Step 8: Redis queue must be empty
    # --------------------------------------------------

    assert QueueService.queue_length() == 0