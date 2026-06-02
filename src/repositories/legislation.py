from sqlalchemy.orm import Session
from typing import List, Optional
from src.models.models import Legislation, LegislationVersion, LegislationSection

class LegislationRepository:
    def __init__(self, db: Session):
        self.db = db

    def get_by_identifier(self, identifier: str) -> Optional[Legislation]:
        return (
            self.db.query(Legislation)
            .filter(Legislation.identifier == identifier)
            .filter(Legislation.identifier != "unknown")
            .filter(Legislation.title != "Untitled")
            .filter(Legislation.title != "unknown")
            .first()
        )

    def create_legislation(
        self,
        identifier: str,
        title: str,
        type: str,
        status: str,
        enacted_date: Optional[str] = None,
        last_updated: Optional[str] = None,
        source_url: str = "",
        content_hash: str = "",
    ) -> Legislation:
        leg = Legislation(
            identifier=identifier,
            title=title,
            type=type,
            status=status,
            enacted_date=enacted_date,
            last_updated=last_updated,
            source_url=source_url,
            content_hash=content_hash,
        )
        self.db.add(leg)
        self.db.commit()
        self.db.refresh(leg)
        return leg

    def create_section(
        self,
        legislation_id: int,
        section_number: str,
        heading: str,
        content: str,
    ) -> LegislationSection:
        sec = LegislationSection(
            legislation_id=legislation_id,
            section_number=section_number,
            heading=heading,
            content=content,
        )
        self.db.add(sec)
        self.db.commit()
        self.db.refresh(sec)
        return sec

    def create_version(
        self,
        legislation_id: int,
        version_date,  # datetime
        content_hash: str,
        raw_content: str,
    ) -> LegislationVersion:
        ver = LegislationVersion(
            legislation_id=legislation_id,
            version_date=version_date,
            content_hash=content_hash,
            raw_content=raw_content,
        )
        self.db.add(ver)
        self.db.commit()
        self.db.refresh(ver)
        return ver

    def get_latest_version(self, legislation_id: int) -> Optional[LegislationVersion]:
        return (
            self.db.query(LegislationVersion)
            .filter(LegislationVersion.legislation_id == legislation_id)
            .order_by(LegislationVersion.version_date.desc())
            .first()
        )

    def list(self, skip: int = 0, limit: int = 100) -> List[Legislation]:
        return (
            self.db.query(Legislation)
            .filter(Legislation.identifier != "unknown")
            .filter(Legislation.title != "Untitled")
            .filter(Legislation.title != "unknown")
            .offset(skip)
            .limit(limit)
            .all()
        )

    def add_version(self, version: LegislationVersion) -> LegislationVersion:
        self.db.add(version)
        self.db.commit()
        self.db.refresh(version)
        return version

    def add_section(self, section: LegislationSection) -> LegislationSection:
        self.db.add(section)
        self.db.commit()
        self.db.refresh(section)
        return section
