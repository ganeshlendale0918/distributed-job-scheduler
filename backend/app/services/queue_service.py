from uuid import UUID

from backend.app.core.config import settings
from backend.app.core.redis import redis_client


class QueueService:
    """
    Redis-based job dispatch queue.

    PostgreSQL remains the durable source of truth.

    Redis is used for:
    - dispatching pending jobs
    - tracking queued jobs
    - tracking permanently failed jobs in the DLQ

    Reliability guarantees:
    - UUID validation
    - atomic enqueue
    - atomic deduplication
    - atomic queue-capacity checking
    - atomic dequeue + marker removal
    - atomic DLQ insertion
    - atomic DLQ replay
    - DLQ replay respects queue capacity
    - queue markers are removed after dequeue

    Backpressure:
    - Redis pending queue has a configurable maximum size.
    - Capacity is checked atomically inside Redis.
    - Jobs are never silently discarded.
    - PostgreSQL remains the durable source of truth.
    - Pending jobs can be retried by the scheduler later.
    """

    QUEUE_NAME = "jobs:pending"
    DEAD_LETTER_QUEUE_NAME = "jobs:dead-letter"

    QUEUED_KEY_PREFIX = "job:queued:"
    DLQ_KEY_PREFIX = "job:dead-letter:"

    # ==================================================
    # ATOMIC PENDING QUEUE ENQUEUE
    # ==================================================

    ENQUEUE_SCRIPT = """
    -- --------------------------------------------------
    -- Step 1: Check duplicate queued marker
    -- --------------------------------------------------

    if redis.call("EXISTS", KEYS[2]) == 1 then
        return 0
    end

    -- --------------------------------------------------
    -- Step 2: Check queue capacity
    -- --------------------------------------------------

    local queue_size = redis.call("LLEN", KEYS[1])
    local max_queue_size = tonumber(ARGV[2])

    if queue_size >= max_queue_size then
        return 2
    end

    -- --------------------------------------------------
    -- Step 3: Mark job as queued
    -- --------------------------------------------------

    redis.call("SET", KEYS[2], "1")

    -- --------------------------------------------------
    -- Step 4: Add job to Redis queue
    -- --------------------------------------------------

    redis.call("RPUSH", KEYS[1], ARGV[1])

    return 1
    """

    # ==================================================
    # ATOMIC PENDING QUEUE DEQUEUE
    # ==================================================

    DEQUEUE_SCRIPT = """
    -- --------------------------------------------------
    -- Step 1: Remove oldest job from pending queue
    -- --------------------------------------------------

    local job_id = redis.call("LPOP", KEYS[1])

    -- --------------------------------------------------
    -- Queue is empty
    -- --------------------------------------------------

    if not job_id then
        return nil
    end

    -- --------------------------------------------------
    -- Step 2: Remove queued marker
    --
    -- This happens inside the same Redis Lua script.
    --
    -- Therefore:
    --
    --     LPOP
    --       +
    --     DEL marker
    --
    -- cannot be interrupted between operations.
    -- --------------------------------------------------

    local queued_key =
        ARGV[1] .. job_id

    redis.call("DEL", queued_key)

    return job_id
    """

    # ==================================================
    # ATOMIC DLQ ENQUEUE
    # ==================================================

    DLQ_SCRIPT = """
    -- --------------------------------------------------
    -- Prevent duplicate DLQ entries
    -- --------------------------------------------------

    if redis.call("EXISTS", KEYS[2]) == 1 then
        return 0
    end

    -- --------------------------------------------------
    -- Mark job as being in DLQ
    -- --------------------------------------------------

    redis.call("SET", KEYS[2], "1")

    -- --------------------------------------------------
    -- Add job to DLQ
    -- --------------------------------------------------

    redis.call("RPUSH", KEYS[1], ARGV[1])

    return 1
    """

    # ==================================================
    # ATOMIC DLQ REPLAY
    # ==================================================

    DLQ_REPLAY_SCRIPT = """
    -- --------------------------------------------------
    -- Step 1: Verify job is actually in DLQ
    -- --------------------------------------------------

    if redis.call("EXISTS", KEYS[2]) == 0 then
        return 0
    end

    -- --------------------------------------------------
    -- Step 2: Check whether job is already queued
    -- --------------------------------------------------

    if redis.call("EXISTS", KEYS[3]) == 1 then

        -- Remove the DLQ entry and marker because
        -- the job is already waiting in the pending queue.

        redis.call("LREM", KEYS[1], 0, ARGV[1])
        redis.call("DEL", KEYS[2])

        return 1
    end

    -- --------------------------------------------------
    -- Step 3: Enforce pending queue capacity
    -- --------------------------------------------------

    local queue_size = redis.call("LLEN", KEYS[4])
    local max_queue_size = tonumber(ARGV[2])

    if queue_size >= max_queue_size then

        -- Do NOT remove the job from the DLQ.
        --
        -- The DLQ remains the recovery location
        -- until capacity becomes available.

        return 2
    end

    -- --------------------------------------------------
    -- Step 4: Remove job from DLQ
    -- --------------------------------------------------

    redis.call("LREM", KEYS[1], 0, ARGV[1])
    redis.call("DEL", KEYS[2])

    -- --------------------------------------------------
    -- Step 5: Mark job as queued
    -- --------------------------------------------------

    redis.call("SET", KEYS[3], "1")

    -- --------------------------------------------------
    -- Step 6: Add job to pending queue
    -- --------------------------------------------------

    redis.call("RPUSH", KEYS[4], ARGV[1])

    return 1
    """

    # ==================================================
    # UUID NORMALIZATION
    # ==================================================

    @classmethod
    def _normalize_job_id(cls, job_id) -> UUID:
        """
        Convert a job ID into a UUID.

        Raises:
            ValueError:
                If the supplied ID is missing or invalid.
        """

        if job_id is None:
            raise ValueError(
                "job_id cannot be None"
            )

        if isinstance(job_id, UUID):
            return job_id

        try:
            return UUID(str(job_id))

        except (
            ValueError,
            TypeError,
            AttributeError,
        ) as exc:

            raise ValueError(
                f"Invalid job_id: {job_id!r}"
            ) from exc

    # ==================================================
    # REDIS KEY HELPERS
    # ==================================================

    @classmethod
    def _queued_key(cls, job_id) -> str:
        job_uuid = cls._normalize_job_id(job_id)

        return (
            f"{cls.QUEUED_KEY_PREFIX}"
            f"{job_uuid}"
        )

    @classmethod
    def _dead_letter_key(cls, job_id) -> str:
        job_uuid = cls._normalize_job_id(job_id)

        return (
            f"{cls.DLQ_KEY_PREFIX}"
            f"{job_uuid}"
        )

    # ==================================================
    # PENDING QUEUE
    # ==================================================

    @classmethod
    def enqueue_job(cls, job_id) -> bool:
        """
        Atomically enqueue a job exactly once.

        Returns:

            True:
                Job was newly added.

            False:
                Job was already queued OR queue is full.

        PostgreSQL remains the durable source of truth.
        """

        job_uuid = cls._normalize_job_id(job_id)

        queued_key = cls._queued_key(job_uuid)

        result = redis_client.eval(
            cls.ENQUEUE_SCRIPT,
            2,
            cls.QUEUE_NAME,
            queued_key,
            str(job_uuid),
            settings.max_queue_size,
        )

        # --------------------------------------------------
        # Already queued
        # --------------------------------------------------

        if result == 0:
            return False

        # --------------------------------------------------
        # Queue full
        # --------------------------------------------------

        if result == 2:

            print(
                "Backpressure: Redis queue is full. "
                f"Job {job_uuid} remains pending."
            )

            return False

        # --------------------------------------------------
        # Successfully queued
        # --------------------------------------------------

        return True

    @classmethod
    def dequeue_job(cls) -> UUID | None:
        """
        Atomically remove and return the oldest job ID.

        The Redis queue removal and queued-marker deletion
        happen inside the same Lua script.

        This prevents the following failure window:

            LPOP
              ↓
            worker crashes
              ↓
            marker remains

        With the atomic script, both operations either
        happen together or neither happens.

        Invalid Redis entries are discarded instead of
        crashing the worker.
        """

        result = redis_client.eval(
            cls.DEQUEUE_SCRIPT,
            1,
            cls.QUEUE_NAME,
            cls.QUEUED_KEY_PREFIX,
        )

        if result is None:
            return None

        if isinstance(result, bytes):
            result = result.decode("utf-8")

        try:

            return cls._normalize_job_id(result)

        except ValueError:

            print(
                "Invalid job ID found in Redis queue: "
                f"{result!r}"
            )

            return None

    # ==================================================
    # DEAD LETTER QUEUE
    # ==================================================

    @classmethod
    def enqueue_dead_letter_job(
        cls,
        job_id,
    ) -> bool:
        """
        Atomically add a permanently failed job
        to the DLQ exactly once.
        """

        job_uuid = cls._normalize_job_id(job_id)

        dlq_key = cls._dead_letter_key(job_uuid)

        result = redis_client.eval(
            cls.DLQ_SCRIPT,
            2,
            cls.DEAD_LETTER_QUEUE_NAME,
            dlq_key,
            str(job_uuid),
        )

        return result == 1

    @classmethod
    def replay_dead_letter_job(
        cls,
        job_id,
    ) -> bool:
        """
        Atomically move a job from the DLQ back into
        the pending queue.

        Queue capacity is checked atomically.

        If the pending queue is full:
            - job remains in DLQ
            - DLQ marker remains
            - job is NOT lost
            - method returns False
        """

        job_uuid = cls._normalize_job_id(job_id)

        dlq_key = cls._dead_letter_key(job_uuid)

        queued_key = cls._queued_key(job_uuid)

        result = redis_client.eval(
            cls.DLQ_REPLAY_SCRIPT,
            4,
            cls.DEAD_LETTER_QUEUE_NAME,
            dlq_key,
            queued_key,
            cls.QUEUE_NAME,
            str(job_uuid),
            settings.max_queue_size,
        )

        # --------------------------------------------------
        # Job successfully replayed
        # --------------------------------------------------

        if result == 1:
            return True

        # --------------------------------------------------
        # Job does not exist in DLQ
        # --------------------------------------------------

        if result == 0:
            return False

        # --------------------------------------------------
        # Pending queue full
        # --------------------------------------------------

        if result == 2:

            print(
                "Backpressure: Cannot replay DLQ job "
                f"{job_uuid}; pending queue is full."
            )

            return False

        return False

    # ==================================================
    # INSPECTION
    # ==================================================

    @classmethod
    def get_dead_letter_jobs(
        cls,
    ) -> list[str]:
        """
        Return all valid job IDs currently in the DLQ.
        """

        job_ids = redis_client.lrange(
            cls.DEAD_LETTER_QUEUE_NAME,
            0,
            -1,
        )

        result = []

        for job_id in job_ids:

            if isinstance(job_id, bytes):
                job_id = job_id.decode("utf-8")

            try:

                job_uuid = cls._normalize_job_id(
                    job_id
                )

                result.append(
                    str(job_uuid)
                )

            except ValueError:

                print(
                    "Invalid job ID found in DLQ: "
                    f"{job_id!r}"
                )

        return result

    @classmethod
    def dead_letter_queue_length(cls) -> int:
        """
        Return number of jobs in DLQ.
        """

        return redis_client.llen(
            cls.DEAD_LETTER_QUEUE_NAME
        )

    @classmethod
    def queue_length(cls) -> int:
        """
        Return number of jobs waiting in pending queue.
        """

        return redis_client.llen(
            cls.QUEUE_NAME
        )

    # ==================================================
    # DEVELOPMENT / TESTING
    # ==================================================

    @classmethod
    def clear_queue(cls) -> int:
        """
        Clear pending queue and queued markers.
        """

        job_ids = redis_client.lrange(
            cls.QUEUE_NAME,
            0,
            -1,
        )

        deleted = 0

        for job_id in job_ids:

            if isinstance(job_id, bytes):
                job_id = job_id.decode("utf-8")

            try:

                job_uuid = cls._normalize_job_id(
                    job_id
                )

                deleted += redis_client.delete(
                    cls._queued_key(job_uuid)
                )

            except ValueError:

                print(
                    "Skipping invalid queued job ID: "
                    f"{job_id!r}"
                )

        redis_client.delete(
            cls.QUEUE_NAME
        )

        # Remove malformed marker left by the
        # previous UUID bug.
        deleted += redis_client.delete(
            cls.QUEUED_KEY_PREFIX
        )

        return deleted

    @classmethod
    def clear_dead_letter_queue(cls) -> int:
        """
        Clear DLQ and all DLQ markers.
        """

        job_ids = redis_client.lrange(
            cls.DEAD_LETTER_QUEUE_NAME,
            0,
            -1,
        )

        deleted = 0

        for job_id in job_ids:

            if isinstance(job_id, bytes):
                job_id = job_id.decode("utf-8")

            try:

                job_uuid = cls._normalize_job_id(
                    job_id
                )

                deleted += redis_client.delete(
                    cls._dead_letter_key(
                        job_uuid
                    )
                )

            except ValueError:

                print(
                    "Skipping invalid DLQ job ID: "
                    f"{job_id!r}"
                )

        redis_client.delete(
            cls.DEAD_LETTER_QUEUE_NAME
        )

        return deleted