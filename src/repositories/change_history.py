from sqlalchemy.orm import Session
from src.models.models import ChangeHistory
from typing import List, Optional

class ChangeHistoryRepository:
    def __init__(self, db: Session):
        self.db = db

    def add(self, change: ChangeHistory) -> ChangeHistory:
        self.db.add(change)
        self.db.commit()
        self.db.refresh(change)
        return change

    def create_change(
        self,
        legislation_id: int,
        change_type: str,
        description: str,
        change_date,
    ) -> ChangeHistory:
        change = ChangeHistory(
            legislation_id=legislation_id,
            change_type=change_type,
            description=description,
            change_date=change_date,
        )
        self.db.add(change)
        self.db.commit()
        self.db.refresh(change)
        return change

    def list_by_legislation(self, legislation_id: int) -> List[ChangeHistory]:
        return (
            self.db.query(ChangeHistory)
            .filter(ChangeHistory.legislation_id == legislation_id)
            .order_by(ChangeHistory.change_date.desc())
            .all()
        )
