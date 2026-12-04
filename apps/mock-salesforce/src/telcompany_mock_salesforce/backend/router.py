"""Record-browser API for the mock Salesforce UI (under /api)."""
from __future__ import annotations

from datetime import date
from typing import Any

from psycopg.rows import dict_row

from .core import create_router
from .models import VersionOut
from .sf_api import DAILY_LIMIT, lb
from .sfcore import to_sf

router = create_router()


@router.get("/version", response_model=VersionOut, operation_id="version")
async def version():
    return VersionOut.from_metadata()


@router.get("/summary", operation_id="summary")
def summary() -> dict[str, Any]:
    with lb().connect() as conn, conn.cursor(row_factory=dict_row) as cur:
        cur.execute("""SELECT sobject,
                              count(*) FILTER (WHERE NOT is_deleted) AS live,
                              count(*) FILTER (WHERE is_deleted) AS deleted
                       FROM sfdc.sobject_record GROUP BY 1 ORDER BY 1""")
        objs = cur.fetchall()
        cur.execute("SELECT calls FROM sfdc.api_usage WHERE day = %s", (date.today(),))
        r = cur.fetchone()
    return {"org": "Telcompany UAT Sandbox (MOCK)", "api_version": "v61.0",
            "objects": objs, "api_usage": {"used": r["calls"] if r else 0, "max": DAILY_LIMIT}}


@router.get("/records", operation_id="records")
def records(sobject: str = "Task", include_deleted: bool = False, limit: int = 200) -> dict[str, Any]:
    with lb().connect() as conn, conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            f"""SELECT id, sobject, external_id, fields, created_date, last_modified_date, created_by, is_deleted
                FROM sfdc.sobject_record WHERE sobject = %s {'' if include_deleted else 'AND NOT is_deleted'}
                ORDER BY created_date DESC LIMIT %s""", (sobject, min(limit, 1000)))
        rows = cur.fetchall()
    out = []
    for r in rows:
        rec = to_sf(r)
        rec["IsDeleted"] = r["is_deleted"]
        out.append(rec)
    return {"sobject": sobject, "records": out}


@router.get("/api-log", operation_id="apiLog")
def api_log(limit: int = 100) -> dict[str, Any]:
    with lb().connect() as conn, conn.cursor(row_factory=dict_row) as cur:
        cur.execute("""SELECT ts, caller, sf_user, method, path, status, records, latency_ms
                       FROM sfdc.api_log ORDER BY ts DESC LIMIT %s""", (min(limit, 500),))
        rows = cur.fetchall()
    return {"calls": [{**r, "ts": r["ts"].isoformat()} for r in rows]}
