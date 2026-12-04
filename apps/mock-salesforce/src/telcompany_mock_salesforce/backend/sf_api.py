"""MOCK Salesforce REST API (v61.0 shapes) backed by Lakebase.

Two layers of auth, like a real integration:
  1. Databricks Apps gateway: caller must hold CAN_USE on this app (only SP telcompany-sf-writer
     and the demo owner do). Identity arrives as X-Forwarded-Email / X-Forwarded-User.
  2. Salesforce session: /services/oauth2/token (client_credentials for the integration user's
     connected app) issues a session token sent as X-SFDC-Authorization on every data call.
"""
from __future__ import annotations

import json
import os
import time
from datetime import date
from typing import Any

from databricks.sdk import WorkspaceClient
from fastapi import APIRouter, Form, Header, HTTPException, Query, Request, Response
from psycopg.rows import dict_row

from telcompany_core import Lakebase

from .sfcore import SoqlError, compile_soql, issue_token, new_id, to_sf, verify_token

API = "/services/data/v61.0"
DAILY_LIMIT = 15000
INTEGRATION_USERNAME = "svc-integration@telcompany.sandbox"
INTEGRATION_USER_ID = "005Dn00000TcIntAAA"
REQUIRED = {"Task": ["Subject", "OwnerId"], "MQO__c": ["Prospect__c", "OwnerId"]}
LOCK_SIM_PREFIX = "Lockwood"  # first write of these records fails with UNABLE_TO_LOCK_ROW

router = APIRouter(tags=["salesforce"])
_lb: Lakebase | None = None


def lb() -> Lakebase:
    global _lb
    if _lb is None:
        _lb = Lakebase(WorkspaceClient(), os.environ["TC_LAKEBASE_ENDPOINT"],
                       os.environ.get("TC_PG_DATABASE", "mock_salesforce"))
    return _lb


def _secret() -> str:
    return os.environ["TC_SF_CLIENT_SECRET"]


def _caller(req: Request) -> str:
    return req.headers.get("X-Forwarded-Email") or req.headers.get("X-Forwarded-User") or "local"


def _session(req: Request, auth: str | None) -> dict[str, Any]:
    if not auth or not auth.startswith("Bearer "):
        raise HTTPException(401, [{"errorCode": "INVALID_SESSION_ID", "message": "Session expired or invalid"}])
    data = verify_token(_secret(), auth[7:])
    if not data:
        raise HTTPException(401, [{"errorCode": "INVALID_SESSION_ID", "message": "Session expired or invalid"}])
    return data


def _meter(resp: Response, req: Request, path: str, status: int, records: int, t0: float) -> None:
    with lb().connect() as conn, conn.cursor() as cur:
        cur.execute("""INSERT INTO sfdc.api_usage (day, calls) VALUES (%s, 1)
                       ON CONFLICT (day) DO UPDATE SET calls = sfdc.api_usage.calls + 1
                       RETURNING calls""", (date.today(),))
        used = cur.fetchone()[0]
        cur.execute("""INSERT INTO sfdc.api_log (caller, sf_user, method, path, status, records, latency_ms)
                       VALUES (%s, %s, %s, %s, %s, %s, %s)""",
                    (_caller(req), INTEGRATION_USERNAME, req.method, path, status, records,
                     int((time.perf_counter() - t0) * 1000)))
    resp.headers["Sforce-Limit-Info"] = f"api-usage={used}/{DAILY_LIMIT}"


# ------------------------------------------------------------------- oauth
@router.post("/services/oauth2/token")
def token(req: Request, resp: Response, grant_type: str = Form(...), client_id: str = Form(...),
          client_secret: str = Form(...)):
    t0 = time.perf_counter()
    if grant_type != "client_credentials" or client_id != os.environ["TC_SF_CLIENT_ID"] \
            or client_secret != _secret():
        raise HTTPException(400, {"error": "invalid_client", "error_description": "invalid client credentials"})
    tok = issue_token(_secret(), INTEGRATION_USERNAME, _caller(req))
    _meter(resp, req, "/services/oauth2/token", 200, 0, t0)
    return {"access_token": tok, "instance_url": str(req.base_url).rstrip("/"),
            "token_type": "Bearer", "username": INTEGRATION_USERNAME, "id": INTEGRATION_USER_ID,
            "issued_at": str(int(time.time() * 1000))}


# ------------------------------------------------------------------- query
@router.get(f"{API}/query")
def query(req: Request, resp: Response, q: str = Query(...),
          x_sfdc_authorization: str | None = Header(default=None)):
    t0 = time.perf_counter()
    _session(req, x_sfdc_authorization)
    try:
        _, sql, params, fields = compile_soql(q)
    except SoqlError as e:
        raise HTTPException(400, [{"errorCode": "MALFORMED_QUERY", "message": str(e)}])
    with lb().connect() as conn, conn.cursor(row_factory=dict_row) as cur:
        cur.execute(sql, params)
        rows = cur.fetchall()
    _meter(resp, req, f"{API}/query", 200, len(rows), t0)
    return {"totalSize": len(rows), "done": True, "records": [to_sf(r, fields) for r in rows]}


# ------------------------------------------------------------------- upsert
@router.patch(API + "/composite/sobjects/{sobject}/{key_field}")
async def composite_upsert(sobject: str, key_field: str, req: Request, resp: Response,
                           x_sfdc_authorization: str | None = Header(default=None)):
    t0 = time.perf_counter()
    _session(req, x_sfdc_authorization)
    if key_field != "External_Id__c":
        raise HTTPException(400, [{"errorCode": "INVALID_FIELD", "message": f"{key_field} is not an external id"}])
    body = await req.json()
    records = body.get("records", [])
    if len(records) > 200:
        raise HTTPException(400, [{"errorCode": "EXCEEDED_ID_LIMIT", "message": "record limit exceeded (200)"}])
    all_or_none = bool(body.get("allOrNone", False))
    caller = _caller(req)
    results: list[dict[str, Any]] = []
    with lb().connect(autocommit=False) as conn, conn.cursor(row_factory=dict_row) as cur:
        for rec in records:
            rec = {k: v for k, v in rec.items() if k != "attributes"}
            ext = rec.pop(key_field, None)
            missing = [f for f in REQUIRED.get(sobject, []) if not rec.get(f)]
            if not ext or missing:
                results.append({"id": None, "success": False, "created": False, "errors": [{
                    "statusCode": "REQUIRED_FIELD_MISSING",
                    "message": f"Required fields are missing: {missing or [key_field]}",
                    "fields": missing or [key_field]}]})
                continue
            flagged = any(str(v).startswith(LOCK_SIM_PREFIX) for v in rec.values())
            if flagged:
                cur.execute("INSERT INTO sfdc.lock_sim (external_id) VALUES (%s) ON CONFLICT DO NOTHING "
                            "RETURNING external_id", (ext,))
                if cur.fetchone():
                    results.append({"id": None, "success": False, "created": False, "errors": [{
                        "statusCode": "UNABLE_TO_LOCK_ROW",
                        "message": "unable to obtain exclusive access to this record", "fields": []}]})
                    continue
            cur.execute("SELECT id, fields FROM sfdc.sobject_record WHERE sobject = %s AND external_id = %s "
                        "AND NOT is_deleted", (sobject, ext))
            row = cur.fetchone()
            if row:
                merged = {**(row["fields"] or {}), **rec}
                cur.execute("UPDATE sfdc.sobject_record SET fields = %s, last_modified_date = now() "
                            "WHERE id = %s", (json.dumps(merged), row["id"]))
                results.append({"id": row["id"], "success": True, "created": False, "errors": []})
            else:
                sid = new_id(sobject)
                cur.execute("INSERT INTO sfdc.sobject_record (id, sobject, external_id, fields, created_by) "
                            "VALUES (%s, %s, %s, %s, %s)", (sid, sobject, ext, json.dumps(rec), caller))
                results.append({"id": sid, "success": True, "created": True, "errors": []})
        if all_or_none and not all(r["success"] for r in results):
            conn.rollback()
            results = [{"id": None, "success": False, "created": False,
                        "errors": r["errors"] or [{"statusCode": "ALL_OR_NONE_OPERATION_ROLLED_BACK",
                                                    "message": "Record rolled back because not all records were valid"}]}
                       for r in results]
        else:
            conn.commit()
    _meter(resp, req, f"{API}/composite/sobjects/{sobject}", 200, len(records), t0)
    return results


# ------------------------------------------------------------------- delete
@router.delete(f"{API}/composite/sobjects")
def composite_delete(req: Request, resp: Response, ids: str = Query(...), allOrNone: str = "false",
                     x_sfdc_authorization: str | None = Header(default=None)):
    t0 = time.perf_counter()
    _session(req, x_sfdc_authorization)
    id_list = [i for i in ids.split(",") if i][:200]
    out = []
    with lb().connect() as conn, conn.cursor() as cur:
        for i in id_list:
            cur.execute("UPDATE sfdc.sobject_record SET is_deleted = true, last_modified_date = now() "
                        "WHERE id = %s AND NOT is_deleted RETURNING id", (i,))
            ok = cur.fetchone() is not None
            out.append({"id": i, "success": ok, "errors": [] if ok else [
                {"statusCode": "ENTITY_IS_DELETED", "message": "entity is deleted or not found"}]})
    _meter(resp, req, f"{API}/composite/sobjects", 200, len(id_list), t0)
    return out


@router.get(f"{API}/limits")
def limits(req: Request, x_sfdc_authorization: str | None = Header(default=None)):
    _session(req, x_sfdc_authorization)
    with lb().connect() as conn, conn.cursor() as cur:
        cur.execute("SELECT calls FROM sfdc.api_usage WHERE day = %s", (date.today(),))
        r = cur.fetchone()
    used = r[0] if r else 0
    return {"DailyApiRequests": {"Max": DAILY_LIMIT, "Remaining": DAILY_LIMIT - used}}
