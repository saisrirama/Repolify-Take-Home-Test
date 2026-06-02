"""Legislation Intelligence Platform – FastAPI entry‑point."""
import logging
import re
from contextlib import asynccontextmanager

from fastapi import FastAPI, Depends, Query, Request
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from sqlalchemy import text
from sqlalchemy.orm import Session
from pydantic import BaseModel
from typing import Optional

from src.database import get_db, engine, SessionLocal
from src.models import Base
from src.models.models import (
    Legislation,
    LegislationVersion,
    LegislationSection,
    ChangeHistory,
    IngestionRun,
    Chunk,
)
from src.repositories.legislation import LegislationRepository
from src.repositories.change_history import ChangeHistoryRepository
from src.repositories.ingestion_run import IngestionRunRepository

logger = logging.getLogger(__name__)

APP_VERSION = "1.0.0"

# Regex for valid legislation identifiers (e.g. ukpga/2024/15)
IDENTIFIER_PATTERN = re.compile(r"^[a-z]+/\d{4}/\d+$")


# ---------------------------------------------------------------------------
# Lifespan – create tables on startup (idempotent; Alembic is preferred)
# ---------------------------------------------------------------------------
@asynccontextmanager
async def lifespan(application: FastAPI):
    logger.info("Starting Legislation Intelligence Platform")
    # Ensure tables exist (safe fallback if Alembic hasn't run)
    Base.metadata.create_all(bind=engine)
    
    # Clean up existing invalid placeholder records from the database
    try:
        db = SessionLocal()
        deleted_count = (
            db.query(Legislation)
            .filter(
                (Legislation.identifier == "unknown") |
                (Legislation.title == "Untitled") |
                (Legislation.title == "unknown")
            )
            .delete(synchronize_session=False)
        )
        if deleted_count > 0:
            db.commit()
            logger.info("Cleaned up invalid placeholder records", extra={"deleted_count": deleted_count})
        db.close()
    except Exception as e:
        logger.warning("Failed to clean up invalid placeholder records on startup", exc_info=e)

    yield
    logger.info("Shutting down Legislation Intelligence Platform")


app = FastAPI(
    title="Legislation Intelligence Platform",
    description="Ingest, normalise, store, and query UK legislation data.",
    version=APP_VERSION,
    lifespan=lifespan,
)


# ---------------------------------------------------------------------------
# Global exception handlers
# ---------------------------------------------------------------------------
@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    """Return 400 for validation errors with a clean message."""
    return JSONResponse(
        status_code=400,
        content={"detail": "Invalid identifier format"},
    )


@app.exception_handler(Exception)
async def general_exception_handler(request: Request, exc: Exception):
    """Catch‑all handler for unexpected errors."""
    logger.exception("Unexpected server error", exc_info=exc)
    return JSONResponse(
        status_code=500,
        content={"detail": "Unexpected server error"},
    )


# ---------------------------------------------------------------------------
# Helper – check database connectivity
# ---------------------------------------------------------------------------
def _db_connected() -> bool:
    try:
        db = SessionLocal()
        db.execute(text("SELECT 1"))
        db.close()
        return True
    except Exception:
        return False


# ---------------------------------------------------------------------------
# Helper – validate identifier format
# ---------------------------------------------------------------------------
def _validate_identifier(identifier: str):
    """Raise a 400 if the identifier doesn't match the expected pattern."""
    if not IDENTIFIER_PATTERN.match(identifier):
        return JSONResponse(
            status_code=400,
            content={"detail": "Invalid identifier format"},
        )
    return None


# ---------------------------------------------------------------------------
# Health check
# ---------------------------------------------------------------------------
@app.get("/health", tags=["health"])
def health():
    """Liveness / readiness probe with database connectivity check."""
    db_status = "connected" if _db_connected() else "disconnected"
    return {
        "status": "healthy",
        "database": db_status,
        "version": APP_VERSION,
    }


# ---------------------------------------------------------------------------
# Legislation endpoints
# ---------------------------------------------------------------------------
@app.get("/legislation", tags=["legislation"])
def list_legislation(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    """Return a paginated list of ingested legislation."""
    repo = LegislationRepository(db)
    items = repo.list(skip=skip, limit=limit)
    return [
        {
            "identifier": item.identifier,
            "title": item.title,
            "type": item.type,
            "status": item.status,
            "dates": {
                "enacted": str(item.enacted_date) if item.enacted_date else None,
                "last_updated": str(item.last_updated) if item.last_updated else None,
            },
        }
        for item in items
    ]


@app.get("/legislation/{leg_type}/{year}/{number}", tags=["legislation"])
def get_legislation(leg_type: str, year: str, number: str, db: Session = Depends(get_db)):
    """Return a single legislation item by its identifier (e.g. ukpga/2024/15)."""
    identifier = f"{leg_type}/{year}/{number}"
    err = _validate_identifier(identifier)
    if err:
        return err
    repo = LegislationRepository(db)
    item = repo.get_by_identifier(identifier)
    if item is None:
        return JSONResponse(status_code=404, content={"detail": "Legislation not found"})
    return {
        "identifier": item.identifier,
        "title": item.title,
        "type": item.type,
        "status": item.status,
        "dates": {
            "enacted": str(item.enacted_date) if item.enacted_date else None,
            "last_updated": str(item.last_updated) if item.last_updated else None,
        },
    }


@app.get("/legislation/{leg_type}/{year}/{number}/sections", tags=["legislation"])
def get_sections(leg_type: str, year: str, number: str, db: Session = Depends(get_db)):
    """Return all sections of a given legislation."""
    identifier = f"{leg_type}/{year}/{number}"
    err = _validate_identifier(identifier)
    if err:
        return err
    repo = LegislationRepository(db)
    item = repo.get_by_identifier(identifier)
    if item is None:
        return JSONResponse(status_code=404, content={"detail": "Legislation not found"})
    return {
        "identifier": item.identifier,
        "sections": [
            {
                "section_number": sec.section_number,
                "heading": sec.heading,
                "content": sec.content,
            }
            for sec in item.sections
        ],
    }


@app.get("/legislation/{leg_type}/{year}/{number}/history", tags=["legislation"])
def get_history(leg_type: str, year: str, number: str, db: Session = Depends(get_db)):
    """Return change history for a given legislation."""
    identifier = f"{leg_type}/{year}/{number}"
    err = _validate_identifier(identifier)
    if err:
        return err
    repo = LegislationRepository(db)
    item = repo.get_by_identifier(identifier)
    if item is None:
        return JSONResponse(status_code=404, content={"detail": "Legislation not found"})
    change_repo = ChangeHistoryRepository(db)
    changes = change_repo.list_by_legislation(item.id)
    return {
        "identifier": item.identifier,
        "change_history": [
            {
                "date": str(ch.change_date.date()) if ch.change_date else None,
                "type": ch.change_type,
                "description": ch.description,
            }
            for ch in changes
        ],
    }


# ---------------------------------------------------------------------------
# Ingestion runs
# ---------------------------------------------------------------------------
class IngestionTriggerRequest(BaseModel):
    feed_url: Optional[str] = None
    endpoint: Optional[str] = None


@app.post("/runs", tags=["runs"])
def trigger_ingestion(req: IngestionTriggerRequest, db: Session = Depends(get_db)):
    """Trigger a new ingestion run. Either feed_url or endpoint must be provided.
    If neither is provided, defaults to the legislation.gov.uk new data feed.
    """
    from src.services.ingestion import IngestionService
    svc = IngestionService(
        db_session=db,
        legislation_repo=LegislationRepository(db),
        ingestion_repo=IngestionRunRepository(db),
        change_repo=ChangeHistoryRepository(db),
    )
    if req.endpoint:
        res = svc.ingest(req.endpoint)
        return res
    else:
        feed_url = req.feed_url or "https://www.legislation.gov.uk/new/data.feed"
        res = svc.ingest_feed(feed_url)
        return res


@app.get("/runs", tags=["runs"])
def list_runs(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    """Return a list of ingestion runs."""
    repo = IngestionRunRepository(db)
    runs = repo.list(skip=skip, limit=limit)
    return [
        {
            "run_id": run.id,
            "started_at": str(run.started_at) if run.started_at else None,
            "completed_at": str(run.completed_at) if run.completed_at else None,
            "documents_processed": run.documents_processed,
            "updates_detected": run.updates_detected,
            "unchanged": run.unchanged,
            "errors": run.errors,
            "valid_records_stored": run.valid_records_stored,
            "records_skipped": run.records_skipped,
            "parsing_errors": run.parsing_errors,
            "discovered_records": run.discovered_records,
            "successful_records": run.successful_records,
            "skipped_records": run.skipped_records,
            "failed_records": run.failed_records,
            "error_details": run.error_details,
        }
        for run in runs
    ]


@app.get("/runs/latest", tags=["runs"])
def get_latest_run(db: Session = Depends(get_db)):
    """Return the most recent ingestion run summary."""
    repo = IngestionRunRepository(db)
    run = repo.get_latest()
    if run is None:
        return JSONResponse(status_code=404, content={"detail": "No ingestion runs found"})
    return {
        "run_id": run.id,
        "started_at": str(run.started_at) if run.started_at else None,
        "completed_at": str(run.completed_at) if run.completed_at else None,
        "documents_processed": run.documents_processed,
        "updates_detected": run.updates_detected,
        "unchanged": run.unchanged,
        "errors": run.errors,
        "valid_records_stored": run.valid_records_stored,
        "records_skipped": run.records_skipped,
        "parsing_errors": run.parsing_errors,
        "discovered_records": run.discovered_records,
        "successful_records": run.successful_records,
        "skipped_records": run.skipped_records,
        "failed_records": run.failed_records,
        "error_details": run.error_details,
    }


@app.get("/runs/{run_id}/errors", tags=["runs"])
def get_run_errors(run_id: int, db: Session = Depends(get_db)):
    """Return structured ingestion errors for a specific run."""
    run = db.query(IngestionRun).filter(IngestionRun.id == run_id).first()
    if run is None:
        return JSONResponse(status_code=404, content={"detail": "Ingestion run not found"})
    return {
        "run_id": run.id,
        "error_details": run.error_details or []
    }


# ---------------------------------------------------------------------------
# Search
# ---------------------------------------------------------------------------
@app.get("/search", tags=["search"])
def search(q: str = "", db: Session = Depends(get_db)):
    """Keyword search across legislation titles with simple relevance scoring."""
    if not q:
        return {"query": q, "results": []}

    search_terms = q.lower().split()
    results = (
        db.query(Legislation)
        .filter(Legislation.title.ilike(f"%{q}%"))
        .filter(Legislation.identifier != "unknown")
        .filter(Legislation.title != "Untitled")
        .filter(Legislation.title != "unknown")
        .limit(50)
        .all()
    )

    scored = []
    for r in results:
        title_lower = r.title.lower()
        # Simple relevance: fraction of search terms found in the title
        matches = sum(1 for term in search_terms if term in title_lower)
        relevance = round(matches / len(search_terms), 2) if search_terms else 0.0
        scored.append({
            "identifier": r.identifier,
            "title": r.title,
            "relevance": relevance,
        })

    # Sort by relevance descending
    scored.sort(key=lambda x: x["relevance"], reverse=True)

    return {"query": q, "results": scored}


# ---------------------------------------------------------------------------
# AI Context Endpoint
# ---------------------------------------------------------------------------
@app.get("/context", tags=["context"])
def get_context(q: str = "", db: Session = Depends(get_db)):
    """Return relevant text chunks for AI/RAG context retrieval.

    If no chunks exist yet, falls back to section‑level content search.
    """
    if not q:
        return {"query": q, "context": []}

    # Try chunk-based retrieval first
    chunks = (
        db.query(Chunk)
        .join(Legislation)
        .filter(Chunk.chunk_text.ilike(f"%{q}%"))
        .filter(Legislation.identifier != "unknown")
        .filter(Legislation.title != "Untitled")
        .filter(Legislation.title != "unknown")
        .limit(10)
        .all()
    )

    if chunks:
        context_items = []
        for chunk in chunks:
            legislation = db.query(Legislation).filter(Legislation.id == chunk.legislation_id).first()
            context_items.append({
                "source": legislation.title if legislation else "Unknown",
                "content": chunk.chunk_text,
            })
        return {"query": q, "context": context_items}

    # Fallback: search legislation sections
    search_terms = q.lower().split()
    sections = (
        db.query(LegislationSection)
        .join(Legislation)
        .filter(Legislation.identifier != "unknown")
        .filter(Legislation.title != "Untitled")
        .filter(Legislation.title != "unknown")
        .limit(200)
        .all()
    )
    context_items = []
    for sec in sections:
        content_lower = (sec.content or "").lower()
        heading_lower = (sec.heading or "").lower()
        if any(term in content_lower or term in heading_lower for term in search_terms):
            legislation = db.query(Legislation).filter(Legislation.id == sec.legislation_id).first()
            context_items.append({
                "source": legislation.title if legislation else "Unknown",
                "content": sec.content,
            })
        if len(context_items) >= 10:
            break

    return {"query": q, "context": context_items}
