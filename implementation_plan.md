# Legislation Intelligence Platform Implementation Plan

## Goal Description

Build a production‑grade, Dockerized Python application that ingests UK legislation data from legislation.gov.uk, normalizes and stores it in PostgreSQL, tracks changes over time, and provides FastAPI query endpoints. The system must be fully local, reproducible, testable, and extensible for future AI/RAG capabilities.

## User Review Required

[!IMPORTANT]
- **Database credentials**: Confirm the desired PostgreSQL user/password (default `postgres`/`postgres`).
- **Ingestion schedule**: Do you want a periodic ingestion (e.g., daily) or manual trigger only?
- **Port configuration**: API default is `8000`. Confirm or provide an alternative.
- **Docker resource limits**: Any constraints on memory/CPU for the containers?

## Open Questions

- **Source XML format**: legislation.gov.uk provides multiple XML schemas (e.g., `act`, `bill`). Should we start with a generic schema or implement specific parsers for acts only?
- **Change detection granularity**: Do we need diff of sections now, or only versioning with hash comparison?
- **Chunking strategy**: Simple paragraph split vs. token‑based split. Which is preferred for future RAG?
- **Authentication**: Should the API be open locally, or include a simple token‑based auth for production use?

## Proposed Changes

---
### Project Layout

#### [NEW] `project-root`
- Directory structure as described in the assignment.

---
### Core Packages

#### [NEW] `src/api`
- FastAPI application factory.
- Routers: `legislation.py`, `search.py`, `runs.py`, `health.py`.
- Pydantic response schemas in `src/schemas`.

#### [NEW] `src/models`
- SQLAlchemy ORM models matching the required tables (`Legislation`, `LegislationVersion`, `Section`, `Schedule`, `ChangeHistory`, `IngestionRun`, `Chunk`).

#### [NEW] `src/database`
- `engine.py` creates async engine.
- `session.py` provides scoped session dependency.
- Alembic configuration for migrations.

#### [NEW] `src/repositories`
- Repository classes for each aggregate (e.g., `LegislationRepository`).
- Encapsulate CRUD and query logic.

#### [NEW] `src/services`
- Business logic layers:
  - `IngestionService` (fetch XML, parse, normalize, detect changes, store).
  - `HashService` (SHA‑256 content hashing).
  - `ChunkingService` (simple paragraph splitter, token count via `tiktoken`‑like placeholder).
  - `SearchService` (basic full‑text search using PostgreSQL `tsvector`).

#### [NEW] `src/ingestion`
- HTTP client using `httpx` with retries (`tenacity`).
- XML parser (`lxml` or `defusedxml`).
- Error handling and structured logging (`structlog`).

#### [NEW] `src/utils`
- Logging configuration, configuration loader (`pydantic.BaseSettings`).
- Helper functions for hash calculation.

---
### Database Schema (SQLAlchemy models)

- `Legislation` (id PK, identifier, title, type, status, enacted_date, last_updated, source_url, content_hash, timestamps).
- `LegislationVersion` (id PK, legislation_id FK, version_date, content_hash, raw_content).
- `Section` (id PK, legislation_id FK, section_number, heading, content).
- `Schedule` (if needed – placeholder for future).
- `ChangeHistory` (id PK, legislation_id FK, change_type, description, change_date).
- `IngestionRun` (metadata for each ingestion batch).
- `Chunk` (id PK, legislation_id FK, section_id FK, chunk_index, chunk_text, token_count).

---
### API Endpoints

- `GET /health` – health check.
- `GET /legislation/{identifier}` – legislation summary.
- `GET /legislation/{identifier}/sections` – list sections.
- `GET /legislation/{identifier}/history` – change history.
- `GET /search?q=` – simple search using `ILIKE` or PostgreSQL full‑text.
- `GET /runs/latest` – latest ingestion run summary.
- `GET /context?q=` – placeholder that returns relevant chunks (no embeddings).

---
### Testing Strategy

- Unit tests for XML parsing, hashing, chunking.
- Integration tests using a test PostgreSQL container (via `pytest-docker` or `testcontainers`).
- API tests with `httpx.AsyncClient` against the FastAPI app.
- Target coverage ≥ 80%.

---
### Docker & Compose

- `Dockerfile` builds the app on Python 3.12 slim, installs dependencies, runs migrations, starts `uvicorn`.
- `docker-compose.yml` defines services:
  - `postgres` (image `postgres:15`, environment variables, volume for data).
  - `api` (build context `.` , depends_on `postgres`).
- Compose command: `docker compose up --build`.

---
### Documentation (README.md)

- Architecture diagram (mermaid).
- Setup instructions, Docker commands.
- API examples (including those from `docs/test-payloads.md`).
- Design decisions, trade‑offs, future AI extensions.

---
### Timeline (high‑level)

1. Scaffold project & Docker (1 day).
2. Implement database models & Alembic migrations (1 day).
3. Build ingestion service (XML fetch, retry, logging) (2 days).
4. Implement change detection & versioning (1 day).
5. Add chunking layer (0.5 day).
6. Develop FastAPI routers & response schemas (1 day).
7. Write unit & integration tests (1 day).
8. Write documentation & test‑payloads (0.5 day).
9. Polish, lint, format, final verification (0.5 day).

Total ~8 days.

## Verification Plan

- Run `docker compose up --build` and ensure API starts.
- Execute ingestion via a CLI script (or background task) and verify DB rows.
- Run `pytest` – expect ≥80 % coverage.
- Manual curl/postman calls matching `docs/test-payloads.md`.
- Check health endpoint returns expected JSON.
- Verify structured logs are emitted.

---
**Please review the open questions and required decisions above. Once approved, I will proceed to implement the repository structure, code, tests, Docker configuration, and documentation.**
