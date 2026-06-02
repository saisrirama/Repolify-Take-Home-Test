# API Test Payloads

Complete request/response examples for every endpoint of the Legislation Intelligence Platform.
All responses below are captured from a live running instance.

> **Base URL:** `http://localhost:8000`
> **Content-Type for POST requests:** `application/json`

---

## Table of Contents

1. [Health Check](#health-check)
2. [Legislation — List All](#legislation--list-all)
3. [Legislation — Get by Identifier](#legislation--get-by-identifier)
4. [Legislation — Get Sections](#legislation--get-sections)
5. [Legislation — Get History](#legislation--get-history)
6. [Search](#search)
7. [Context (RAG)](#context-rag)
8. [Ingestion Runs — Trigger (Feed)](#ingestion-runs--trigger-feed)
9. [Ingestion Runs — Trigger (Single Endpoint)](#ingestion-runs--trigger-single-endpoint)
10. [Ingestion Runs — List](#ingestion-runs--list)
11. [Ingestion Runs — Latest](#ingestion-runs--latest)
12. [Ingestion Runs — Get Errors](#ingestion-runs--get-errors)
13. [Error Responses](#error-responses)

---

## Health Check

### Request

```http
GET /health
```

### Response — `200 OK`

```json
{
    "status": "healthy",
    "database": "connected",
    "version": "1.0.0"
}
```

### Postman

```
Method: GET
URL: {{base_url}}/health
```

---

## Legislation — List All

Returns a paginated list of all ingested legislation records.

### Request

```http
GET /legislation
```

Optional query parameters:
- `skip` (int, default `0`) — number of records to skip
- `limit` (int, default `100`) — maximum records to return

### Request — with pagination

```http
GET /legislation?skip=0&limit=5
```

### Response — `200 OK`

```json
[
    {
        "identifier": "ukpga/2024/15",
        "title": "Media Act 2024",
        "type": "UnitedKingdomPublicGeneralAct",
        "status": "revised",
        "dates": {
            "enacted": "2024-05-24",
            "last_updated": "2026-01-16"
        }
    },
    {
        "identifier": "uksi/2026/573",
        "title": "The Civil Legal Aid (Procedure) (Amendment) Regulations 2026",
        "type": "UnitedKingdomStatutoryInstrument",
        "status": "final",
        "dates": {
            "enacted": "2026-06-01",
            "last_updated": "2026-06-02"
        }
    },
    {
        "identifier": "uksi/2026/566",
        "title": "The Greenhouse Gas Emissions Trading Scheme (Lime Benchmark) (England) Order 2026",
        "type": "UnitedKingdomStatutoryInstrument",
        "status": "final",
        "dates": {
            "enacted": "2026-05-29",
            "last_updated": "2026-06-02"
        }
    },
    {
        "identifier": "uksi/2026/570",
        "title": "The Publication of Information About Tax Avoidance Schemes (Legally Privileged Communications Declarations) Regulations 2026",
        "type": "UnitedKingdomStatutoryInstrument",
        "status": "final",
        "dates": {
            "enacted": "2026-06-01",
            "last_updated": "2026-06-02"
        }
    },
    {
        "identifier": "uksi/2026/571",
        "title": "The Housing Health and Safety Rating System (England) (Amendment) Regulations 2026",
        "type": "UnitedKingdomStatutoryInstrument",
        "status": "final",
        "dates": {
            "enacted": "2026-06-01",
            "last_updated": "2026-06-02"
        }
    }
]
```

### Postman

```
Method: GET
URL: {{base_url}}/legislation
Params:
  skip: 0
  limit: 100
```

---

## Legislation — Get by Identifier

Retrieve a single legislation item by its identifier (`{type}/{year}/{number}`).

### Request

```http
GET /legislation/ukpga/2024/15
```

### Response — `200 OK`

```json
{
    "identifier": "ukpga/2024/15",
    "title": "Media Act 2024",
    "type": "UnitedKingdomPublicGeneralAct",
    "status": "revised",
    "dates": {
        "enacted": "2024-05-24",
        "last_updated": "2026-01-16"
    }
}
```

### Response — `404 Not Found`

```json
{
    "detail": "Legislation not found"
}
```

### Response — `400 Bad Request` (invalid identifier format)

```json
{
    "detail": "Invalid identifier format"
}
```

### Postman

```
Method: GET
URL: {{base_url}}/legislation/ukpga/2024/15
```

---

## Legislation — Get Sections

Returns all parsed sections of a legislation item.

### Request

```http
GET /legislation/ukpga/2024/15/sections
```

### Response — `200 OK`

```json
{
    "identifier": "ukpga/2024/15",
    "sections": [
        {
            "section_number": "1",
            "heading": "Public service remit for television in the United Kingdom",
            "content": "Section 264 of the Communications Act 2003 (public service remit for television in the United Kingdom) is amended as follows.\nFor subsection (4) substitute—\nThe public service remit for television in the United Kingdom is the provision of a range of high quality audiovisual content that—\nserves the public interest by informing, educating and entertaining members of the public in the United Kingdom,\nconsists of or includes qualifying audiovisual content,\nis provided using a range of different services and means of delivery (including, in particular, the internet), and\nincludes content which meets the needs and interests of people across the United Kingdom, including in particular people living in Scotland, Wales and Northern Ireland.\n..."
        },
        {
            "section_number": "8",
            "heading": "Quotas: independent productions",
            "content": "Section 277 of the Communications Act 2003 (programming quotas for independent productions) is amended as follows.\n..."
        }
    ]
}
```

> **Note:** Sections contain the full extracted legislative text. Responses can be large for Acts with many provisions.

### Response — `404 Not Found`

```json
{
    "detail": "Legislation not found"
}
```

### Postman

```
Method: GET
URL: {{base_url}}/legislation/ukpga/2024/15/sections
```

---

## Legislation — Get History

Returns the change history for a given legislation item (populated when the same document is re-ingested with updated content).

### Request

```http
GET /legislation/ukpga/2024/15/history
```

### Response — `200 OK`

```json
{
    "identifier": "ukpga/2024/15",
    "change_history": []
}
```

When changes exist, entries will look like:

```json
{
    "identifier": "ukpga/2024/15",
    "change_history": [
        {
            "date": "2026-06-02",
            "type": "update",
            "description": "Content updated for ukpga/2024/15"
        }
    ]
}
```

### Response — `404 Not Found`

```json
{
    "detail": "Legislation not found"
}
```

### Postman

```
Method: GET
URL: {{base_url}}/legislation/ukpga/2024/15/history
```

---

## Search

Keyword search across legislation titles. Returns results with a simple relevance score (fraction of search terms matched in the title).

### Request

```http
GET /search?q=legal+aid
```

### Response — `200 OK`

```json
{
    "query": "legal aid",
    "results": [
        {
            "identifier": "uksi/2026/573",
            "title": "The Civil Legal Aid (Procedure) (Amendment) Regulations 2026",
            "relevance": 1.0
        }
    ]
}
```

### Request — greenhouse gas example

```http
GET /search?q=greenhouse+gas
```

### Response — `200 OK`

```json
{
    "query": "greenhouse gas",
    "results": [
        {
            "identifier": "uksi/2026/566",
            "title": "The Greenhouse Gas Emissions Trading Scheme (Lime Benchmark) (England) Order 2026",
            "relevance": 1.0
        }
    ]
}
```

### Request — empty query

```http
GET /search?q=
```

### Response — `200 OK` (empty)

```json
{
    "query": "",
    "results": []
}
```

### Postman

```
Method: GET
URL: {{base_url}}/search
Params:
  q: legal aid
```

---

## Context (RAG)

Returns relevant legislation content for AI/RAG retrieval. Falls back to section-level full-text search when no chunk index exists.

### Request

```http
GET /context?q=broadcasting
```

### Response — `200 OK`

```json
{
    "query": "broadcasting",
    "context": [
        {
            "source": "Media Act 2024",
            "content": "Section 98 of the Broadcasting Act 1996 (categories of service) is amended as follows. For subsections (1) and (2) substitute— For the purposes of this Part, relevant services are divided into two categories as follows— those relevant services which for the time being fall within subsection (1A) or (2A), and all other relevant services. ..."
        },
        {
            "source": "Media Act 2024",
            "content": "Section 99 of the Broadcasting Act 1996 (contract for exclusive right to televise listed event to be void) is amended as set out in subsections (2) and (3). ..."
        }
    ]
}
```

### Request — empty query

```http
GET /context?q=
```

### Response — `200 OK` (empty)

```json
{
    "query": "",
    "context": []
}
```

### Postman

```
Method: GET
URL: {{base_url}}/context
Params:
  q: broadcasting
```

---

## Ingestion Runs — Trigger (Feed)

Triggers a new ingestion run by fetching and processing documents from the `legislation.gov.uk` new data Atom feed. This is the default behaviour when neither `feed_url` nor `endpoint` is provided.

### Request

```http
POST /runs
Content-Type: application/json

{}
```

Optionally specify a custom feed URL:

```http
POST /runs
Content-Type: application/json

{
    "feed_url": "https://www.legislation.gov.uk/new/data.feed"
}
```

### Response — `200 OK`

```json
{
    "status": "completed",
    "run_id": 36
}
```

Use the returned `run_id` with `GET /runs/{run_id}/errors` for debugging.

### Postman

```
Method: POST
URL: {{base_url}}/runs
Headers:
  Content-Type: application/json
Body (raw JSON):
  {}
```

---

## Ingestion Runs — Trigger (Single Endpoint)

Triggers ingestion of a single legislation document by specifying its XML endpoint path on legislation.gov.uk.

### Request

```http
POST /runs
Content-Type: application/json

{
    "endpoint": "/ukpga/2024/15/data.xml"
}
```

### Response — `200 OK` (document already exists, content unchanged)

```json
{
    "status": "unchanged"
}
```

### Response — `200 OK` (new document created)

```json
{
    "status": "processed",
    "action": "created"
}
```

### Response — `200 OK` (existing document updated)

```json
{
    "status": "processed",
    "action": "updated"
}
```

### Postman

```
Method: POST
URL: {{base_url}}/runs
Headers:
  Content-Type: application/json
Body (raw JSON):
  {
      "endpoint": "/ukpga/2024/15/data.xml"
  }
```

---

## Ingestion Runs — List

Returns a paginated list of all ingestion runs, most recent first.

### Request

```http
GET /runs?limit=2
```

### Response — `200 OK`

```json
[
    {
        "run_id": 36,
        "started_at": "2026-06-02 21:04:18.501221+00:00",
        "completed_at": "2026-06-02 21:04:21.906220+00:00",
        "documents_processed": 11,
        "updates_detected": 0,
        "unchanged": 0,
        "errors": 0,
        "valid_records_stored": 11,
        "records_skipped": 0,
        "parsing_errors": 0,
        "discovered_records": 11,
        "successful_records": 11,
        "skipped_records": 0,
        "failed_records": 0,
        "error_details": []
    },
    {
        "run_id": 6,
        "started_at": "2026-06-02 20:54:24.354456+00:00",
        "completed_at": "2026-06-02 20:54:24.370355+00:00",
        "documents_processed": 0,
        "updates_detected": 0,
        "unchanged": 0,
        "errors": 1,
        "valid_records_stored": 0,
        "records_skipped": 0,
        "parsing_errors": 1,
        "discovered_records": 0,
        "successful_records": 0,
        "skipped_records": 0,
        "failed_records": 0,
        "error_details": []
    }
]
```

### Metrics Field Reference

| Field | Description |
|---|---|
| `discovered_records` | Documents found in the feed |
| `documents_processed` | Documents successfully processed (created or updated) |
| `valid_records_stored` | Documents persisted as new records |
| `unchanged` | Documents found but skipped (no content change) |
| `skipped_records` | Documents skipped due to validation failure |
| `failed_records` | Documents that raised an exception during processing |
| `parsing_errors` | Count of XML parsing failures |
| `errors` | Total error count (all types) |
| `error_details` | List of structured error objects (see `/runs/{run_id}/errors`) |

### Postman

```
Method: GET
URL: {{base_url}}/runs
Params:
  skip: 0
  limit: 100
```

---

## Ingestion Runs — Latest

Returns the most recent ingestion run summary.

### Request

```http
GET /runs/latest
```

### Response — `200 OK`

```json
{
    "run_id": 36,
    "started_at": "2026-06-02 21:04:18.501221+00:00",
    "completed_at": "2026-06-02 21:04:21.906220+00:00",
    "documents_processed": 11,
    "updates_detected": 0,
    "unchanged": 0,
    "errors": 0,
    "valid_records_stored": 11,
    "records_skipped": 0,
    "parsing_errors": 0,
    "discovered_records": 11,
    "successful_records": 11,
    "skipped_records": 0,
    "failed_records": 0,
    "error_details": []
}
```

### Response — `404 Not Found` (no runs yet)

```json
{
    "detail": "No ingestion runs found"
}
```

### Postman

```
Method: GET
URL: {{base_url}}/runs/latest
```

---

## Ingestion Runs — Get Errors

Returns structured error details for a specific ingestion run. Useful for debugging failed or skipped documents.

### Request

```http
GET /runs/36/errors
```

### Response — `200 OK` (no errors)

```json
{
    "run_id": 36,
    "error_details": []
}
```

### Response — `200 OK` (with errors)

```json
{
    "run_id": 5,
    "error_details": [
        {
            "url": "https://www.legislation.gov.uk/uksi/2026/999/made/data.xml",
            "reason": "XML parsing exception",
            "exception": "syntax error: line 1, column 0",
            "timestamp": "2026-06-02 20:54:24.123456"
        },
        {
            "url": "https://www.legislation.gov.uk/uksi/2026/998/made/data.xml",
            "reason": "Validation failure",
            "exception": "Missing or unknown identifier",
            "timestamp": "2026-06-02 20:54:24.234567"
        }
    ]
}
```

### Response — `404 Not Found`

```json
{
    "detail": "Ingestion run not found"
}
```

### Postman

```
Method: GET
URL: {{base_url}}/runs/36/errors
```

---

## Error Responses

### `400 Bad Request` — Invalid identifier format

Returned when a legislation identifier does not match the expected pattern `{type}/{year}/{number}` (e.g. `ukpga/2024/15`).

```http
GET /legislation/INVALID/abc/xyz
```

```json
{
    "detail": "Invalid identifier format"
}
```

### `404 Not Found` — Legislation not found

```http
GET /legislation/ukpga/2000/99
```

```json
{
    "detail": "Legislation not found"
}
```

### `404 Not Found` — Ingestion run not found

```http
GET /runs/9999/errors
```

```json
{
    "detail": "Ingestion run not found"
}
```

### `404 Not Found` — No ingestion runs exist

```http
GET /runs/latest
```

```json
{
    "detail": "No ingestion runs found"
}
```

---

## Postman Collection — Environment Variables

Set these in your Postman environment:

| Variable | Value |
|---|---|
| `base_url` | `http://localhost:8000` |

---

## Quick Test Sequence (curl)

Run these in order to verify a fresh deployment:

```bash
# 1. Health check
curl http://localhost:8000/health

# 2. Trigger feed ingestion
curl -X POST http://localhost:8000/runs \
  -H "Content-Type: application/json" \
  -d '{}'

# 3. Check ingestion results
curl http://localhost:8000/runs/latest

# 4. List all ingested legislation
curl http://localhost:8000/legislation

# 5. Get a specific item
curl http://localhost:8000/legislation/ukpga/2024/15

# 6. Get sections of an item
curl http://localhost:8000/legislation/ukpga/2024/15/sections

# 7. Get change history
curl http://localhost:8000/legislation/ukpga/2024/15/history

# 8. Search by keyword
curl "http://localhost:8000/search?q=greenhouse+gas"

# 9. RAG context retrieval
curl "http://localhost:8000/context?q=broadcasting"

# 10. Check run errors (replace 36 with your run_id)
curl http://localhost:8000/runs/36/errors
```
