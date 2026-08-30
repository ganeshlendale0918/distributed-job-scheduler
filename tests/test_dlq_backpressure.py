from uuid import uuid4

from backend.app.core.config import settings
from backend.app.db.session import SessionLocal
from backend.app.models.job import Job
from backend.app.services.queue_service import QueueService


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


def create_job():
    db = SessionLocal()

    try:
        job = Job(
            id=uuid4(),
            name="dlq-backpressure-test",
            status="failed",
            priority=0,
            payload={},
            scheduled_at=None,
            attempts=3,
            max_attempts=3,
        )

        db.add(job)
        db.commit()
        db.refresh(job)

        return job.id

    finally:
        db.close()


def test_dlq_replay_rejects_when_pending_queue_is_full():
    job_id = create_job()

    QueueService.enqueue_dead_letter_job(
        job_id
    )

    # Fill the pending queue.
    for _ in range(settings.max_queue_size):

        QueueService.enqueue_job(
            uuid4()
        )

    assert (
        QueueService.queue_length()
        == settings.max_queue_size
    )

    # Replay must fail because the queue is full.
    result = QueueService.replay_dead_letter_job(
        job_id
    )

    assert result is False

    # Job must remain in DLQ.
    assert (
        job_id.__str__()
        in QueueService.get_dead_letter_jobs()
    )

    # Pending queue must remain at capacity.
    assert (
        QueueService.queue_length()
        == settings.max_queue_size
    )


def test_dlq_replay_succeeds_after_capacity_is_available():
    job_id = create_job()

    QueueService.enqueue_dead_letter_job(
        job_id
    )

    # Fill queue.
    queued_ids = []

    for _ in range(settings.max_queue_size):

        other_id = uuid4()

        queued_ids.append(other_id)

        QueueService.enqueue_job(
            other_id
        )

    assert (
        QueueService.queue_length()
        == settings.max_queue_size
    )

    # Free one slot.
    QueueService.dequeue_job()

    assert (
        QueueService.queue_length()
        == settings.max_queue_size - 1
    )

    # Replay should now succeed.
    result = QueueService.replay_dead_letter_job(
        job_id
    )

    assert result is True

    assert (
        QueueService.queue_length()
        == settings.max_queue_size
    )

    assert (
        str(job_id)
        not in QueueService.get_dead_letter_jobs()
    )