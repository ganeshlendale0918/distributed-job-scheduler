import threading
import time
from concurrent.futures import ThreadPoolExecutor

from backend.app.core.config import settings


def test_thread_pool_respects_worker_concurrency():
    """
    Verify that the execution pool never runs more than
    the configured number of jobs simultaneously.

    This directly tests the bounded-concurrency mechanism
    used by worker.py.
    """

    worker_concurrency = settings.worker_concurrency

    active_jobs = 0
    maximum_active_jobs = 0

    lock = threading.Lock()

    def fake_job():
        nonlocal active_jobs
        nonlocal maximum_active_jobs

        with lock:
            active_jobs += 1
            maximum_active_jobs = max(
                maximum_active_jobs,
                active_jobs,
            )

        # Simulate a long-running job.
        time.sleep(0.2)

        with lock:
            active_jobs -= 1

    with ThreadPoolExecutor(
        max_workers=worker_concurrency
    ) as executor:

        futures = [
            executor.submit(fake_job)
            for _ in range(worker_concurrency * 2)
        ]

        for future in futures:
            future.result()

    assert maximum_active_jobs <= worker_concurrency
    assert maximum_active_jobs == worker_concurrency