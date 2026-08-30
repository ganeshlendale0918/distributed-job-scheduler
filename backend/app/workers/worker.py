import os
import signal
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from uuid import UUID

from backend.app.core.config import settings
from backend.app.db.session import SessionLocal
from backend.app.services.job_service import (
    claim_job_by_id,
    heartbeat_job,
    complete_job,
)
from backend.app.services.redis_service import RedisService
from backend.app.services.queue_service import QueueService
from backend.app.services.retry_service import RetryService
from backend.app.services.metrics_service import MetricsService
from backend.app.workers.executor import execute_job


POLL_INTERVAL_SECONDS = settings.worker_poll_interval_seconds

WORKER_HEARTBEAT_TTL_SECONDS = (
    settings.job_lease_duration_seconds
)


# ==========================================================
# WORKER HEARTBEAT
# ==========================================================

def send_worker_heartbeat(worker_id: str) -> None:
    """
    Register this worker as alive in Redis.

    The heartbeat key uses a TTL. If the worker stops
    sending heartbeats, Redis automatically removes it.
    """

    RedisService.worker_heartbeat(
        worker_id,
        ttl=WORKER_HEARTBEAT_TTL_SECONDS,
    )

    print(
        f"Worker heartbeat renewed: {worker_id}"
    )


def worker_heartbeat_loop(
    worker_id: str,
    stop_event: threading.Event,
) -> None:
    """
    Continuously refresh the worker's Redis heartbeat.
    """

    interval = settings.job_heartbeat_interval_seconds

    while not stop_event.wait(interval):

        try:

            send_worker_heartbeat(
                worker_id
            )

        except Exception as exc:

            print(
                f"Worker heartbeat error for "
                f"{worker_id}: {exc}"
            )


# ==========================================================
# JOB HEARTBEAT / LEASE RENEWAL
# ==========================================================

def heartbeat_loop(
    job_id: UUID,
    worker_id: str,
    stop_event: threading.Event,
) -> None:
    """
    Continuously renew the job lease while it is executing.
    """

    interval = settings.job_heartbeat_interval_seconds

    while not stop_event.wait(interval):

        db = SessionLocal()

        try:

            renewed = heartbeat_job(
                db,
                job_id,
                worker_id,
            )

            if renewed:

                print(
                    f"Job heartbeat renewed: {job_id}"
                )

            else:

                print(
                    f"Job heartbeat stopped: "
                    f"{job_id} is no longer owned "
                    f"by {worker_id}"
                )

                break

        except Exception as exc:

            print(
                f"Heartbeat error for job "
                f"{job_id}: {exc}"
            )

        finally:

            db.close()


# ==========================================================
# PROCESS ONE JOB
# ==========================================================

def process_one_job(worker_id: str) -> bool:
    """
    Consume one job ID from Redis, claim it in PostgreSQL,
    and execute it.

    Redis determines which job should be attempted.

    PostgreSQL remains the source of truth and decides
    whether this worker can actually claim the job.

    Failed jobs are retried using exponential backoff.

    Jobs that exceed max_attempts are moved to the DLQ.

    Redis-backed metrics are updated for:
    - running jobs
    - completed jobs
    - retried jobs
    - permanently failed jobs

    This function processes exactly ONE job.

    Bounded concurrency is controlled by run_worker().
    """

    # ------------------------------------------------------
    # Step 1: Get a job ID from Redis
    # ------------------------------------------------------

    job_id = QueueService.dequeue_job()

    if job_id is None:

        return False

    print(
        f"Worker dequeued job: {job_id}"
    )

    db = SessionLocal()

    try:

        # --------------------------------------------------
        # Step 2: Atomically claim the job in PostgreSQL
        # --------------------------------------------------

        job = claim_job_by_id(
            db,
            job_id,
            worker_id,
        )

        if job is None:

            print(
                f"Job {job_id} could not be claimed. "
                f"It may have been cancelled, completed, "
                f"or already claimed."
            )

            return False

        print(
            f"Worker claimed job: "
            f"{job.id} ({job.name})"
        )

        # --------------------------------------------------
        # Step 2A: Register running-job metric
        # --------------------------------------------------

        metrics_running = False

        try:

            MetricsService.job_started()

            metrics_running = True

        except Exception as exc:

            print(
                f"Metrics error while starting job "
                f"{job.id}: {exc}"
            )

        # --------------------------------------------------
        # Step 3: Start job heartbeat
        # --------------------------------------------------

        job_stop_event = threading.Event()

        job_heartbeat_thread = threading.Thread(
            target=heartbeat_loop,
            args=(
                job.id,
                worker_id,
                job_stop_event,
            ),
            daemon=True,
        )

        job_heartbeat_thread.start()

        try:

            # --------------------------------------------------
            # Step 4: Execute job
            # --------------------------------------------------

            result = execute_job(job)

            # --------------------------------------------------
            # Step 5: Mark completed
            # --------------------------------------------------
            #
            # PostgreSQL protects the transition:
            #
            # RUNNING + correct worker
            #              ↓
            #          COMPLETED
            #
            # Already COMPLETED:
            #              ↓
            #          return True
            #
            # Wrong worker / invalid state:
            #              ↓
            #          return False
            #
            # --------------------------------------------------

            completed = complete_job(
                db,
                job.id,
                worker_id,
            )

            if completed:

                # ----------------------------------------------
                # Record successful completion
                # ----------------------------------------------

                try:

                    MetricsService.increment_completed()

                except Exception as exc:

                    print(
                        f"Metrics error while recording "
                        f"completion for job {job.id}: {exc}"
                    )

                finally:

                    if metrics_running:

                        try:

                            MetricsService.job_finished()

                        except Exception as exc:

                            print(
                                f"Metrics error while finishing "
                                f"job {job.id}: {exc}"
                            )

                        metrics_running = False

                print(
                    f"Worker completed job: "
                    f"{job.id} "
                    f"result={result}"
                )

                return True

            # --------------------------------------------------
            # Completion was rejected.
            #
            # This can happen when:
            #
            # - another worker recovered the job
            # - the lease expired
            # - another worker completed the job
            # - ownership changed
            #
            # This is NOT counted as a permanent failure.
            # --------------------------------------------------

            print(
                f"Job completion rejected: "
                f"{job.id} "
                f"is no longer owned by {worker_id}"
            )

            if metrics_running:

                try:

                    MetricsService.job_finished()

                except Exception as exc:

                    print(
                        f"Metrics error while finishing "
                        f"rejected job {job.id}: {exc}"
                    )

                metrics_running = False

            return False

        except Exception as exc:

            # --------------------------------------------------
            # Step 6: Handle execution failure
            # --------------------------------------------------

            db.rollback()

            error_message = str(exc)

            job.last_error = error_message

            # --------------------------------------------------
            # Step 6A: Retry with exponential backoff
            # --------------------------------------------------

            if job.attempts < job.max_attempts:

                retry_delay = (
                    RetryService.calculate_backoff(
                        job.attempts
                    )
                )

                retry_at = (
                    datetime.now(timezone.utc)
                    + timedelta(
                        seconds=retry_delay
                    )
                )

                job.status = "pending"

                job.scheduled_at = retry_at

                job.worker_id = None
                job.lease_expires_at = None
                job.last_heartbeat = None

                db.commit()

                # ----------------------------------------------
                # Record retry
                # ----------------------------------------------

                try:

                    MetricsService.increment_retried()

                except Exception as metrics_exc:

                    print(
                        f"Metrics error while retrying "
                        f"job {job.id}: {metrics_exc}"
                    )

                finally:

                    if metrics_running:

                        try:

                            MetricsService.job_finished()

                        except Exception as metrics_exc:

                            print(
                                f"Metrics error while finishing "
                                f"retried job {job.id}: "
                                f"{metrics_exc}"
                            )

                        metrics_running = False

                print(
                    f"Job failed: {job.id}. "
                    f"Retry scheduled in "
                    f"{retry_delay} seconds "
                    f"at {retry_at.isoformat()} "
                    f"({job.attempts}/{job.max_attempts}) "
                    f"error={error_message}"
                )

            # --------------------------------------------------
            # Step 6B: Maximum attempts reached → DLQ
            # --------------------------------------------------

            else:

                job.status = "failed"

                job.failed_at = datetime.now(
                    timezone.utc
                )

                job.worker_id = None
                job.lease_expires_at = None
                job.last_heartbeat = None

                db.commit()

                QueueService.enqueue_dead_letter_job(
                    job.id
                )

                # ----------------------------------------------
                # Record permanent failure
                # ----------------------------------------------

                try:

                    MetricsService.increment_failed()

                except Exception as metrics_exc:

                    print(
                        f"Metrics error while failing "
                        f"job {job.id}: {metrics_exc}"
                    )

                finally:

                    if metrics_running:

                        try:

                            MetricsService.job_finished()

                        except Exception as metrics_exc:

                            print(
                                f"Metrics error while finishing "
                                f"failed job {job.id}: "
                                f"{metrics_exc}"
                            )

                        metrics_running = False

                print(
                    f"Job permanently failed and moved "
                    f"to DLQ: {job.id}. "
                    f"Maximum attempts reached. "
                    f"error={error_message}"
                )

            return False

        finally:

            # --------------------------------------------------
            # Stop job heartbeat
            # --------------------------------------------------

            job_stop_event.set()

            job_heartbeat_thread.join(
                timeout=2
            )

    finally:

        db.close()


# ==========================================================
# MAIN WORKER
# ==========================================================

def run_worker() -> None:
    """
    Continuously consume jobs from Redis.

    Bounded concurrency:

    - At most settings.worker_concurrency jobs execute
      simultaneously in this worker process.
    - Jobs are only dequeued when an execution slot exists.
    - Redis remains the waiting queue.
    - ThreadPoolExecutor does not receive more tasks than
      the configured concurrency limit.

    Graceful shutdown:

    - SIGINT / SIGTERM requests shutdown.
    - No new jobs are accepted after shutdown.
    - Existing jobs are allowed to finish.
    - Worker heartbeat remains alive while active jobs finish.
    - Worker deregisters only after active work finishes.
    """

    worker_id = settings.worker_id

    print(
        "Starting Distributed Job Worker..."
    )

    print(
        f"Worker ID: {worker_id}"
    )

    print(
        f"Worker PID: {os.getpid()}"
    )

    print(
        f"Polling interval: "
        f"{POLL_INTERVAL_SECONDS} seconds"
    )

    print(
        f"Heartbeat interval: "
        f"{settings.job_heartbeat_interval_seconds} seconds"
    )

    print(
        f"Lease duration: "
        f"{settings.job_lease_duration_seconds} seconds"
    )

    print(
        f"Worker concurrency: "
        f"{settings.worker_concurrency}"
    )

    # ------------------------------------------------------
    # Shutdown event
    # ------------------------------------------------------

    shutdown_event = threading.Event()

    def handle_shutdown(
        signum,
        frame,
    ):
        """
        Request graceful shutdown.

        We do not raise KeyboardInterrupt because
        currently executing jobs should be allowed
        to finish normally.
        """

        if shutdown_event.is_set():

            return

        print(
            "\nShutdown requested."
        )

        print(
            "Worker will stop accepting new jobs."
        )

        shutdown_event.set()

    # ------------------------------------------------------
    # Register signal handlers
    # ------------------------------------------------------

    signal.signal(
        signal.SIGINT,
        handle_shutdown,
    )

    if hasattr(signal, "SIGTERM"):

        signal.signal(
            signal.SIGTERM,
            handle_shutdown,
        )

    # ------------------------------------------------------
    # Register worker heartbeat
    # ------------------------------------------------------

    try:

        send_worker_heartbeat(
            worker_id
        )

    except Exception as exc:

        print(
            f"Initial worker heartbeat failed: {exc}"
        )

    # ------------------------------------------------------
    # Worker heartbeat thread
    # ------------------------------------------------------

    heartbeat_thread = threading.Thread(
        target=worker_heartbeat_loop,
        args=(
            worker_id,
            shutdown_event,
        ),
        daemon=True,
    )

    heartbeat_thread.start()

    # ------------------------------------------------------
    # Bounded execution pool
    # ------------------------------------------------------

    executor = ThreadPoolExecutor(
        max_workers=settings.worker_concurrency,
        thread_name_prefix="job-worker",
    )

    # ------------------------------------------------------
    # Track active futures
    # ------------------------------------------------------

    active_futures: set = set()

    try:

        # --------------------------------------------------
        # Main worker loop
        # --------------------------------------------------

        while not shutdown_event.is_set():

            # ----------------------------------------------
            # Remove completed futures
            # ----------------------------------------------

            completed_futures = {
                future
                for future in active_futures
                if future.done()
            }

            for future in completed_futures:

                active_futures.remove(
                    future
                )

                try:

                    future.result()

                except Exception as exc:

                    print(
                        f"Job processing thread error: "
                        f"{exc}"
                    )

            # ----------------------------------------------
            # Calculate available execution slots
            # ----------------------------------------------

            available_slots = (
                settings.worker_concurrency
                - len(active_futures)
            )

            # ----------------------------------------------
            # Fill available execution slots
            # ----------------------------------------------

            for _ in range(available_slots):

                if shutdown_event.is_set():

                    break

                future = executor.submit(
                    process_one_job,
                    worker_id,
                )

                active_futures.add(
                    future
                )

            # ----------------------------------------------
            # Wait before checking Redis again
            # ----------------------------------------------

            shutdown_event.wait(
                POLL_INTERVAL_SECONDS
            )

        # --------------------------------------------------
        # Graceful shutdown
        # --------------------------------------------------

        print(
            "Worker shutdown requested."
        )

        print(
            "No new jobs will be processed."
        )

        print(
            f"Waiting for "
            f"{len(active_futures)} active job(s) "
            f"to finish..."
        )

        # --------------------------------------------------
        # Wait for active jobs
        # --------------------------------------------------

        for future in active_futures:

            try:

                future.result()

            except Exception as exc:

                print(
                    f"Active job processing error "
                    f"during shutdown: {exc}"
                )

    finally:

        # --------------------------------------------------
        # Shutdown executor
        # --------------------------------------------------

        executor.shutdown(
            wait=True
        )

        # --------------------------------------------------
        # Stop worker heartbeat
        # --------------------------------------------------

        heartbeat_thread.join(
            timeout=2
        )

        # --------------------------------------------------
        # Deregister worker
        # --------------------------------------------------

        try:

            RedisService.remove_worker(
                worker_id
            )

            print(
                f"Worker deregistered: "
                f"{worker_id}"
            )

        except Exception as exc:

            print(
                f"Worker deregistration error: "
                f"{exc}"
            )

        print(
            "Worker shutdown complete."
        )


# ==========================================================
# ENTRY POINT
# ==========================================================

if __name__ == "__main__":
    run_worker()