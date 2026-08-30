from backend.app.services.metrics_service import MetricsService


def setup_function():
    MetricsService.reset()


def teardown_function():
    MetricsService.reset()


def test_metrics_start_at_zero():
    metrics = MetricsService.snapshot()

    assert metrics["jobs_completed"] == 0
    assert metrics["jobs_failed"] == 0
    assert metrics["jobs_retried"] == 0
    assert metrics["jobs_running"] == 0


def test_completed_jobs_are_counted():
    MetricsService.increment_completed()
    MetricsService.increment_completed()

    metrics = MetricsService.snapshot()

    assert metrics["jobs_completed"] == 2


def test_failed_jobs_are_counted():
    MetricsService.increment_failed()

    metrics = MetricsService.snapshot()

    assert metrics["jobs_failed"] == 1


def test_retried_jobs_are_counted():
    MetricsService.increment_retried()
    MetricsService.increment_retried()
    MetricsService.increment_retried()

    metrics = MetricsService.snapshot()

    assert metrics["jobs_retried"] == 3


def test_running_jobs_are_tracked():
    MetricsService.job_started()
    MetricsService.job_started()

    metrics = MetricsService.snapshot()

    assert metrics["jobs_running"] == 2

    MetricsService.job_finished()

    metrics = MetricsService.snapshot()

    assert metrics["jobs_running"] == 1


def test_job_finished_does_not_make_running_jobs_negative():
    MetricsService.job_finished()

    metrics = MetricsService.snapshot()

    assert metrics["jobs_running"] == 0


def test_metrics_can_be_reset():
    MetricsService.increment_completed()
    MetricsService.increment_failed()
    MetricsService.increment_retried()
    MetricsService.job_started()

    MetricsService.reset()

    metrics = MetricsService.snapshot()

    assert metrics["jobs_completed"] == 0
    assert metrics["jobs_failed"] == 0
    assert metrics["jobs_retried"] == 0
    assert metrics["jobs_running"] == 0