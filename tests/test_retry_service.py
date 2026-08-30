import pytest

from backend.app.services.retry_service import RetryService


def test_first_attempt_backoff():
    assert RetryService.calculate_backoff(1) == 2


def test_second_attempt_backoff():
    assert RetryService.calculate_backoff(2) == 4


def test_third_attempt_backoff():
    assert RetryService.calculate_backoff(3) == 8


def test_fourth_attempt_backoff():
    assert RetryService.calculate_backoff(4) == 16


def test_fifth_attempt_backoff():
    assert RetryService.calculate_backoff(5) == 32


def test_backoff_is_capped():
    assert RetryService.calculate_backoff(6) == 60
    assert RetryService.calculate_backoff(10) == 60


def test_invalid_attempt_number():
    with pytest.raises(ValueError):
        RetryService.calculate_backoff(0)