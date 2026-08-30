from backend.app.core.config import settings


class RetryService:
    """
    Handles retry scheduling and exponential backoff
    for failed jobs.
    """

    @staticmethod
    def calculate_backoff(attempt: int) -> int:
        """
        Calculate exponential retry delay.

        Formula:

            delay = base_delay * 2^(attempt - 1)

        The delay is capped at max_delay.

        Examples with base_delay=2 and max_delay=60:

            attempt 1 -> 2 seconds
            attempt 2 -> 4 seconds
            attempt 3 -> 8 seconds
            attempt 4 -> 16 seconds
            attempt 5 -> 32 seconds
            attempt 6 -> 60 seconds
        """

        if attempt < 1:
            raise ValueError(
                "Attempt number must be greater than or equal to 1."
            )

        delay = (
            settings.retry_base_delay_seconds
            * (2 ** (attempt - 1))
        )

        return min(
            delay,
            settings.retry_max_delay_seconds,
        )