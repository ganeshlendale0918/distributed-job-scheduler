from datetime import datetime, timedelta, timezone
from uuid import uuid4

from backend.app.db.session import SessionLocal
from backend.app.models.job import Job
from backend.app.services.job_service import complete_job


def setup_function():
    db = SessionLocal()

    try:
        db.query(Job).filter(
            Job.name.like("IDEMPOTENCY-AUTOMATED-%")
        ).delete(
            synchronize_session=False
        )
        db.commit()

    finally:
        db.close()


def teardown_function():
    db = SessionLocal()

    try:
        db.query(Job).filter(
            Job.name.like("IDEMPOTENCY-AUTOMATED-%")
        ).delete(
            synchronize_session=False
        )
        db.commit()

    finally:
        db.close()


def create_running_job(
    worker_id="worker-1",
):
    db = SessionLocal()

    try:
        now = datetime.now(timezone.utc)

        job = Job(
            id=uuid4(),
            name="IDEMPOTENCY-AUTOMATED-TEST",
            status="running",
            priority=10,
            payload={"duration": 1},
            scheduled_at=None,
            attempts=1,
            max_attempts=3,
            worker_id=worker_id,
            lease_expires_at=(
                now + timedelta(seconds=30)
            ),
            last_heartbeat=now,
        )

        db.add(job)
        db.commit()
        db.refresh(job)

        job_id = job.id

    finally:
        db.close()

    return job_id


def test_complete_job_successfully():
    job_id = create_running_job()

    db = SessionLocal()

    try:
        result = complete_job(
            db,
            job_id,
            "worker-1",
        )

        assert result is True

        job = db.get(Job, job_id)

        assert job is not None
        assert job.status == "completed"
        assert job.worker_id is None
        assert job.lease_expires_at is None
        assert job.last_heartbeat is None

    finally:
        db.close()


def test_complete_job_is_idempotent():
    job_id = create_running_job()

    db = SessionLocal()

    try:
        # First completion.
        first_result = complete_job(
            db,
            job_id,
            "worker-1",
        )

        assert first_result is True

        job = db.get(Job, job_id)

        assert job is not None

        attempts_after_first_completion = (
            job.attempts
        )

        # Second completion of the same job.
        second_result = complete_job(
            db,
            job_id,
            "worker-1",
        )

        assert second_result is True

        db.refresh(job)

        # Job remains completed.
        assert job.status == "completed"

        # Completion must not increment attempts.
        assert (
            job.attempts
            == attempts_after_first_completion
        )

        # Completion must not restore ownership.
        assert job.worker_id is None

        assert job.lease_expires_at is None

        assert job.last_heartbeat is None

    finally:
        db.close()


def test_complete_job_rejects_wrong_worker():
    job_id = create_running_job(
        worker_id="worker-1"
    )

    db = SessionLocal()

    try:
        result = complete_job(
            db,
            job_id,
            "worker-2",
        )

        assert result is False

        job = db.get(Job, job_id)

        assert job is not None

        # Job must remain owned by worker-1.
        assert job.status == "running"
        assert job.worker_id == "worker-1"

    finally:
        db.close()


def test_complete_job_returns_false_for_missing_job():
    db = SessionLocal()

    try:
        result = complete_job(
            db,
            uuid4(),
            "worker-1",
        )

        assert result is False

    finally:
        db.close()