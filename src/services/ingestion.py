import logging
import hashlib
from datetime import datetime
from typing import List, Optional

import requests
from tenacity import retry, stop_after_attempt, wait_exponential
from sqlalchemy.orm import Session

from ..models.models import (
    Legislation,
    LegislationVersion,
    LegislationSection,
    IngestionRun,
    ChangeHistory,
)
from ..repositories.legislation import LegislationRepository
from ..repositories.ingestion_run import IngestionRunRepository
from ..repositories.change_history import ChangeHistoryRepository

logger = logging.getLogger(__name__)

class IngestionService:
    """Service responsible for ingesting legislation XML data, normalising, detecting changes and persisting.

    The service is deliberately stateless; all dependencies are injected to facilitate testing.
    """

    def __init__(
        self,
        db_session: Session,
        legislation_repo: LegislationRepository,
        ingestion_repo: IngestionRunRepository,
        change_repo: ChangeHistoryRepository,
        base_url: str = "https://www.legislation.gov.uk",
    ) -> None:
        self.db = db_session
        self.leg_repo = legislation_repo
        self.ing_repo = ingestion_repo
        self.change_repo = change_repo
        self.base_url = base_url.rstrip('/')

    @staticmethod
    def _hash_content(content: str) -> str:
        return hashlib.sha256(content.encode("utf-8")).hexdigest()

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=2, max=10))
    def _fetch_xml(self, endpoint: str, run_id: int = 0) -> str:
        url = f"{self.base_url}{endpoint}"
        logger.info("Stage: HTTP requests - Fetching XML", extra={"url": url, "run_id": run_id})
        response = requests.get(url, headers={"Accept": "application/xml"}, timeout=30)
        logger.info("Stage: HTTP response status code", extra={"url": url, "status_code": response.status_code, "run_id": run_id})
        response.raise_for_status()
        return response.text

    def _parse_legislation(self, xml_content: str) -> dict:
        """Very lightweight XML parsing – extracts the fields required for the internal model.
        For a production system you would use a proper schema validation.
        """
        import xml.etree.ElementTree as ET
        import re

        root = ET.fromstring(xml_content)

        # Determine namespace
        m = re.match(r'\{([^}]+)\}', root.tag)
        leg_ns = m.group(1) if m else None

        if leg_ns:
            ns = {
                'leg': leg_ns,
                'dc': 'http://purl.org/dc/elements/1.1/',
                'ukm': 'http://www.legislation.gov.uk/namespaces/metadata'
            }
            raw_id = root.findtext(".//dc:identifier", namespaces=ns) or "unknown"
            identifier = raw_id.replace("http://www.legislation.gov.uk/", "").replace("http://www.legislation.gov.uk/id/", "")
            
            # SIs can have alternate /made suffix which makes them fail regex pattern
            if identifier.endswith("/made"):
                identifier = identifier[:-5]

            title = root.findtext(".//dc:title", namespaces=ns) or "Untitled"
            
            leg_type_el = root.find(".//ukm:DocumentMainType", namespaces=ns)
            leg_type = leg_type_el.attrib.get("Value") if leg_type_el is not None else "unknown"
            
            status_el = root.find(".//ukm:DocumentStatus", namespaces=ns)
            status = status_el.attrib.get("Value") if status_el is not None else "unknown"
            
            # Secondary/SI legislation uses Made date instead of EnactmentDate
            enacted_el = root.find(".//ukm:EnactmentDate", namespaces=ns)
            if enacted_el is None:
                enacted_el = root.find(".//ukm:Made", namespaces=ns)
            enacted = enacted_el.attrib.get("Date") if enacted_el is not None else None
            
            # For last updated, use dc:modified
            updated = root.findtext(".//dc:modified", namespaces=ns)
            
            source_url = raw_id if raw_id != "unknown" else f"{self.base_url}/{identifier}"
            
            # Extract sections from P1group or P1
            sections = []
            # We can search for P1group which groups title + P1 (section)
            p1groups = root.findall('.//leg:P1group', namespaces=ns)
            if p1groups:
                for group in p1groups:
                    title_el = group.find('leg:Title', namespaces=ns)
                    heading = "".join(title_el.itertext()).strip() if title_el is not None else ""
                    
                    # A group can have one or more P1 elements
                    for p1 in group.findall('leg:P1', namespaces=ns):
                        pnum_el = p1.find('leg:Pnumber', namespaces=ns)
                        number = "".join(pnum_el.itertext()).strip() if pnum_el is not None else "0"
                        
                        # Extract all text paragraphs under P1
                        texts = []
                        for t in p1.findall('.//leg:Text', namespaces=ns):
                            t_text = "".join(t.itertext()).strip()
                            if t_text:
                                texts.append(t_text)
                        content = "\n".join(texts)
                        sections.append({
                            "number": number,
                            "heading": heading,
                            "content": content,
                        })
            else:
                # Fallback to direct P1 elements if P1group is not used
                for p1 in root.findall('.//leg:P1', namespaces=ns):
                    pnum_el = p1.find('leg:Pnumber', namespaces=ns)
                    number = "".join(pnum_el.itertext()).strip() if pnum_el is not None else "0"
                    
                    texts = []
                    for t in p1.findall('.//leg:Text', namespaces=ns):
                        t_text = "".join(t.itertext()).strip()
                        if t_text:
                            texts.append(t_text)
                    content = "\n".join(texts)
                    
                    # Try to see if there is any heading or title nearby/inside
                    heading = ""
                    sections.append({
                        "number": number,
                        "heading": heading,
                        "content": content,
                    })
        else:
            # No namespace fallback (original code behavior)
            identifier = root.findtext(".//identifier") or "unknown"
            if identifier.endswith("/made"):
                identifier = identifier[:-5]
            title = root.findtext(".//title") or "Untitled"
            leg_type = root.findtext(".//type") or "unknown"
            status = root.findtext(".//status") or "unknown"
            enacted = root.findtext(".//enactedDate") or root.findtext(".//madeDate")
            updated = root.findtext(".//lastUpdatedDate")
            source_url = root.findtext(".//sourceURL") or f"{self.base_url}{identifier}"
            
            sections = []
            for sec in root.findall('.//section'):
                number = sec.get('number') or sec.findtext('number') or "0"
                heading = sec.findtext('heading') or ""
                content = sec.findtext('content') or ""
                sections.append({
                    "number": number,
                    "heading": heading,
                    "content": content,
                })
                
        return {
            "identifier": identifier,
            "title": title,
            "type": leg_type,
            "status": status,
            "enacted": enacted,
            "updated": updated,
            "source_url": source_url,
            "sections": sections,
        }

    def _ingest_single(self, endpoint: str, run_id: int) -> dict:
        """Internal helper – ingest a single legislation document given its API endpoint within an existing run."""
        source_url = f"{self.base_url}{endpoint}"
        logger.info("Stage: Ingestion stage initiated", extra={"run_id": run_id, "endpoint": endpoint, "source_url": source_url})
        try:
            # Stage: HTTP requests
            xml = self._fetch_xml(endpoint, run_id)
            
            # Stage: XML parsing
            logger.info("Stage: XML parsing initiated", extra={"run_id": run_id, "endpoint": endpoint})
            try:
                data = self._parse_legislation(xml)
            except Exception as parse_exc:
                logger.error(
                    "Stage: XML parsing failure",
                    extra={
                        "source_url": source_url,
                        "reason": f"XML parsing exception: {str(parse_exc)}",
                        "run_id": run_id
                    }
                )
                self.ing_repo.add_error(run_id, source_url, "XML parsing exception", str(parse_exc))
                self.ing_repo.update_counts(run_id, parsing_errors=1)
                return {"status": "failed", "reason": f"XML parsing exception: {str(parse_exc)}"}

            content_hash = self._hash_content(xml)

            # Stage: Normalization & Validation
            logger.info("Stage: Normalization & Validation initiated", extra={"run_id": run_id, "endpoint": endpoint})
            identifier = data.get("identifier")
            title = data.get("title")
            
            is_valid = True
            reason = ""
            if not identifier or identifier == "unknown" or identifier.strip() == "":
                is_valid = False
                reason = "Missing or unknown identifier"
            elif not title or title == "Untitled" or title == "unknown" or title.strip() == "":
                is_valid = False
                reason = "Missing, Untitled, or unknown title"
                
            if not is_valid:
                logger.warning(
                    "Stage: Validation failure",
                    extra={
                        "source_url": source_url,
                        "reason": reason,
                        "run_id": run_id
                    }
                )
                self.ing_repo.add_error(run_id, source_url, "Validation failure", reason)
                return {"status": "skipped", "reason": reason}

            # Stage: Change Detection
            logger.info("Stage: Change detection initiated", extra={"run_id": run_id, "identifier": identifier})
            existing = self.leg_repo.get_by_identifier(data["identifier"])
            if existing:
                # Check if content has changed
                latest_version = self.leg_repo.get_latest_version(existing.id)
                if latest_version and latest_version.content_hash == content_hash:
                    logger.info("Stage: Change detection - legislation unchanged", extra={"run_id": run_id, "identifier": identifier})
                    return {"status": "unchanged"}
                
                # Stage: Persistence (Update)
                logger.info("Stage: Persistence (new version)", extra={"run_id": run_id, "identifier": identifier})
                self.leg_repo.create_version(
                    legislation_id=existing.id,
                    version_date=datetime.utcnow(),
                    content_hash=content_hash,
                    raw_content=xml,
                )
                self.change_repo.create_change(
                    legislation_id=existing.id,
                    change_type="update",
                    description=f"Content updated for {data['identifier']}",
                    change_date=datetime.utcnow(),
                )
                return {"status": "processed", "action": "updated"}
            else:
                # Stage: Persistence (New)
                logger.info("Stage: Persistence (new legislation)", extra={"run_id": run_id, "identifier": identifier})
                legislation = self.leg_repo.create_legislation(
                    identifier=data["identifier"],
                    title=data["title"],
                    type=data["type"],
                    status=data["status"],
                    enacted_date=data["enacted"],
                    last_updated=data["updated"],
                    source_url=data["source_url"],
                    content_hash=content_hash,
                )
                # sections
                for sec in data["sections"]:
                    self.leg_repo.create_section(
                        legislation_id=legislation.id,
                        section_number=sec["number"],
                        heading=sec["heading"],
                        content=sec["content"],
                    )
                # initial version record
                self.leg_repo.create_version(
                    legislation_id=legislation.id,
                    version_date=datetime.utcnow(),
                    content_hash=content_hash,
                    raw_content=xml,
                )
                return {"status": "processed", "action": "created"}
        except Exception as exc:
            logger.error(
                "Stage: Ingestion stage failure",
                extra={
                    "source_url": source_url,
                    "reason": f"Fetch or general error: {str(exc)}",
                    "run_id": run_id
                },
                exc_info=True
            )
            self.ing_repo.add_error(run_id, source_url, "Fetch or general error", str(exc))
            return {"status": "failed", "reason": str(exc)}

    def ingest(self, endpoint: str) -> dict:
        """Public entry point – ingest a single legislation document given its API endpoint.

        Returns a summary dict useful for ingestion run statistics.
        """
        run = self.ing_repo.create_run(started_at=datetime.utcnow())
        self.ing_repo.update_counts(run.id, discovered_records=1)
        res = self._ingest_single(endpoint, run.id)
        if res["status"] == "processed":
            self.ing_repo.update_counts(run.id, successful_records=1, valid_records_stored=1, documents_processed=1)
        elif res["status"] == "unchanged":
            self.ing_repo.update_counts(run.id, successful_records=1, unchanged=1, documents_processed=1)
        elif res["status"] == "skipped":
            self.ing_repo.update_counts(run.id, skipped_records=1, records_skipped=1)
        else:
            self.ing_repo.update_counts(run.id, failed_records=1, errors=1)
        self.ing_repo.complete_run(run.id, completed_at=datetime.utcnow())
        return res

    def ingest_feed(self, feed_url: str) -> dict:
        """Ingest multiple legislation records from an ATOM feed.
        Parses feed to discover documents, processes each, and updates operational metrics.
        Does not fail the entire batch run if individual documents fail to parse or ingest.
        """
        run = self.ing_repo.create_run(started_at=datetime.utcnow())
        logger.info("Stage: Source URL discovery initiated", extra={"run_id": run.id, "feed_url": feed_url})
        try:
            # Stage: HTTP requests
            logger.info("Stage: HTTP requests - Fetching Feed XML", extra={"url": feed_url, "run_id": run.id})
            response = requests.get(feed_url, timeout=30)
            logger.info("Stage: HTTP response status code", extra={"url": feed_url, "status_code": response.status_code, "run_id": run.id})
            response.raise_for_status()
            feed_xml = response.text
        except Exception as exc:
            logger.error(
                "Stage: Source URL discovery failure",
                extra={
                    "source_url": feed_url,
                    "reason": f"Fetch feed error: {str(exc)}",
                    "run_id": run.id
                },
                exc_info=True
            )
            self.ing_repo.add_error(run.id, feed_url, "Fetch feed error", str(exc))
            self.ing_repo.update_counts(run.id, failed_records=1, errors=1)
            self.ing_repo.complete_run(run.id, completed_at=datetime.utcnow())
            return {"status": "failed", "reason": f"Fetch feed error: {str(exc)}"}

        # Stage: Feed parsing
        logger.info("Stage: Feed parsing initiated", extra={"run_id": run.id})
        try:
            import xml.etree.ElementTree as ET
            root = ET.fromstring(feed_xml)
            ns = {"atom": "http://www.w3.org/2005/Atom"}
            entries = root.findall(".//atom:entry", namespaces=ns)
            
            endpoints = []
            for entry in entries:
                for link in entry.findall("atom:link", namespaces=ns):
                    rel = link.attrib.get("rel")
                    href = link.attrib.get("href")
                    link_type = link.attrib.get("type")
                    if href and rel == "alternate" and (link_type == "application/xml" or link_type == "application/atom+xml" or "data.xml" in href):
                        rel_path = href.replace("https://www.legislation.gov.uk", "").replace("http://www.legislation.gov.uk", "")
                        endpoints.append(rel_path)
            
            logger.info("Stage: Source URL discovery complete", extra={"run_id": run.id, "discovered_count": len(endpoints)})
        except Exception as exc:
            logger.error(
                "Stage: Feed parsing failure",
                extra={
                    "source_url": feed_url,
                    "reason": f"Feed parsing error: {str(exc)}",
                    "run_id": run.id
                },
                exc_info=True
            )
            self.ing_repo.add_error(run.id, feed_url, "Feed parsing error", str(exc))
            self.ing_repo.update_counts(run.id, failed_records=1, errors=1)
            self.ing_repo.complete_run(run.id, completed_at=datetime.utcnow())
            return {"status": "failed", "reason": f"Feed parsing error: {str(exc)}"}

        self.ing_repo.update_counts(run.id, discovered_records=len(endpoints))

        for ep in endpoints:
            doc_url = f"{self.base_url}{ep}"
            try:
                res = self._ingest_single(ep, run.id)
                if res["status"] == "processed":
                    self.ing_repo.update_counts(run.id, successful_records=1, valid_records_stored=1, documents_processed=1)
                elif res["status"] == "unchanged":
                    self.ing_repo.update_counts(run.id, successful_records=1, unchanged=1, documents_processed=1)
                elif res["status"] == "skipped":
                    self.ing_repo.update_counts(run.id, skipped_records=1, records_skipped=1)
                else:
                    self.ing_repo.update_counts(run.id, failed_records=1, errors=1)
            except Exception as doc_exc:
                logger.error(
                    "Stage: Document ingestion failure",
                    extra={
                        "source_url": doc_url,
                        "reason": f"Exception during document ingest: {str(doc_exc)}",
                        "run_id": run.id
                    },
                    exc_info=True
                )
                self.ing_repo.add_error(run.id, doc_url, "Exception in ingest loop", str(doc_exc))
                self.ing_repo.update_counts(run.id, failed_records=1, errors=1)

        self.ing_repo.complete_run(run.id, completed_at=datetime.utcnow())
        return {"status": "completed", "run_id": run.id}
