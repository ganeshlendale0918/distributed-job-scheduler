# Distributed Job Scheduler

A distributed job scheduling platform built from scratch using Django, PostgreSQL, Redis, Python workers, React, and Docker.

## Project Status

🚧 Under active development.

The project is being implemented incrementally from an empty repository.

## Core Architecture

The system will eventually consist of:

- React dashboard
- Django REST Framework API
- PostgreSQL as the durable source of truth
- Redis as the coordination and control layer
- Independent Python workers
- Custom job scheduler
- Nginx reverse proxy
- Docker and Docker Compose

## Core Distributed Systems Features

The scheduler is designed to support:

- Job scheduling
- Delayed jobs
- Recurring jobs
- Distributed workers
- Atomic job claiming
- Bounded concurrency
- Queue-level concurrency
- Worker heartbeats
- Job leases
- Crash recovery
- Retry policies
- Dead Letter Queue (DLQ)
- Idempotency
- Backpressure
- Rate limiting
- Batch jobs
- Execution history
- Structured logging
- Health checks
- Metrics

## Technology Stack

### Backend

- Python
- Django
- Django REST Framework
- PostgreSQL
- Redis

### Worker System

- Python
- ThreadPoolExecutor
- Custom worker engine
- Custom scheduler

### Frontend

- React
- Vite
- Tailwind CSS

### Infrastructure

- Docker
- Docker Compose
- Nginx
- WSL2

### Testing

- pytest
- Django testing tools

## Architecture Principle

The most important architectural rule is:

> PostgreSQL is the durable source of truth.

Redis is used for fast coordination, rate limiting, backpressure, caching, counters, and temporary coordination.

The custom scheduler and workers are responsible for distributed execution.

## Implementation Strategy

The project will be implemented incrementally:

1. Machine and project setup
2. Django foundation
3. Database design
4. Authentication and authorization
5. API foundation
6. Projects and queues
7. Job API
8. First worker
9. Atomic job claiming
10. Bounded concurrency
11. Retry and DLQ
12. Redis integration
13. Scheduler
14. Heartbeats and leases
15. Idempotency and batch jobs
16. React dashboard
17. Observability
18. Testing
19. Dockerization
20. Deployment

## Important Design Decision

Celery is intentionally not used as the core execution engine.

The goal of this project is to implement and demonstrate the underlying distributed-systems concepts directly, including:

- job claiming
- worker coordination
- concurrency
- leases
- heartbeats
- retries
- scheduling
- failure recovery

## Development

Development is performed on Windows using:

- PowerShell
- Python virtual environment
- PostgreSQL
- Docker Desktop
- WSL2
- VS Code

## License

This project is currently for educational and portfolio development.