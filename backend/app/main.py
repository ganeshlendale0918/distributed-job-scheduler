from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.app.api.jobs import router as jobs_router
from backend.app.core.redis import redis_client
from backend.app.services.health_service import HealthService
from backend.app.services.metrics_service import MetricsService
from backend.app.services.queue_service import QueueService


app = FastAPI(
    title="Distributed Job Scheduler",
    version="1.0.0",
)


# ============================================================
# CORS CONFIGURATION
# ============================================================

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ============================================================
# ROOT
# ============================================================

@app.get("/")
def root():
    return {
        "message": "Distributed Job Scheduler API",
        "status": "running",
    }


# ============================================================
# HEALTH
# ============================================================

@app.get("/api/v1/health")
def health_check():
    """
    Return application and infrastructure health.
    """

    return HealthService.check()


# ============================================================
# METRICS
# ============================================================

@app.get("/api/v1/metrics")
def metrics():
    """
    Return scheduler runtime metrics.
    """

    snapshot = MetricsService.snapshot()

    return {
        "jobs": snapshot,
        "queues": {
            "pending": QueueService.queue_length(),
            "dead_letter": (
                QueueService.dead_letter_queue_length()
            ),
        },
    }


# ============================================================
# JOB ROUTES
# ============================================================

app.include_router(jobs_router)