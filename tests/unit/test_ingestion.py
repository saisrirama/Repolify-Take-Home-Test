import pytest
from unittest.mock import MagicMock, patch
from src.services.ingestion import IngestionService

VALID_XML = """<?xml version="1.0" encoding="utf-8"?>
<Legislation xmlns="http://www.legislation.gov.uk/namespaces/legislation"
             xmlns:dc="http://purl.org/dc/elements/1.1/"
             xmlns:ukm="http://www.legislation.gov.uk/namespaces/metadata"
             DocumentURI="http://www.legislation.gov.uk/ukpga/2024/15"
             IdURI="http://www.legislation.gov.uk/id/ukpga/2024/15">
    <Metadata xmlns="http://www.legislation.gov.uk/namespaces/metadata">
        <dc:identifier>http://www.legislation.gov.uk/ukpga/2024/15</dc:identifier>
        <dc:title>Media Act 2024</dc:title>
        <PrimaryMetadata>
            <DocumentClassification>
                <DocumentMainType Value="UnitedKingdomPublicGeneralAct"/>
                <DocumentStatus Value="revised"/>
            </DocumentClassification>
            <EnactmentDate Date="2024-05-24"/>
        </PrimaryMetadata>
        <dc:modified>2026-01-16</dc:modified>
    </Metadata>
    <Primary>
        <Body>
            <P1group>
                <Title>Reports on the fulfilment of the public service remit</Title>
                <P1>
                    <Pnumber>1</Pnumber>
                    <Text>Section 264 of the Communications Act 2003 is amended as follows.</Text>
                </P1>
            </P1group>
        </Body>
    </Primary>
</Legislation>
"""

MISSING_IDENTIFIER_XML = """<?xml version="1.0" encoding="utf-8"?>
<Legislation xmlns="http://www.legislation.gov.uk/namespaces/legislation"
             xmlns:dc="http://purl.org/dc/elements/1.1/">
    <Metadata>
        <dc:title>Media Act 2024</dc:title>
    </Metadata>
</Legislation>
"""

MISSING_TITLE_XML = """<?xml version="1.0" encoding="utf-8"?>
<Legislation xmlns="http://www.legislation.gov.uk/namespaces/legislation"
             xmlns:dc="http://purl.org/dc/elements/1.1/">
    <Metadata>
        <dc:identifier>http://www.legislation.gov.uk/ukpga/2024/15</dc:identifier>
    </Metadata>
</Legislation>
"""

MALFORMED_XML = """<?xml version="1.0" encoding="utf-8"?>
<Legislation>
    <Metadata>
        <dc:title>Media Act 2024
    </Metadata>
</Legislation>
"""

@pytest.fixture
def mock_repos():
    db = MagicMock()
    leg_repo = MagicMock()
    ing_repo = MagicMock()
    change_repo = MagicMock()
    
    # Mock create_run to return a mock run object
    mock_run = MagicMock()
    mock_run.id = 42
    ing_repo.create_run.return_value = mock_run
    
    return db, leg_repo, ing_repo, change_repo

def test_successful_parsing(mock_repos):
    db, leg_repo, ing_repo, change_repo = mock_repos
    svc = IngestionService(db, leg_repo, ing_repo, change_repo)
    
    parsed = svc._parse_legislation(VALID_XML)
    assert parsed["identifier"] == "ukpga/2024/15"
    assert parsed["title"] == "Media Act 2024"
    assert parsed["type"] == "UnitedKingdomPublicGeneralAct"
    assert parsed["status"] == "revised"
    assert parsed["enacted"] == "2024-05-24"
    assert parsed["updated"] == "2026-01-16"
    assert len(parsed["sections"]) == 1
    assert parsed["sections"][0]["number"] == "1"
    assert parsed["sections"][0]["heading"] == "Reports on the fulfilment of the public service remit"
    assert parsed["sections"][0]["content"] == "Section 264 of the Communications Act 2003 is amended as follows."

@patch("src.services.ingestion.requests.get")
def test_successful_ingestion_new(mock_get, mock_repos):
    db, leg_repo, ing_repo, change_repo = mock_repos
    mock_response = MagicMock()
    mock_response.text = VALID_XML
    mock_response.raise_for_status = MagicMock()
    mock_get.return_value = mock_response
    
    leg_repo.get_by_identifier.return_value = None
    
    svc = IngestionService(db, leg_repo, ing_repo, change_repo)
    result = svc.ingest("/ukpga/2024/15/data.xml")
    
    assert result == {"status": "processed"}
    ing_repo.create_run.assert_called_once()
    ing_repo.update_counts.assert_called_with(42, valid_records_stored=1, documents_processed=1)
    ing_repo.complete_run.assert_called_once()
    leg_repo.create_legislation.assert_called_once()

@patch("src.services.ingestion.requests.get")
def test_missing_identifier(mock_get, mock_repos):
    db, leg_repo, ing_repo, change_repo = mock_repos
    mock_response = MagicMock()
    mock_response.text = MISSING_IDENTIFIER_XML
    mock_get.return_value = mock_response
    
    svc = IngestionService(db, leg_repo, ing_repo, change_repo)
    result = svc.ingest("/ukpga/2024/15/data.xml")
    
    assert result["status"] == "skipped"
    assert "identifier" in result["reason"]
    ing_repo.update_counts.assert_called_with(42, records_skipped=1)
    leg_repo.create_legislation.assert_not_called()

@patch("src.services.ingestion.requests.get")
def test_missing_title(mock_get, mock_repos):
    db, leg_repo, ing_repo, change_repo = mock_repos
    mock_response = MagicMock()
    mock_response.text = MISSING_TITLE_XML
    mock_get.return_value = mock_response
    
    svc = IngestionService(db, leg_repo, ing_repo, change_repo)
    result = svc.ingest("/ukpga/2024/15/data.xml")
    
    assert result["status"] == "skipped"
    assert "title" in result["reason"]
    ing_repo.update_counts.assert_called_with(42, records_skipped=1)
    leg_repo.create_legislation.assert_not_called()

@patch("src.services.ingestion.requests.get")
def test_malformed_xml(mock_get, mock_repos):
    db, leg_repo, ing_repo, change_repo = mock_repos
    mock_response = MagicMock()
    mock_response.text = MALFORMED_XML
    mock_get.return_value = mock_response
    
    svc = IngestionService(db, leg_repo, ing_repo, change_repo)
    result = svc.ingest("/ukpga/2024/15/data.xml")
    
    assert result["status"] == "failed"
    assert "parsing" in result["reason"].lower()
    ing_repo.update_counts.assert_called_with(42, parsing_errors=1, errors=1)
    leg_repo.create_legislation.assert_not_called()

from tenacity import RetryError

@patch("src.services.ingestion.requests.get")
def test_failed_ingestion_scenario(mock_get, mock_repos):
    db, leg_repo, ing_repo, change_repo = mock_repos
    mock_get.side_effect = Exception("Network Timeout")
    
    svc = IngestionService(db, leg_repo, ing_repo, change_repo)
    with pytest.raises(RetryError):
        svc.ingest("/ukpga/2024/15/data.xml")
        
    ing_repo.update_counts.assert_called_with(42, errors=1)
    leg_repo.create_legislation.assert_not_called()
