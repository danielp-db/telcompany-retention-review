"""Salesforce-shaped primitives for the MOCK sandbox: 18-char Ids, signed session tokens, SOQL subset."""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import re
import secrets
import time
from typing import Any

KEY_PREFIX = {"Task": "00T", "MQO__c": "a0M", "User": "005", "Account": "001"}
_B62 = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz"
_CHK = "ABCDEFGHIJKLMNOPQRSTUVWXYZ012345"


def new_id(sobject: str) -> str:
    """15-char id + the real Salesforce 3-char case-safe checksum = 18 chars."""
    base = KEY_PREFIX.get(sobject, "a0X") + "Dn" + "".join(secrets.choice(_B62) for _ in range(10))
    suffix = ""
    for i in range(3):
        chunk = base[i * 5:(i + 1) * 5]
        bits = sum(1 << j for j, ch in enumerate(chunk) if ch.isupper())
        suffix += _CHK[bits]
    return base + suffix


# ---------------------------------------------------------------- session tokens
def issue_token(secret: str, username: str, caller: str | None, ttl_s: int = 7200) -> str:
    payload = base64.urlsafe_b64encode(json.dumps(
        {"u": username, "c": caller, "exp": int(time.time()) + ttl_s}).encode()).decode()
    sig = hmac.new(secret.encode(), payload.encode(), hashlib.sha256).hexdigest()[:32]
    return f"00DDn0000TC!{payload}.{sig}"


def verify_token(secret: str, token: str) -> dict[str, Any] | None:
    try:
        body = token.split("!", 1)[1]
        payload, sig = body.rsplit(".", 1)
        good = hmac.new(secret.encode(), payload.encode(), hashlib.sha256).hexdigest()[:32]
        if not hmac.compare_digest(sig, good):
            return None
        data = json.loads(base64.urlsafe_b64decode(payload.encode()))
        return data if data["exp"] > time.time() else None
    except Exception:
        return None


# ---------------------------------------------------------------- SOQL subset
_SOQL = re.compile(
    r"^\s*SELECT\s+(?P<fields>.+?)\s+FROM\s+(?P<obj>\w+)"
    r"(?:\s+WHERE\s+(?P<where>.+?))?"
    r"(?:\s+ORDER\s+BY\s+(?P<order>\w+)(?:\s+(?P<dir>ASC|DESC))?)?"
    r"(?:\s+LIMIT\s+(?P<limit>\d+))?\s*$",
    re.IGNORECASE | re.DOTALL,
)
_COND = re.compile(r"^\s*(\w+)\s*(=|!=|IN)\s*(.+?)\s*$", re.IGNORECASE | re.DOTALL)


class SoqlError(ValueError):
    pass


def _col(field: str) -> str:
    if field.lower() == "id":
        return "id"
    if field == "External_Id__c":
        return "external_id"
    if field == "CreatedDate":
        return "created_date"
    if field == "LastModifiedDate":
        return "last_modified_date"
    if not re.fullmatch(r"\w+", field):
        raise SoqlError(f"bad field {field}")
    return f"fields->>'{field}'"


def _vals(raw: str) -> list[str]:
    return [m.group(1).replace("\\'", "'") for m in re.finditer(r"'((?:[^'\\]|\\.)*)'", raw)]


def compile_soql(q: str) -> tuple[str, str, list[Any], list[str]]:
    """-> (sobject, sql, params, selected fields)."""
    m = _SOQL.match(q)
    if not m:
        raise SoqlError("MALFORMED_QUERY: only SELECT ... FROM ... [WHERE a = 'x' AND b IN (...)] "
                        "[ORDER BY f] [LIMIT n] is supported by the mock")
    obj = m.group("obj")
    fields = [f.strip() for f in m.group("fields").split(",")]
    where = ["sobject = %s", "NOT is_deleted"]
    params: list[Any] = [obj]
    if m.group("where"):
        for cond in re.split(r"\s+AND\s+", m.group("where"), flags=re.IGNORECASE):
            c = _COND.match(cond)
            if not c:
                raise SoqlError(f"MALFORMED_QUERY near: {cond}")
            f, op, raw = c.group(1), c.group(2).upper(), c.group(3)
            vals = _vals(raw)
            if op == "IN":
                if not vals:
                    where.append("false")
                    continue
                where.append(f"{_col(f)} = ANY(%s)")
                params.append(vals)
            else:
                where.append(f"{_col(f)} {'=' if op == '=' else '<>'} %s")
                params.append(vals[0] if vals else raw.strip())
    sql = f"SELECT id, sobject, external_id, fields, created_date, last_modified_date, created_by " \
          f"FROM sfdc.sobject_record WHERE {' AND '.join(where)}"
    if m.group("order"):
        sql += f" ORDER BY {_col(m.group('order'))} {(m.group('dir') or 'ASC').upper()}"
    sql += f" LIMIT {min(int(m.group('limit') or 2000), 2000)}"
    return obj, sql, params, fields


def to_sf(row: dict[str, Any], fields: list[str] | None = None) -> dict[str, Any]:
    full = {"Id": row["id"], "External_Id__c": row["external_id"], **(row["fields"] or {}),
            "CreatedDate": row["created_date"].isoformat() if row.get("created_date") else None,
            "LastModifiedDate": row["last_modified_date"].isoformat() if row.get("last_modified_date") else None,
            "CreatedById": row.get("created_by")}
    out = {"attributes": {"type": row["sobject"],
                          "url": f"/services/data/v61.0/sobjects/{row['sobject']}/{row['id']}"}}
    if fields:
        for f in fields:
            out[f] = full.get("Id" if f.lower() == "id" else f)
    else:
        out.update(full)
    return out
