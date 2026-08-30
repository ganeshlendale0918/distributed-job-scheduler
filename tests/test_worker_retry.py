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


def teardown_function():
    QueueService.clear_queue()
    QueueService.clear_dead_letter_queue()

    db = SessionLocal()

    try:
        db.query(Job).delete()
        db.commit()
    finally:
        db.close()


def test_failed_job_uses_exponential_retry_backoff():
    db = SessionLocal()

    job = Job(
        id=uuid4(),
        name="retry-test",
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

    db.close()

    QueueService.enqueue_job(job_id)

    before = datetime.now(timezone.utc)

    with patch(
        "backend.app.workers.worker.execute_job",
        side_effect=Exception("simulated failure"),
    ):
        result = process_one_job("test-worker")

    after = datetime.now(timezone.utc)

    assert result is False

    db = SessionLocal()

    try:
        failed_job = db.get(Job, job_id)

        assert failed_job is not None

        assert failed_job.status == "pending"

        assert failed_job.attempts == 1

        assert failed_job.last_error == "simulated failure"

        assert failed_job.scheduled_at is not None

        expected_min = (
            before + timedelta(seconds=2)
        )

        expected_max = (
            after + timedelta(seconds=2)
        )

        assert failed_job.scheduled_at >= expected_min
        assert failed_job.scheduled_at <= expected_max

    finally:
        db.close()

    # The job must NOT be immediately re-enqueued.
    assert QueueService.queue_length() == 0