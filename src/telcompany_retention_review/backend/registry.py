"""Run registry (Lakebase rr.*): what the operator view and 'My Runs' read."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any

from psycopg.rows import dict_row

from .services import lakebase


def _j(v: Any) -> Any:
    return None if v is None else json.dumps(v, default=str)


def create_run(run_id: str, *, requested_by: str, request_text: str, workflow: str = "retention_review",
               source: str = "interactive") -> None:
    with lakebase().connect() as c, c.cursor() as cur:
        cur.execute("""INSERT INTO rr.runs (run_id, thread_id, workflow, source, status, current_step,
                                            requested_by, request_text)
                       VALUES (%s, %s, %s, %s, 'RUNNING', 'intake', %s, %s)""",
                    (run_id, run_id, workflow, source, requested_by, request_text))


def update_run(run_id: str, **fields: Any) -> None:
    if not fields:
        return
    sets, vals = [], []
    for k, v in fields.items():
        if k in ("spec", "summary"):
            sets.append(f"{k} = %s::jsonb")
            vals.append(_j(v))
        elif k in ("trace_ids", "sf_query_ids", "sf_record_ids"):
            sets.append(f"{k} = (SELECT ARRAY(SELECT DISTINCT unnest(coalesce({k}, '{{}}') || %s::text[])))")
            vals.append(list(v))
        elif k in ("tokens_in", "tokens_out", "est_cost_usd"):
            sets.append(f"{k} = coalesce({k}, 0) + %s")
            vals.append(v)
        else:
            sets.append(f"{k} = %s")
            vals.append(v)
    sets.append("updated_at = now()")
    if fields.get("status") in ("COMPLETED", "BLOCKED", "FAILED", "REJECTED"):
        sets.append("completed_at = now()")
    with lakebase().connect() as c, c.cursor() as cur:
        cur.execute(f"UPDATE rr.runs SET {', '.join(sets)} WHERE run_id = %s", (*vals, run_id))


def step_event(run_id: str, step: str, status: str, started_at: datetime, *, latency_ms: int,
               detail: dict | None = None, tokens_in: int = 0, tokens_out: int = 0,
               est_cost_usd: float = 0.0) -> None:
    with lakebase().connect() as c, c.cursor() as cur:
        cur.execute("""INSERT INTO rr.step_events (run_id, step, status, started_at, latency_ms, tokens_in,
                                                   tokens_out, est_cost_usd, detail)
                       VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s::jsonb)""",
                    (run_id, step, status, started_at, latency_ms, tokens_in, tokens_out,
                     est_cost_usd, _j(detail)))


def save_recommendations(run_id: str, recs: list[dict[str, Any]]) -> None:
    with lakebase().connect() as c, c.cursor() as cur:
        for r in recs:
            cur.execute(
                """INSERT INTO rr.recommendations (run_id, account_id, account_name, owner_sf_id, churn_score,
                       ro_code, discount_pct, tier, needs_approval, decision, rationale, citations)
                   VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s::jsonb)
                   ON CONFLICT (run_id, account_id) DO UPDATE SET ro_code = EXCLUDED.ro_code,
                       discount_pct = EXCLUDED.discount_pct, tier = EXCLUDED.tier,
                       needs_approval = EXCLUDED.needs_approval, decision = EXCLUDED.decision,
                       rationale = EXCLUDED.rationale, citations = EXCLUDED.citations""",
                (run_id, r["account_id"], r["account_name"], r["owner_sf_id"], r["churn_score"],
                 r["ro_code"], r["discount_pct"], r["tier"], r["needs_approval"],
                 "pending" if r["needs_approval"] else "auto", r["rationale"], _j(r["citations"])))


def decide(run_id: str, decisions: dict[str, str], approver: str) -> None:
    with lakebase().connect() as c, c.cursor() as cur:
        for acct, d in decisions.items():
            cur.execute("""UPDATE rr.recommendations SET decision = %s, decided_by = %s, decided_at = now()
                           WHERE run_id = %s AND account_id = %s""", (d, approver, run_id, acct))


def set_task_ids(run_id: str, ids: dict[str, str]) -> None:
    with lakebase().connect() as c, c.cursor() as cur:
        for acct, sid in ids.items():
            cur.execute("UPDATE rr.recommendations SET sf_task_id = %s WHERE run_id = %s AND account_id = %s",
                        (sid, run_id, acct))


# ------------------------------------------------------------------ reads
def _rows(sql: str, params: tuple = ()) -> list[dict[str, Any]]:
    with lakebase().connect() as c, c.cursor(row_factory=dict_row) as cur:
        cur.execute(sql, params)
        rows = cur.fetchall()
    for r in rows:
        for k, v in list(r.items()):
            if isinstance(v, datetime):
                r[k] = v.astimezone(timezone.utc).isoformat()
            elif hasattr(v, "is_finite"):  # Decimal
                r[k] = float(v)
    return rows


def list_runs(requested_by: str | None = None, limit: int = 100) -> list[dict[str, Any]]:
    where, params = ("WHERE requested_by = %s", (requested_by,)) if requested_by else ("", ())
    return _rows(f"""SELECT run_id, workflow, source, status, current_step, requested_by, request_text,
                            spec, approver, summary, error, trace_ids, sf_query_ids, sf_record_ids,
                            tokens_in, tokens_out, est_cost_usd, created_at, updated_at, completed_at,
                            EXTRACT(EPOCH FROM (coalesce(completed_at, updated_at) - created_at))::int AS wall_s
                     FROM rr.runs {where} ORDER BY created_at DESC LIMIT %s""", (*params, limit))


def get_run(run_id: str) -> dict[str, Any] | None:
    rows = _rows("SELECT * FROM rr.runs WHERE run_id = %s", (run_id,))
    return rows[0] if rows else None


def steps(run_id: str) -> list[dict[str, Any]]:
    return _rows("""SELECT step, status, started_at, ended_at, latency_ms, tokens_in, tokens_out,
                           est_cost_usd, detail FROM rr.step_events WHERE run_id = %s ORDER BY id""", (run_id,))


def recommendations(run_id: str) -> list[dict[str, Any]]:
    return _rows("SELECT * FROM rr.recommendations WHERE run_id = %s ORDER BY churn_score DESC", (run_id,))


def pending_approvals() -> list[dict[str, Any]]:
    return _rows("""SELECT r.run_id, r.requested_by, r.request_text, r.spec, r.updated_at,
                           count(*) FILTER (WHERE x.needs_approval AND x.decision = 'pending') AS pending
                    FROM rr.runs r JOIN rr.recommendations x USING (run_id)
                    WHERE r.status = 'AWAITING_APPROVAL'
                    GROUP BY 1,2,3,4,5 ORDER BY r.updated_at DESC""")


def sf_writes(run_id: str) -> list[dict[str, Any]]:
    return _rows("""SELECT ts, source, workflow, requested_by, approved_by, service_identity, sf_user, sobject,
                           operation, external_id, sf_id, status, error, batch_id, attempt
                    FROM audit.sf_write_log WHERE run_id = %s ORDER BY id""", (run_id,))


def access_denials(limit: int = 50) -> list[dict[str, Any]]:
    return _rows("""SELECT ts, user_email, action, allowed, groups, reason FROM audit.access_log
                    WHERE NOT allowed ORDER BY ts DESC LIMIT %s""", (limit,))


def runs_in_status(*statuses: str) -> list[str]:
    return [r["run_id"] for r in _rows("SELECT run_id FROM rr.runs WHERE status = ANY(%s) AND workflow = "
                                         "'retention_review'", (list(statuses),))]
