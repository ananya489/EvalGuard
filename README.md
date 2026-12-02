# EvalGuard

### A Scalable Multi-Model LLM Evaluation and Regression Testing Platform

EvalGuard is a self-hostable LLM evaluation platform designed to help developers evaluate, compare, track, and improve the performance of large language models across different datasets and configurations.

The platform aims to automate LLM quality assessment, detect performance regressions, and enforce quality standards before deploying AI applications.

## Features

### Implemented

- Modular FastAPI backend
- PostgreSQL database integration
- SQLAlchemy ORM
- Alembic database migrations
- Project management REST APIs
- Request validation and centralized exception handling
- Structured application logging
- Database health and readiness checks
- Automated backend tests
- React and TypeScript frontend prototype
- Interactive dashboards with simulated evaluation data
- Dark and light themes

### Planned

- CSV and JSON dataset ingestion
- Dataset versioning and validation
- Multi-provider LLM integration
- Experiment management
- Durable background job queue
- Concurrent evaluation workers
- Automated evaluation and scoring engine
- Model performance comparison
- Experiment tracking
- Regression detection
- Configurable quality gates
- CI/CD integration
- Authentication and authorization

## Technology Stack

| Layer | Technologies |
|---|---|
| Frontend | React, TypeScript, Vite, Tailwind CSS |
| Backend | Python, FastAPI, Pydantic |
| Database | PostgreSQL |
| ORM | SQLAlchemy |
| Database migrations | Alembic |
| Infrastructure | Docker, Docker Compose |
| Testing | Pytest, Vitest |
| Version control | Git, GitHub |

## Project Structure

- `backend/` — REST APIs, database models, services, repositories, migrations and tests.
- `frontend/` — User interface, dashboards, visualization components and mock services.

## Development Status

EvalGuard is currently under active development.

The backend foundation and project management service have been implemented. The frontend is an interactive prototype using simulated data. Real LLM execution, evaluation metrics, experiment tracking and regression testing will be implemented in subsequent development phases.

## Project Objective

Build an independent LLM evaluation infrastructure with custom evaluation workflows, reliable background execution, reproducible experiments and automated quality assurance.