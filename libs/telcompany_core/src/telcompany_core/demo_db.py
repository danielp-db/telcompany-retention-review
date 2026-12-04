"""Lakebase DDL, seed data and grants (run by the Setup / Reset jobs as the project owner)."""
from __future__ import annotations

import json

from .audit import DDL as AUDIT_DDL

WORKFLOW_DDL = """
CREATE SCHEMA IF NOT EXISTS rr;   -- run registry for the operator view
CREATE SCHEMA IF NOT EXISTS lg;   -- LangGraph checkpointer tables (created by the app SP)
CREATE TABLE IF NOT EXISTS rr.runs (
  run_id        TEXT PRIMARY KEY,
  thread_id     TEXT,
  workflow      TEXT NOT NULL,             -- retention_review | mqo_batch
  source        TEXT NOT NULL,             -- interactive | scheduled
  status        TEXT NOT NULL,
  current_step  TEXT,
  requested_by  TEXT,
  request_text  TEXT,
  spec          JSONB,
  approver      TEXT,
  summary       JSONB,
  error         TEXT,
  trace_ids     TEXT[] DEFAULT '{}',
  sf_query_ids  TEXT[] DEFAULT '{}',
  sf_record_ids TEXT[] DEFAULT '{}',
  tokens_in     INT DEFAULT 0,
  tokens_out    INT DEFAULT 0,
  est_cost_usd  NUMERIC(12,5) DEFAULT 0,
  created_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
  completed_at  TIMESTAMPTZ
);
CREATE INDEX IF NOT EXISTS runs_status ON rr.runs(status);
CREATE TABLE IF NOT EXISTS rr.step_events (
  id           BIGSERIAL PRIMARY KEY,
  run_id       TEXT NOT NULL,
  step         TEXT NOT NULL,
  status       TEXT NOT NULL,              -- ok | failed | blocked | waiting | skipped
  started_at   TIMESTAMPTZ NOT NULL,
  ended_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
  latency_ms   INT,
  tokens_in    INT DEFAULT 0,
  tokens_out   INT DEFAULT 0,
  est_cost_usd NUMERIC(12,5) DEFAULT 0,
  detail       JSONB
);
CREATE INDEX IF NOT EXISTS step_events_run ON rr.step_events(run_id);
CREATE TABLE IF NOT EXISTS rr.recommendations (
  run_id        TEXT NOT NULL,
  account_id    TEXT NOT NULL,
  account_name  TEXT,
  owner_sf_id   TEXT,
  churn_score   NUMERIC(5,3),
  ro_code       TEXT,
  discount_pct  NUMERIC(5,2),
  tier          TEXT,
  needs_approval BOOLEAN,
  decision      TEXT,                       -- pending | approved | rejected | auto
  decided_by    TEXT,
  decided_at    TIMESTAMPTZ,
  rationale     TEXT,
  citations     JSONB,
  sf_task_id    TEXT,
  PRIMARY KEY (run_id, account_id)
);
""" + AUDIT_DDL

MOCK_SF_DDL = """
CREATE SCHEMA IF NOT EXISTS sfdc;
-- Every sObject lives in one table (fields as JSONB): enough for the SOQL subset the mock serves.
CREATE TABLE IF NOT EXISTS sfdc.sobject_record (
  id                 TEXT PRIMARY KEY,         -- 18-char Salesforce Id
  sobject            TEXT NOT NULL,
  external_id        TEXT,
  fields             JSONB NOT NULL,
  created_by         TEXT,
  created_date       TIMESTAMPTZ NOT NULL DEFAULT now(),
  last_modified_date TIMESTAMPTZ NOT NULL DEFAULT now(),
  is_deleted         BOOLEAN NOT NULL DEFAULT false
);
CREATE UNIQUE INDEX IF NOT EXISTS sobject_ext_uq ON sfdc.sobject_record(sobject, external_id)
  WHERE external_id IS NOT NULL AND NOT is_deleted;
CREATE INDEX IF NOT EXISTS sobject_type ON sfdc.sobject_record(sobject);
CREATE TABLE IF NOT EXISTS sfdc.api_usage (
  day   DATE PRIMARY KEY,
  calls INT NOT NULL DEFAULT 0
);
-- Deterministic UNABLE_TO_LOCK_ROW on the first write of a flagged record (shows retry handling).
CREATE TABLE IF NOT EXISTS sfdc.lock_sim (
  external_id TEXT PRIMARY KEY,
  ts          TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS sfdc.api_log (
  id         BIGSERIAL PRIMARY KEY,
  ts         TIMESTAMPTZ NOT NULL DEFAULT now(),
  caller     TEXT,
  sf_user    TEXT,
  method     TEXT,
  path       TEXT,
  status     INT,
  records    INT,
  latency_ms INT
);
"""

OWNERS = [
    ("005Dn00000TcOw1AAF", "Jordan Reyes"), ("005Dn00000TcOw2AAF", "Priya Natarajan"),
    ("005Dn00000TcOw3AAF", "Marcus Bell"), ("005Dn00000TcOw4AAF", "Elena Ortiz"),
    ("005Dn00000TcOw5AAF", "Sam Whitaker"), ("005Dn00000TcOw6AAF", "Aisha Karim"),
    ("005Dn00000TcOw7AAF", "Diego Fuentes"), ("005Dn00000TcOw8AAF", "Hannah Cho"),
    ("005Dn00000TcOw9AAF", "Victor Lang"), ("005Dn00000TcOwAAAV", "Grace Mensah"),
]
INTEGRATION_USER = ("005Dn00000TcIntAAA", "Telcompany Integration", "svc-integration@telcompany.sandbox")
OPEN_MQO_PROSPECTS = ["TC-P-0003", "TC-P-0007", "TC-P-0011", "TC-P-0015", "TC-P-0019"]


def seed_mock_sf(cur) -> None:
    """Users + 5 pre-existing OPEN MQOs (the scheduled job must skip these prospects)."""
    for uid, name in OWNERS + [INTEGRATION_USER[:2]]:
        cur.execute(
            """INSERT INTO sfdc.sobject_record (id, sobject, external_id, fields, created_by)
               VALUES (%s, 'User', NULL, %s, 'seed') ON CONFLICT (id) DO NOTHING""",
            (uid, json.dumps({"Name": name, "IsActive": True,
                              "Username": INTEGRATION_USER[2] if uid == INTEGRATION_USER[0]
                              else name.lower().replace(" ", ".") + "@telcompany.sandbox"})),
        )
    for i, pid in enumerate(OPEN_MQO_PROSPECTS):
        sid = f"a0MDn0000Seed{i:02d}AAA"[:18]
        cur.execute(
            """INSERT INTO sfdc.sobject_record (id, sobject, external_id, fields, created_by, created_date)
               VALUES (%s, 'MQO__c', %s, %s, 'marketing-automation', now() - interval '6 days')
               ON CONFLICT (id) DO NOTHING""",
            (sid, f"MQO-SEED-{pid}", json.dumps({
                "Name": f"MQO {pid}", "Prospect__c": pid, "Status__c": "Open",
                "Source__c": "Prior campaign", "OwnerId": OWNERS[i][0]})),
        )


def grant_workflow_db(cur, retention_sp: str, writer_sp: str) -> None:
    for sp in (retention_sp,):
        cur.execute(f'GRANT USAGE, CREATE ON SCHEMA rr, audit, lg TO "{sp}"')
        cur.execute(f'GRANT ALL ON ALL TABLES IN SCHEMA rr, audit TO "{sp}"')
        cur.execute(f'GRANT ALL ON ALL SEQUENCES IN SCHEMA rr, audit TO "{sp}"')
        cur.execute(f'ALTER DEFAULT PRIVILEGES IN SCHEMA rr, audit GRANT ALL ON TABLES TO "{sp}"')
    # Scheduled job identity: write audit + its own run registry rows; nothing else.
    cur.execute(f'GRANT USAGE ON SCHEMA rr, audit TO "{writer_sp}"')
    cur.execute(f'GRANT SELECT, INSERT, UPDATE ON rr.runs, rr.step_events TO "{writer_sp}"')
    cur.execute(f'GRANT SELECT, INSERT ON audit.sf_write_log TO "{writer_sp}"')
    cur.execute(f'GRANT USAGE ON ALL SEQUENCES IN SCHEMA rr, audit TO "{writer_sp}"')


def grant_mock_sf_db(cur, mock_sf_sp: str) -> None:
    cur.execute(f'GRANT USAGE, CREATE ON SCHEMA sfdc TO "{mock_sf_sp}"')
    cur.execute(f'GRANT ALL ON ALL TABLES IN SCHEMA sfdc TO "{mock_sf_sp}"')
    cur.execute(f'GRANT ALL ON ALL SEQUENCES IN SCHEMA sfdc TO "{mock_sf_sp}"')
