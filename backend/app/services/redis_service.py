from backend.app.core.redis import redis_client


class RedisService:

    @staticmethod
    def set(
        key: str,
        value: str,
        expire: int | None = None,
    ):
        return redis_client.set(
            key,
            value,
            ex=expire,
        )

    @staticmethod
    def get(key: str):
        return redis_client.get(key)

    @staticmethod
    def delete(key: str):
        return redis_client.delete(key)

    @staticmethod
    def exists(key: str):
        return redis_client.exists(key)

    @staticmethod
    def publish(channel: str, message: str):
        return redis_client.publish(channel, message)

    # ==================================================
    # WORKER HEARTBEAT
    # ==================================================

    @staticmethod
    def worker_heartbeat(
        worker_id: str,
        ttl: int = 30,
    ):
        key = f"worker:{worker_id}:heartbeat"

        return redis_client.set(
            key,
            "alive",
            ex=ttl,
        )

    @staticmethod
    def worker_is_alive(worker_id: str):
        key = f"worker:{worker_id}:heartbeat"

        return bool(
            redis_client.exists(key)
        )

    @staticmethod
    def worker_ttl(worker_id: str):
        key = f"worker:{worker_id}:heartbeat"

        return redis_client.ttl(key)

    @staticmethod
    def remove_worker(worker_id: str):
        key = f"worker:{worker_id}:heartbeat"

        return redis_client.delete(key)

    # ==================================================
    # ACTIVE WORKERS
    # ==================================================

    @staticmethod
    def get_active_workers() -> list[dict]:
        """
        Return workers that currently have an active
        Redis heartbeat.

        Worker heartbeat keys have the format:

            worker:<worker_id>:heartbeat

        SCAN is used instead of KEYS so that Redis is
        not blocked while inspecting worker heartbeats.
        """

        workers = []

        for key in redis_client.scan_iter(
            match="worker:*:heartbeat"
        ):

            if isinstance(key, bytes):
                key = key.decode("utf-8")

            prefix = "worker:"
            suffix = ":heartbeat"

            if not (
                key.startswith(prefix)
                and key.endswith(suffix)
            ):
                continue

            worker_id = key[
                len(prefix):-len(suffix)
            ]

            ttl = redis_client.ttl(key)

            workers.append(
                {
                    "worker_id": worker_id,
                    "ttl": ttl,
                }
            )

        workers.sort(
            key=lambda worker: worker["worker_id"]
        )

        return workers