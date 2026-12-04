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

> **Development status:** The backend foundation and project management APIs are implemented. The frontend currently uses simulated evaluation data. Live model evaluation, experiment execution and regression gates are planned capabilities, not completed features.

## Problem Statement

 Changes to a model or prompt can improve one task while degrading another. Manual inspection of generated responses is difficult to reproduce, scale or integrate into release workflows. EvalGuard aims to provide a consistent framework for answering three questions:

- How do different model and prompt configurations perform on the same dataset?
- Has a new configuration degraded quality relative to an established baseline?
- Does an experiment satisfy the quality requirements needed for release?

## Features

### Implemented

- Modular FastAPI backend with project management REST APIs.
- PostgreSQL persistence, SQLAlchemy ORM and Alembic schema migrations.
- Structured request validation, centralized exception handling and application logging.
- Database health and readiness checks.
- Automated backend testing.
- React and TypeScript dashboard prototype with simulated evaluation data and light/dark themes.

### Planned capabilities

| Capability | Purpose |
| --- | --- |
| Dataset management | Import CSV/JSON evaluation datasets and maintain immutable versions. |
| Model adapters | Provide a consistent interface to local and hosted LLM providers. |
| Experiment tracking | Record model, prompt, dataset and configuration versions. |
| Background execution | Run concurrent evaluation jobs with durable state and retry handling. |
| Evaluation engine | Score generated responses using deterministic metrics and optional LLM judges. |
| Regression analysis | Compare candidate experiments against baseline quality metrics. |
| Quality gates | Enforce configurable acceptance thresholds in release workflows. |
| Analytics | Compare quality, latency and token usage using real experiment results. |
| Access control | Authenticate users and authorize access to project resources. |

## System Architecture

The following diagram represents the target architecture, including components that are not yet implemented.

![EvalGuard system architecture](Architecture.jpeg)

The backend is organized around API, service, repository and persistence responsibilities. The frontend is separated from evaluation execution so that long-running jobs can eventually be handled by independent workers rather than blocking HTTP requests.

## Evaluation Workflow

![EvalGuard evaluation workflow](EvalGuard%20LLM%20Evaluation%20Workflow.png)

**Target workflow:**

1. Create an evaluation project and register a versioned dataset.
2. Configure model providers, prompts and evaluation criteria.
3. Submit an experiment for background execution.
4. Generate responses and calculate evaluation scores.
5. Persist results and compare candidate runs against a baseline.
6. Visualize performance and determine whether quality thresholds are satisfied.

## Technology Stack

| Layer | Technology |
| --- | --- |
| Frontend | React, TypeScript, Vite, Tailwind CSS |
| Backend | Python, FastAPI, Pydantic |
| Database | PostgreSQL |
| ORM | SQLAlchemy |
| Migrations | Alembic |
| Infrastructure | Docker, Docker Compose |
| Testing | Pytest, Vitest |
| Version control | Git, GitHub |

## Repository Structure

```text
EvalGuard/
├── backend/                         # APIs, services, persistence and tests
├── frontend/                        # Dashboard, UI components and mock services
├── Architecture.jpeg                # Target system architecture
├── EvalGuard LLM Evaluation Workflow.png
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

Open the local URL printed by Vite. The dashboard currently displays simulated evaluation data.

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

- [x] Module 0 — Frontend prototype
- [x] Module 1 — Backend and database foundation
- [x] Module 2 — Project management APIs
- [ ] Module 3 — Dataset ingestion and versioning
- [ ] Model provider adapters and prompt configuration
- [ ] Experiment management and background job execution
- [ ] Evaluation and automated scoring engine
- [ ] Baseline comparison and statistical regression detection
- [ ] Real-data dashboard integration
- [ ] Configurable CI/CD quality gates
- [ ] Authentication and authorization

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
