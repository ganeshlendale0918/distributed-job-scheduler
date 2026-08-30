from uuid import uuid4

from backend.app.services.queue_service import QueueService
from backend.app.core.redis import redis_client


def setup_function():
    """
    Clean Redis queue state before every test.
    """
    QueueService.clear_queue()
    QueueService.clear_dead_letter_queue()


def teardown_function():
    """
    Clean Redis queue state after every test.
    """
    QueueService.clear_queue()
    QueueService.clear_dead_letter_queue()


def test_enqueue_job_successfully():
    job_id = uuid4()

    result = QueueService.enqueue_job(job_id)

    assert result is True

    queued_key = QueueService._queued_key(job_id)

    assert redis_client.exists(queued_key) == 1

    queued_jobs = redis_client.lrange(
        QueueService.QUEUE_NAME,
        0,
        -1,
    )

    assert str(job_id) in queued_jobs


def test_enqueue_job_is_idempotent():
    job_id = uuid4()

    first_result = QueueService.enqueue_job(job_id)
    second_result = QueueService.enqueue_job(job_id)

    assert first_result is True
    assert second_result is False

    queued_jobs = redis_client.lrange(
        QueueService.QUEUE_NAME,
        0,
        -1,
    )

    assert queued_jobs.count(str(job_id)) == 1


def test_dequeue_removes_job_and_marker():
    job_id = uuid4()

    QueueService.enqueue_job(job_id)

    result = QueueService.dequeue_job()

    assert result == job_id

    queued_key = QueueService._queued_key(job_id)

    assert redis_client.exists(queued_key) == 0

    assert QueueService.queue_length() == 0


def test_dequeue_empty_queue_returns_none():
    result = QueueService.dequeue_job()

    assert result is None


def test_job_can_be_requeued_after_dequeue():
    job_id = uuid4()

    first_result = QueueService.enqueue_job(job_id)

    assert first_result is True

    dequeued_job = QueueService.dequeue_job()

    assert dequeued_job == job_id

    second_result = QueueService.enqueue_job(job_id)

    assert second_result is True

    assert QueueService.queue_length() == 1


def test_dequeue_removes_marker_atomically():
    job_id = uuid4()

    queued_key = QueueService._queued_key(job_id)

    QueueService.enqueue_job(job_id)

    assert redis_client.exists(queued_key) == 1

    dequeued_job = QueueService.dequeue_job()

    assert dequeued_job == job_id

    assert redis_client.exists(queued_key) == 0

    assert QueueService.queue_length() == 0


def test_enqueue_dead_letter_job():
    job_id = uuid4()

    result = QueueService.enqueue_dead_letter_job(job_id)

    assert result is True

    jobs = QueueService.get_dead_letter_jobs()

    assert str(job_id) in jobs


def test_enqueue_dead_letter_job_is_idempotent():
    job_id = uuid4()

    first_result = QueueService.enqueue_dead_letter_job(job_id)
    second_result = QueueService.enqueue_dead_letter_job(job_id)

    assert first_result is True
    assert second_result is False

    jobs = QueueService.get_dead_letter_jobs()

    assert jobs.count(str(job_id)) == 1


def test_multiple_dead_letter_jobs():
    job_id_1 = uuid4()
    job_id_2 = uuid4()

    QueueService.enqueue_dead_letter_job(job_id_1)
    QueueService.enqueue_dead_letter_job(job_id_2)

    jobs = QueueService.get_dead_letter_jobs()

    assert str(job_id_1) in jobs
    assert str(job_id_2) in jobs
    assert len(jobs) == 2


def test_replay_dead_letter_job():
    job_id = uuid4()

    QueueService.enqueue_dead_letter_job(job_id)

    assert str(job_id) in QueueService.get_dead_letter_jobs()

    result = QueueService.replay_dead_letter_job(job_id)

    assert result is True

    assert str(job_id) not in QueueService.get_dead_letter_jobs()

    queued_jobs = redis_client.lrange(
        QueueService.QUEUE_NAME,
        0,
        -1,
    )

    assert str(job_id) in queued_jobs


def test_replay_nonexistent_dead_letter_job():
    job_id = uuid4()

    result = QueueService.replay_dead_letter_job(job_id)

    assert result is False

    assert QueueService.queue_length() == 0


def test_replay_dead_letter_job_is_not_duplicated():
    job_id = uuid4()

    QueueService.enqueue_dead_letter_job(job_id)

    first_result = QueueService.replay_dead_letter_job(job_id)
    second_result = QueueService.replay_dead_letter_job(job_id)

    assert first_result is True
    assert second_result is False

    queued_jobs = redis_client.lrange(
        QueueService.QUEUE_NAME,
        0,
        -1,
    )

    assert queued_jobs.count(str(job_id)) == 1


def test_enqueue_job_respects_queue_capacity():
    """
    Verify that Redis never allows the pending queue to
    exceed settings.max_queue_size.
    """

    from backend.app.core.config import settings

    job_ids = [
        uuid4()
        for _ in range(settings.max_queue_size + 1)
    ]

    successful_enqueues = 0

    for job_id in job_ids:

        result = QueueService.enqueue_job(
            job_id
        )

        if result:
            successful_enqueues += 1

    # Exactly max_queue_size jobs should be accepted.
    assert (
        successful_enqueues
        == settings.max_queue_size
    )

    # Redis queue must never exceed its configured limit.
    assert (
        QueueService.queue_length()
        == settings.max_queue_size
    )


def test_enqueue_job_rejected_when_queue_is_full():
    """
    Verify that a job rejected because of queue capacity
    is not inserted into Redis and is not given a queued
    marker.
    """

    from backend.app.core.config import settings

    # Fill the queue completely.
    queued_job_ids = [
        uuid4()
        for _ in range(settings.max_queue_size)
    ]

    for job_id in queued_job_ids:

        assert (
            QueueService.enqueue_job(job_id)
            is True
        )

    assert (
        QueueService.queue_length()
        == settings.max_queue_size
    )

    # Try to enqueue one additional job.
    rejected_job_id = uuid4()

    result = QueueService.enqueue_job(
        rejected_job_id
    )

    # Queue is full, so enqueue must fail.
    assert result is False

    # Queue size must remain unchanged.
    assert (
        QueueService.queue_length()
        == settings.max_queue_size
    )

    # The rejected job must NOT have a queued marker.
    queued_key = QueueService._queued_key(
        rejected_job_id
    )

    assert redis_client.exists(
        queued_key
    ) == 0

    # The rejected job must NOT be present in Redis.
    queued_jobs = redis_client.lrange(
        QueueService.QUEUE_NAME,
        0,
        -1,
    )

    assert (
        str(rejected_job_id)
        not in queued_jobs
    )