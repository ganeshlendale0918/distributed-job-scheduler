# Distributed Job Scheduler

A fault-tolerant distributed job scheduling system built from scratch using
FastAPI, PostgreSQL, Redis, Python workers, React, and Docker.

The project demonstrates core distributed-systems concepts including
distributed workers, job leases, heartbeats, retries, dead-letter queues,
scheduling, crash recovery, bounded concurrency, backpressure, health checks,
and metrics.

---

## Project Status

The core backend and distributed worker architecture are implemented and
tested.

Current test status:

- 59 tests passing
- Scheduler integration tested
- Worker crash recovery tested
- Retry pipeline tested
- Dead Letter Queue tested
- Redis queue tested
- Backpressure tested
- Worker concurrency tested
- Health checks tested
- Metrics tested

Docker Compose infrastructure is implemented and is currently being validated.

---

## Architecture

```text
                         ┌──────────────────────┐
                         │     React Frontend   │
                         │      Dashboard       │
                         └──────────┬───────────┘
                                    │
                                    ▼
                         ┌──────────────────────┐
                         │      FastAPI API     │
                         └──────────┬───────────┘
                                    │
                    ┌───────────────┴───────────────┐
                    │                               │
                    ▼                               ▼
          ┌──────────────────┐            ┌──────────────────┐
          │   PostgreSQL     │            │      Redis       │
          │ Durable Source   │            │ Queue/Coord.     │
          │   of Truth       │            │                  │
          └────────┬─────────┘            └────────┬─────────┘
                   │                               │
                   │                               │
          ┌────────┴──────────┐          ┌─────────┴─────────┐
          │                   │          │                   │
          ▼                   ▼          ▼                   ▼
   ┌─────────────┐    ┌─────────────┐  ┌─────────────┐ ┌─────────────┐
   │  Scheduler  │    │  Recovery   │  │   Worker 1  │ │   Worker 2  │
   │   Worker    │    │   Worker    │  │             │ │             │
   └─────────────┘    └─────────────┘  └─────────────┘ └─────────────┘