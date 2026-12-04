"""One audit trail (Lakebase `workflow_state.audit`) shared by interactive and scheduled writes."""
from __future__ import annotations

import json
from typing import Any, Iterable

from .lakebase import Lakebase

DDL = """
CREATE SCHEMA IF NOT EXISTS audit;
CREATE TABLE IF NOT EXISTS audit.sf_write_log (
  id               BIGSERIAL PRIMARY KEY,
  ts               TIMESTAMPTZ NOT NULL DEFAULT now(),
  run_id           TEXT NOT NULL,
  source           TEXT NOT NULL,          -- interactive | scheduled
  workflow         TEXT NOT NULL,          -- retention_review | mqo_batch
  requested_by     TEXT,                   -- human requester (interactive) / job name (scheduled)
  approved_by      TEXT,
  service_identity TEXT NOT NULL,          -- Databricks SP that called Salesforce
  sf_user          TEXT,                   -- Salesforce integration user
  sobject          TEXT NOT NULL,
  operation        TEXT NOT NULL,          -- upsert | skip | delete
  external_id      TEXT,
  sf_id            TEXT,
  status           TEXT NOT NULL,          -- created | existing | skipped | failed | rolled_back
  error            TEXT,
  batch_id         TEXT,
  attempt          INT DEFAULT 1,
  latency_ms       INT,
  payload          JSONB
);
CREATE INDEX IF NOT EXISTS sf_write_log_run ON audit.sf_write_log(run_id);
CREATE INDEX IF NOT EXISTS sf_write_log_batch ON audit.sf_write_log(batch_id);
CREATE TABLE IF NOT EXISTS audit.access_log (
  id          BIGSERIAL PRIMARY KEY,
  ts          TIMESTAMPTZ NOT NULL DEFAULT now(),
  user_email  TEXT,
  action      TEXT NOT NULL,
  allowed     BOOLEAN NOT NULL,
  groups      TEXT[],
  reason      TEXT
);
"""

_COLS = (
    "run_id", "source", "workflow", "requested_by", "approved_by", "service_identity",
    "sf_user", "sobject", "operation", "external_id", "sf_id", "status", "error",
    "batch_id", "attempt", "latency_ms", "payload",
)


class AuditLog:
    def __init__(self, lakebase: Lakebase):
        self.lb = lakebase

    def record(self, rows: Iterable[dict[str, Any]]) -> None:
        rows = list(rows)
        if not rows:
            return
        sql = (f"INSERT INTO audit.sf_write_log ({', '.join(_COLS)}) "
               f"VALUES ({', '.join(['%s'] * len(_COLS))})")
        vals = []
        for r in rows:
            r = dict(r)
            if r.get("payload") is not None and not isinstance(r["payload"], str):
                r["payload"] = json.dumps(r["payload"], default=str)
            vals.append(tuple(r.get(c) for c in _COLS))
        with self.lb.connect() as conn, conn.cursor() as cur:
            cur.executemany(sql, vals)

    def created_in_batch(self, batch_id: str) -> list[dict[str, Any]]:
        with self.lb.connect() as conn, conn.cursor() as cur:
            cur.execute(
                """SELECT sobject, sf_id, external_id, run_id, source, workflow
                   FROM audit.sf_write_log
                   WHERE batch_id = %s AND status = 'created' AND sf_id IS NOT NULL
                     AND sf_id NOT IN (SELECT sf_id FROM audit.sf_write_log
                                       WHERE batch_id = %s AND status = 'rolled_back'
                                         AND sf_id IS NOT NULL)""",
                (batch_id, batch_id),
            )
            cols = [d.name for d in cur.description]
            return [dict(zip(cols, r)) for r in cur.fetchall()]

    def access(self, user_email: str | None, action: str, allowed: bool,
               groups: list[str], reason: str) -> None:
        try:
            with self.lb.connect() as conn, conn.cursor() as cur:
                cur.execute(
                    "INSERT INTO audit.access_log (user_email, action, allowed, groups, reason)"
                    " VALUES (%s, %s, %s, %s, %s)",
                    (user_email, action, allowed, groups, reason),
                )
        except Exception:
            pass
