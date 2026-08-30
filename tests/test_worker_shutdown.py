import threading
from unittest.mock import patch
from uuid import uuid4

from backend.app.db.session import SessionLocal
from backend.app.models.job import Job
from backend.app.services.queue_service import QueueService
from backend.app.workers.worker import run_worker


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


def test_worker_graceful_shutdown_allows_active_jobs_to_finish():

    worker_id = "shutdown-test-worker"

    # --------------------------------------------------
    # Create test job
    # --------------------------------------------------

    job = Job(
        id=uuid4(),
        name="graceful-shutdown-test",
        status="pending",
        priority=0,
        payload={},
        scheduled_at=None,
        attempts=0,
        max_attempts=3,
    )

    db = SessionLocal()

    try:
        db.add(job)
        db.commit()
        db.refresh(job)

        job_id = job.id

    finally:
        db.close()

    # --------------------------------------------------
    # Put job into Redis
    # --------------------------------------------------

    assert QueueService.enqueue_job(job_id) is True

    # --------------------------------------------------
    # Synchronization
    # --------------------------------------------------

    job_started = threading.Event()
    allow_job_to_finish = threading.Event()

    # We will capture the SIGTERM handler installed by
    # run_worker().
    signal_handlers = {}

    # --------------------------------------------------
    # Fake executor
    # --------------------------------------------------

    def fake_execute_job(job):

        job_started.set()

        # Keep the job running while shutdown is requested.
        assert allow_job_to_finish.wait(
            timeout=10
        )

        return "shutdown-test-success"

    # --------------------------------------------------
    # Capture signal handlers registered by run_worker
    # --------------------------------------------------

    def fake_signal(signum, handler):

        signal_handlers[signum] = handler

    # --------------------------------------------------
    # Run worker in background thread
    # --------------------------------------------------

    def run_test_worker():
        run_worker()

    with patch(
        "backend.app.workers.worker.settings.worker_id",
        worker_id,
    ), patch(
        "backend.app.workers.worker.execute_job",
        side_effect=fake_execute_job,
    ), patch(
        "backend.app.workers.worker.signal.signal",
        side_effect=fake_signal,
    ):

        worker_thread = threading.Thread(
            target=run_test_worker,
            daemon=True,
        )

        worker_thread.start()

        # --------------------------------------------------
        # Wait until job is actually executing
        # --------------------------------------------------

        assert job_started.wait(
            timeout=10
        ), (
            "Worker did not start the active job."
        )

        # --------------------------------------------------
        # Verify SIGTERM handler was registered
        # --------------------------------------------------

        import signal

        assert signal.SIGTERM in signal_handlers

        shutdown_handler = signal_handlers[
            signal.SIGTERM
        ]

        # --------------------------------------------------
        # Request graceful shutdown
        # --------------------------------------------------

        shutdown_handler(
            signal.SIGTERM,
            None,
        )

        # --------------------------------------------------
        # Shutdown must NOT kill the active job.
        #
        # The active job should still be allowed to finish.
        # --------------------------------------------------

        allow_job_to_finish.set()

        # --------------------------------------------------
        # Wait for worker to finish graceful shutdown
        # --------------------------------------------------

        worker_thread.join(
            timeout=15
        )

        assert not worker_thread.is_alive(), (
            "Worker did not shut down gracefully."
        )

    # --------------------------------------------------
    # Verify job completed successfully
    # --------------------------------------------------

    db = SessionLocal()

    try:

        completed_job = db.get(
            Job,
            job_id,
        )

        assert completed_job is not None

        assert completed_job.status == "completed"

        assert completed_job.worker_id is None

    finally:
        db.close()
        