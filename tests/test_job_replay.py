from uuid import uuid4

from fastapi.testclient import TestClient

from backend.app.core.redis import redis_client
from backend.app.db.session import SessionLocal
from backend.app.main import app
from backend.app.models.job import Job
from backend.app.services.queue_service import QueueService


client = TestClient(app)


def test_replay_nonexistent_job():
    job_id = uuid4()

    response = client.post(
        f"/api/v1/jobs/{job_id}/replay"
    )

    assert response.status_code == 404


def test_replay_requires_failed_status():
    job = Job(
        name="test-replay-pending",
        priority=0,
        payload={"test": True},
        status="pending",
        attempts=0,
        max_attempts=3,
    )

    db = SessionLocal()

    try:
        db.add(job)
        db.commit()
        db.refresh(job)

        response = client.post(
            f"/api/v1/jobs/{job.id}/replay"
        )

        assert response.status_code == 409

    finally:
        db.rollback()

        if job.id:
            existing_job = db.get(Job, job.id)

            if existing_job:
                db.delete(existing_job)
                db.commit()

        db.close()


def test_replay_failed_job():
    job = Job(
        name="test-replay-failed",
        priority=0,
        payload={"test": True},
        status="failed",
        attempts=3,
        max_attempts=3,
        last_error="simulated failure",
    )

    db = SessionLocal()

    try:
        db.add(job)
        db.commit()
        db.refresh(job)

        QueueService.enqueue_dead_letter_job(job.id)

        response = client.post(
            f"/api/v1/jobs/{job.id}/replay"
        )

        assert response.status_code == 200

        data = response.json()

        assert data["id"] == str(job.id)
        assert data["status"] == "pending"
        assert data["attempts"] == 0
        assert data["last_error"] is None
        assert data["failed_at"] is None
        assert data["worker_id"] is None
        assert data["lease_expires_at"] is None
        assert data["last_heartbeat"] is None

        assert (
            str(job.id)
            not in QueueService.get_dead_letter_jobs()
        )

        queued_jobs = redis_client.lrange(
            QueueService.QUEUE_NAME,
            0,
            -1,
        )

        assert str(job.id) in queued_jobs

    finally:
        QueueService.clear_queue()
        QueueService.clear_dead_letter_queue()

        db.rollback()

        existing_job = db.get(Job, job.id)

        if existing_job:
            db.delete(existing_job)
            db.commit()

        db.close()