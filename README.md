<div align="center">


# EvalGuard
 
 
### Multi-Model LLM Evaluation & Regression Testing Platform

**Benchmark models. Measure quality. Detect regressions. Ship reliable AI.**

![Python](https://img.shields.io/badge/Python-3776AB?style=flat-square&logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?style=flat-square&logo=fastapi&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?style=flat-square&logo=postgresql&logoColor=white)
![React](https://img.shields.io/badge/React-20232A?style=flat-square&logo=react)
![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?style=flat-square&logo=typescript&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-2496ED?style=flat-square&logo=docker&logoColor=white)
![Status](https://img.shields.io/badge/Status-Active%20Development-orange?style=flat-square)

[Overview](#overview) · [Architecture](#system-architecture) · [Features](#features) · [Getting Started](#getting-started) · [Roadmap](#development-roadmap)

</div>

## Overview

EvalGuard is an independently developed LLM evaluation platform for reproducible model benchmarking, automated response scoring, experiment comparison and regression testing. It is designed to help AI engineers evaluate changes to models, prompts and configurations before releasing them into production.

The project combines a modular backend, persistent relational storage and an interactive analytics interface, with an extensible evaluation engine and reliable background execution as its next major milestones.

> **Development status:** Project, dataset, model registry and experiment management APIs are implemented (Modules 0–5), and a durable PostgreSQL job queue (Module 6) lets experiments be submitted, tracked and cancelled. A background worker process (Module 7) executes jobs against the configured models and scores each response (exact match, token F1, semantic similarity, LLM judge). Per-experiment results, model comparison summaries and CSV export are available through the API (Module 9). The frontend runs on simulated data by default and can be switched to the real API (Module 10). Background execution, scoring, result analytics and regression gates are planned capabilities, not completed features.

## Problem Statement

 Changes to a model or prompt can improve one task while degrading another. Manual inspection of generated responses is difficult to reproduce, scale or integrate into release workflows. EvalGuard aims to provide a consistent framework for answering three questions:

- How do different model and prompt configurations perform on the same dataset?
- Has a new configuration degraded quality relative to an established baseline?
- Does an experiment satisfy the quality requirements needed for release?

## Features

### Implemented

- Modular FastAPI backend with versioned REST APIs (`/api/v1`).
- Project management with paginated listing.
- Dataset management: CSV/JSON ingestion, immutable versions, SHA-256 content deduplication and test case browsing.
- Global model registry with Gemini, Groq and Ollama adapters, normalized single-prompt test inference, and latency, token and cost accounting.
- Experiment management: draft experiments across 1–10 models and 1–4 selected metrics, immutable model configuration snapshots, workload calculation (test cases × models), draft updates, cancellation and deletion.
- Durable PostgreSQL job queue: atomic experiment submission, `SKIP LOCKED` claiming, fenced leases and heartbeats, retries with jittered backoff, expired-lease recovery, progress and job listing APIs.
- Background worker pool (`python -m app.worker`): concurrent job execution with lease heartbeats, retry classification, crash recovery, graceful shutdown and idempotent result storage.
- Scoring engine: exact match and token F1, embedding-based semantic similarity (Ollama or Gemini), and an LLM judge chosen per experiment, with per-metric error isolation.
- Results and analytics APIs: per-job results with scores, per-model summaries (quality, latency percentiles, tokens, cost, ranking) and CSV export.
- Experiment tracking: transactional activity audit trail, experiment reruns with lineage, and per-project experiment history.
- Regression testing: project baselines, metric and per-case comparison, and quality gates with a strict gate check (HTTP 412) for CI pipelines.
- API-key access control: admin, write and read keys scoped to projects, hashed storage, expiry, revocation and audit events.
- Production readiness: GitHub Actions CI, request ids and JSON logs, rate limiting, migration tests and cross-project list endpoints.
- PostgreSQL persistence, SQLAlchemy ORM and Alembic schema migrations.
- Structured request validation, centralized exception handling and application logging.
- Database health and readiness checks.
- Automated backend testing against a separate PostgreSQL test database.
- React and TypeScript dashboard prototype with simulated evaluation data and light/dark themes.

### Planned capabilities

| Capability | Purpose |
| --- | --- |

## System Architecture

The diagram shows the implemented architecture: nginx in front of a FastAPI API, PostgreSQL holding both the data and a durable job queue, and a separate worker pool that calls the model providers and scores answers.

![EvalGuard system architecture](Architecture.jpeg)

The backend is organized around API, service, repository and persistence responsibilities. Long-running model calls run in independent worker processes, never inside HTTP requests or database transactions.

## Evaluation Workflow

![EvalGuard evaluation workflow](EvalGuard%20LLM%20Evaluation%20Workflow.png)

**Workflow:**

1. Upload a dataset (CSV or JSON) as an immutable, versioned set of test cases.
2. Register models (Gemini, Groq or local Ollama).
3. Create an experiment: dataset version × models × metrics, with each model's settings snapshotted.
4. Submit it; one job per test case and model is queued atomically.
5. Workers claim jobs, call the model, score the answer (exact match, token F1, semantic similarity, LLM judge) and save the result.
6. Review per-model quality, latency and cost; compare with the baseline and apply quality gates (HTTP 412 blocks CI on failure).

## Technology Stack

| Layer | Technology |
| --- | --- |
| Frontend | React, TypeScript, Vite, Tailwind CSS |
| Backend | Python, FastAPI, Pydantic |
| Database | PostgreSQL |
| ORM | SQLAlchemy |
| Migrations | Alembic |
| LLM providers | Google Gemini, Groq, Ollama |
| Infrastructure | Docker, Docker Compose |
| Testing | Pytest, Vitest |
| Version control | Git, GitHub |

## Repository Structure

```text
EvalGuard/
├── backend/                         # APIs, services, persistence and tests
├── frontend/                        # Dashboard, UI components and mock services
├── Architecture.jpeg                # System architecture diagram
├── EvalGuard LLM Evaluation Workflow.png  # End-to-end workflow diagram
├── .gitignore
└── README.md
```

## Getting Started

### Prerequisites

- Git
- Python
- Node.js and npm
- Docker and Docker Compose

### Clone the repository

```bash
git clone https://github.com/ananya489/EvalGuard.git
cd EvalGuard
```

### Backend

From the `backend/` directory, configure the database connection using the project's environment settings, install the Python dependencies defined by the backend, start the PostgreSQL service and apply the Alembic migrations. Use the existing backend configuration to launch the FastAPI application.

### Frontend

From the repository root, run:

```bash
cd frontend
npm install
npm run dev
```

Open the local URL printed by Vite. By default the dashboard displays simulated evaluation data. To use the real backend, create an admin API key (`python -m app.security create-key --name "Admin" --role admin` from `backend/`), start the API and a worker (`python -m app.worker` from `backend/`), then run the frontend with `npm run dev:real` (from `frontend/`) and paste the key into Settings → API key. The header badge shows **Live API** in real mode and **Mock data** otherwise.

### Production deployment

The whole stack (PostgreSQL, migrations, API, worker and dashboard) runs with Docker Compose. See [DEPLOYMENT.md](DEPLOYMENT.md):

```bash
cp .env.prod.example .env.prod   # set POSTGRES_PASSWORD
docker compose -f compose.prod.yaml --env-file .env.prod up -d --build
```

### Testing

The repository uses Pytest for backend tests and Vitest for frontend tests. After configuring the respective development environments, run the backend suite with `python -m pytest` from `backend/`, and the frontend suite with `npx vitest run` from `frontend/`.

## Engineering Design Principles

- **Modularity:** Keep API contracts, business logic and persistence responsibilities separate.
- **Reproducibility:** Associate future evaluation runs with explicit configuration and dataset versions.
- **Provider independence:** Design model adapters to avoid coupling evaluation logic to one LLM vendor.
- **Reliability:** Design background execution for recoverable failures and controlled concurrency.
- **Testability:** Maintain automated tests and explicit validation at service boundaries.
- **Quality by design:** Make regression detection and configurable release criteria central to the platform.

## Development Roadmap

- [x] Module 0 — Frontend prototype (mock data)
- [x] Module 1 — Backend and database foundation
- [x] Module 2 — Project management APIs
- [x] Module 3 — Dataset ingestion and versioning
- [x] Module 4 — Model registry and provider adapters
- [x] Module 5 — Experiment management and configuration snapshots
- [x] Module 6 — Durable job queue (implemented on `feature/durable-job-queue`, pending merge)
- [x] Module 7 — Background worker pool (implemented on `feature/background-worker-pool`, pending merge)
- [x] Module 8 — Evaluation and automated scoring engine (implemented on `feature/evaluation-scoring`, pending merge)
- [x] Module 9 — Result aggregation and analytics (implemented on `feature/result-analytics`, pending merge)
- [x] Module 10 — Real-data dashboard integration (implemented on `feature/frontend-integration`, pending merge)
- [x] Module 11 — Internal experiment tracking (implemented on `feature/experiment-tracking`, pending merge)
- [x] Module 12 — Baseline comparison, regression testing and quality gates (implemented on `feature/regression-gates`, pending merge)
- [x] Module 13 — Authentication and authorization (API keys; implemented on `feature/api-key-auth`, pending merge)
- [x] Module 14 — Infrastructure and deployment (Docker Compose; implemented on `feature/docker-deployment`, pending merge)
- [x] Module 15 — Testing, CI/CD and production readiness (implemented on `feature/production-readiness`, pending merge)

## Intended Use Cases

- Compare alternative LLM providers on consistent evaluation datasets.
- Validate prompt changes before application releases.
- Identify quality regressions in LLM-powered applications.
- Establish reproducible evaluation benchmarks for AI development teams.

## Author

**Ananya Rajput** — [GitHub](https://github.com/ananya489)

EvalGuard is an individual engineering project focused on AI infrastructure, backend systems and reliable LLM evaluation.

---

<div align="center">

**Evaluate systematically. Improve confidently.**

</div>
