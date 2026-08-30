from datetime import datetime, timezone
from uuid import uuid4

from backend.app.core.config import settings
from backend.app.db.session import SessionLocal
from backend.app.models.job import Job
from backend.app.services.queue_service import QueueService
from backend.app.services.scheduler_service import SchedulerService
from backend.app.workers.worker import process_one_job


def test_scheduler_stops_when_redis_queue_is_full():
    """
    Scheduler must respect Redis backpressure.

    When Redis reaches max_queue_size:

    - jobs must remain pending in PostgreSQL
    - scheduler must stop dispatching for the cycle
    - no jobs should be lost
    """

    db = SessionLocal()

    # ------------------------------------------------------
    # Ensure isolated Redis state
    # ------------------------------------------------------

    QueueService.clear_queue()
    QueueService.clear_dead_letter_queue()

    created_job_ids = []

    try:
        # --------------------------------------------------
        # Step 1: Create more ready jobs than Redis can hold
        # --------------------------------------------------

        job_count = settings.max_queue_size + 2

        for index in range(job_count):

            job = Job(
                id=uuid4(),
                name=f"backpressure-test-{index}",
                status="pending",
                priority=0,
                payload={
                    "message": "backpressure test"
                },
                scheduled_at=None,
                attempts=0,
                max_attempts=3,
            )

            db.add(job)

            created_job_ids.append(job.id)

        db.commit()

        # --------------------------------------------------
        # Step 2: Verify jobs are pending
        # --------------------------------------------------

        for job_id in created_job_ids:

            job = db.get(
                Job,
                job_id,
            )

            assert job is not None
            assert job.status == "pending"

        # --------------------------------------------------
        # Step 3: Scheduler attempts dispatch
        # --------------------------------------------------

        dispatched = SchedulerService.dispatch_ready_jobs(
            db,
            limit=job_count,
        )

        # --------------------------------------------------
        # Step 4: Scheduler cannot exceed Redis capacity
        # --------------------------------------------------

        assert (
            QueueService.queue_length()
            <= settings.max_queue_size
        )

        assert (
            dispatched
            <= settings.max_queue_size
        )

        # --------------------------------------------------
        # Step 5: Verify undispatched jobs remain pending
        # --------------------------------------------------

        db.expire_all()

        pending_count = 0

        for job_id in created_job_ids:

            job = db.get(
                Job,
                job_id,
            )

            assert job is not None

            if job.status == "pending":
                pending_count += 1

        assert pending_count >= 2

    finally:

        # --------------------------------------------------
        # Cleanup Redis
        # --------------------------------------------------

        QueueService.clear_queue()
        QueueService.clear_dead_letter_queue()

        # --------------------------------------------------
        # Cleanup PostgreSQL
        # --------------------------------------------------

        for job_id in created_job_ids:

            job = db.get(
                Job,
                job_id,
            )

            if job is not None:
                db.delete(job)

        db.commit()
        db.close()


def test_scheduler_dispatches_pending_job_after_queue_capacity_is_freed():
    """
    Verify that a job left pending because Redis was full
    can be dispatched during a later scheduler cycle after
    a worker frees queue capacity.
    """

    db = SessionLocal()

    # ------------------------------------------------------
    # Ensure isolated Redis state
    # ------------------------------------------------------

    QueueService.clear_queue()
    QueueService.clear_dead_letter_queue()

    created_job_ids = []

    try:
        # --------------------------------------------------
        # Step 1: Create jobs that are ready to execute.
        # --------------------------------------------------

        job_count = settings.max_queue_size + 1

        for index in range(job_count):

            job = Job(
                id=uuid4(),
                name=f"backpressure-recovery-{index}",
                status="pending",
                priority=0,
                payload={
                    "message": "backpressure recovery test"
                },
                scheduled_at=None,
                attempts=0,
                max_attempts=3,
            )

            db.add(job)

            created_job_ids.append(job.id)

        db.commit()

        # --------------------------------------------------
        # Step 2: Fill Redis to capacity.
        # --------------------------------------------------

        dispatched = SchedulerService.dispatch_ready_jobs(
            db,
            limit=job_count,
        )

        assert (
            dispatched
            == settings.max_queue_size
        )

        assert (
            QueueService.queue_length()
            == settings.max_queue_size
        )

        # --------------------------------------------------
        # Step 3: Confirm at least one job remains pending.
        # --------------------------------------------------

        db.expire_all()

        pending_before = [
            job_id
            for job_id in created_job_ids
            if (
                db.get(Job, job_id) is not None
                and db.get(Job, job_id).status
                == "pending"
            )
        ]

        assert len(pending_before) >= 1

        # --------------------------------------------------
        # Step 4: Worker consumes one queued job.
        # --------------------------------------------------

        worker_id = "backpressure-recovery-worker"

        from unittest.mock import patch

        with patch(
            "backend.app.workers.worker.execute_job",
            return_value="backpressure-success",
        ):

            result = process_one_job(
                worker_id
            )

        assert result is True

        # --------------------------------------------------
        # Step 5: One Redis queue slot is now available.
        # --------------------------------------------------

        assert (
            QueueService.queue_length()
            == settings.max_queue_size - 1
        )

        # --------------------------------------------------
        # Step 6: Scheduler runs again.
        # --------------------------------------------------

        dispatched_again = (
            SchedulerService.dispatch_ready_jobs(
                db,
                limit=job_count,
            )
        )

        # --------------------------------------------------
        # Step 7: Previously pending job is dispatched.
        # --------------------------------------------------

        assert dispatched_again >= 1

        # --------------------------------------------------
        # Step 8: Queue should be back at capacity.
        # --------------------------------------------------

        assert (
            QueueService.queue_length()
            == settings.max_queue_size
        )

    finally:

        # --------------------------------------------------
        # Cleanup Redis
        # --------------------------------------------------

        QueueService.clear_queue()
        QueueService.clear_dead_letter_queue()

        # --------------------------------------------------
        # Cleanup PostgreSQL
        # --------------------------------------------------

        for job_id in created_job_ids:

            job = db.get(
                Job,
                job_id,
            )

            if job is not None:
                db.delete(job)

        db.commit()
        db.close()