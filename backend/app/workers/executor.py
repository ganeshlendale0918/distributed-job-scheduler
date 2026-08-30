import time

from backend.app.models.job import Job


def execute_job(job: Job) -> dict:
    """
    Execute a single job.

    Supported test payloads:

    {
        "should_fail": true
    }

    Forces an intentional failure.

    {
        "duration": 60
    }

    Simulates a long-running job.
    """

    print(
        f"Executing job: {job.id} - {job.name}"
    )

    # --------------------------------------------------
    # Intentional failure
    # --------------------------------------------------

    if job.payload.get("should_fail"):
        raise RuntimeError(
            "Job intentionally failed for DLQ testing"
        )

    # --------------------------------------------------
    # Configurable execution duration
    # --------------------------------------------------

    duration = job.payload.get("duration", 2)

    try:
        duration = float(duration)
    except (TypeError, ValueError):
        duration = 2

    if duration < 0:
        duration = 0

    print(
        f"Job {job.id} executing for "
        f"{duration} seconds"
    )

    time.sleep(duration)

    print(
        f"Job completed: {job.id}"
    )

    return {
        "job_id": str(job.id),
        "status": "completed",
        "job_name": job.name,
    }