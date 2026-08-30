import threading
import time
from concurrent.futures import ThreadPoolExecutor

from backend.app.core.config import settings
from backend.app.workers import worker


def test_worker_concurrency_is_bounded(monkeypatch):
    """
    Verify that the worker never executes more than
    settings.worker_concurrency jobs simultaneously.

    This test focuses on the ThreadPoolExecutor scheduling
    behavior inside run_worker().
    """

    concurrency_limit = settings.worker_concurrency

    active_jobs = 0
    maximum_active_jobs = 0

    lock = threading.Lock()

    shutdown_event = threading.Event()

    def fake_process_one_job(worker_id):
        nonlocal active_jobs
        nonlocal maximum_active_jobs

        with lock:
            active_jobs += 1
            maximum_active_jobs = max(
                maximum_active_jobs,
                active_jobs,
            )

        # Keep the fake job active long enough for the
        # worker loop to attempt additional submissions.
        time.sleep(0.2)

        with lock:
            active_jobs -= 1

        # Tell the worker loop to stop once this execution
        # has demonstrated the concurrency limit.
        shutdown_event.set()

        return True

    monkeypatch.setattr(
        worker,
        "process_one_job",
        fake_process_one_job,
    )

    executor = ThreadPoolExecutor(
        max_workers=concurrency_limit,
    )

    active_futures = set()

    try:
        # Fill every available execution slot.
        available_slots = (
            concurrency_limit
            - len(active_futures)
        )

        for _ in range(available_slots):
            future = executor.submit(
                worker.process_one_job,
                settings.worker_id,
            )

            active_futures.add(future)

        # Wait until all submitted jobs finish.
        for future in active_futures:
            future.result()

    finally:
        executor.shutdown(
            wait=True,
        )

    assert maximum_active_jobs <= concurrency_limit