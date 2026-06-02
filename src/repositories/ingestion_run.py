from sqlalchemy.orm import Session
from src.models.models import IngestionRun
from typing import Optional

class IngestionRunRepository:
    def __init__(self, db: Session):
        self.db = db

    def create(self, run: IngestionRun) -> IngestionRun:
        self.db.add(run)
        self.db.commit()
        self.db.refresh(run)
        return run

    def create_run(self, started_at) -> IngestionRun:
        run = IngestionRun(started_at=started_at)
        self.db.add(run)
        self.db.commit()
        self.db.refresh(run)
        return run

    def update_counts(
        self,
        run_id: int,
        documents_processed: int = 0,
        updates_detected: int = 0,
        unchanged: int = 0,
        errors: int = 0,
        valid_records_stored: int = 0,
        records_skipped: int = 0,
        parsing_errors: int = 0,
        discovered_records: int = 0,
        successful_records: int = 0,
        skipped_records: int = 0,
        failed_records: int = 0,
    ):
        run = self.db.query(IngestionRun).filter(IngestionRun.id == run_id).first()
        if run:
            run.documents_processed += documents_processed
            run.updates_detected += updates_detected
            run.unchanged += unchanged
            run.errors += errors
            run.valid_records_stored += valid_records_stored
            run.records_skipped += records_skipped
            run.parsing_errors += parsing_errors
            run.discovered_records += discovered_records
            run.successful_records += successful_records
            run.skipped_records += skipped_records
            run.failed_records += failed_records
            self.db.commit()

    def add_error(self, run_id: int, url: str, reason: str, exception: str):
        from datetime import datetime
        run = self.db.query(IngestionRun).filter(IngestionRun.id == run_id).first()
        if run:
            errors_list = list(run.error_details) if run.error_details else []
            errors_list.append({
                "url": url,
                "reason": reason,
                "exception": exception,
                "timestamp": str(datetime.utcnow())
            })
            run.error_details = errors_list
            self.db.commit()

    def complete_run(self, run_id: int, completed_at):
        run = self.db.query(IngestionRun).filter(IngestionRun.id == run_id).first()
        if run:
            run.completed_at = completed_at
            self.db.commit()

    def get_latest(self) -> Optional[IngestionRun]:
        return self.db.query(IngestionRun).order_by(IngestionRun.started_at.desc()).first()

    def list(self, skip: int = 0, limit: int = 100) -> list:
        return self.db.query(IngestionRun).order_by(IngestionRun.started_at.desc()).offset(skip).limit(limit).all()
