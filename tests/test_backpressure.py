from datetime import datetime, timezone
from uuid import uuid4

from backend.app.core.config import settings
from backend.app.db.session import SessionLocal
from backend.app.models.job import Job
from backend.app.services.queue_service import QueueService
from backend.app.services.scheduler_service import SchedulerService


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


def create_pending_job():
    db = SessionLocal()

    try:
        job = Job(
            id=uuid4(),
            name="backpressure-test",
            status="pending",
            priority=0,
            payload={},
            scheduled_at=None,
            attempts=0,
            max_attempts=3,
            created_at=datetime.now(timezone.utc),
        )

        db.add(job)
        db.commit()
        db.refresh(job)

        return job.id

    finally:
        db.close()


def test_enqueue_rejects_job_when_queue_is_full():
    """
    QueueService must refuse new jobs when Redis reaches
    the configured maximum capacity.
    """

    original_max = settings.max_queue_size

    try:
        settings.max_queue_size = 2

        job_ids = [
            uuid4(),
            uuid4(),
            uuid4(),
        ]

        assert QueueService.enqueue_job(
            job_ids[0]
        ) is True

        assert QueueService.enqueue_job(
            job_ids[1]
        ) is True

        assert QueueService.queue_length() == 2

        # Third job must be rejected because the queue is full.
        assert QueueService.enqueue_job(
            job_ids[2]
        ) is False

        assert QueueService.queue_length() == 2

    finally:
        settings.max_queue_size = original_max


def test_backpressured_job_remains_pending_in_postgresql():
    """
    When Redis is full, the scheduler must leave the job
    pending in PostgreSQL rather than losing it.
    """

    original_max = settings.max_queue_size

    try:
        settings.max_queue_size = 1

        # Fill Redis.
        QueueService.enqueue_job(uuid4())

        job_id = create_pending_job()

        db = SessionLocal()

        try:
            dispatched = SchedulerService.dispatch_ready_jobs(
                db,
                limit=10,
            )

            assert dispatched == 0

            job = db.get(Job, job_id)

            assert job is not None
            assert job.status == "pending"

            assert QueueService.queue_length() == 1

        finally:
            db.close()

    finally:
        settings.max_queue_size = original_max


def test_scheduler_dispatches_pending_job_after_capacity_is_available():
    """
    A pending job rejected because of backpressure must become
    dispatchable on a later scheduler cycle after capacity
    becomes available.
    """

    original_max = settings.max_queue_size

    try:
        settings.max_queue_size = 1

        # Fill Redis.
        existing_job_id = uuid4()

        QueueService.enqueue_job(
            existing_job_id
        )

        job_id = create_pending_job()

        # First scheduler cycle: queue is full.
        db = SessionLocal()

        try:
            dispatched = SchedulerService.dispatch_ready_jobs(
                db,
                limit=10,
            )

            assert dispatched == 0

            job = db.get(Job, job_id)

            assert job is not None
            assert job.status == "pending"

        finally:
            db.close()

        # A worker consumes the existing job.
        dequeued = QueueService.dequeue_job()

        assert dequeued == existing_job_id

        assert QueueService.queue_length() == 0

        # Second scheduler cycle: capacity is now available.
        db = SessionLocal()

        try:
            dispatched = SchedulerService.dispatch_ready_jobs(
                db,
                limit=10,
            )

            assert dispatched == 1

            assert QueueService.queue_length() == 1

            job = db.get(Job, job_id)

            assert job is not None

            # Scheduler only dispatches. Worker changes status.
            assert job.status == "pending"

        finally:
            db.close()

    finally:
        settings.max_queue_size = original_max