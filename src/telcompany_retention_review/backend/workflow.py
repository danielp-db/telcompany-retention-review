"""Retention review workflow (LangGraph). State is checkpointed in Lakebase after every step.

  intake (LLM, schema-validated) ─┬─> clarify (interrupt) ──┐
                                  │<────────────────────────┘
                                  └─> snowflake_extract (SQL, mock Snowflake)
                                      └─> score (Databricks features + churn model endpoint)
                                          └─> validate (gate) ──> END if blocked
                                              └─> draft (LLM + policy retrieval)
                                                  ├─> approval (interrupt, discount > 15%)
                                                  └─> sf_write (shared governed writer) ──> END
"""
from __future__ import annotations

import contextvars
import json
import re
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from functools import wraps
from typing import Any, Callable, Literal, TypedDict

from langgraph.errors import GraphInterrupt
from langgraph.graph import END, START, StateGraph
from langgraph.types import interrupt
from pydantic import BaseModel, Field, ValidationError

from telcompany_core.dbsql import run_sql
from telcompany_core.sf_writer import WriteContext, external_id

from . import registry
from .services import snowflake, sf_writer, ws
from .settings import SETTINGS as S

try:
    import mlflow
except Exception:  # pragma: no cover
    mlflow = None  # type: ignore

# ============================================================== schema (the contract)
Segment = Literal["SMB", "MID_MARKET", "ENTERPRISE"]

METRIC_DEFINITIONS: dict[str, str] = {
    "churn_score": "P(disconnect) from model churn_model@champion; account score = max over its circuits.",
    "at_risk": "churn_score >= risk_threshold (governed default 0.60).",
    "contract_window": "contract end_date between as_of_date and as_of_date + window_days (inclusive).",
    "max_days_past_due": "max days past due over the last 6 invoices (Snowflake BILLING).",
    "pending_disconnect": "a Pending or Submitted disconnect order on the circuit (Snowflake DISCONNECT_ORDER).",
}


class RetentionSpec(BaseModel):
    """Structured specification every request must resolve to before any data is touched."""
    segment: Segment
    window_days: int = Field(ge=1, le=365)
    as_of_date: date
    risk_threshold: float = Field(default=0.60, ge=0.05, le=0.99)
    max_accounts: int = Field(default=25, ge=1, le=50)
    metric_definitions: dict[str, str] = Field(default_factory=lambda: dict(METRIC_DEFINITIONS))


class IntakeOut(BaseModel):
    """What the intake agent must return (validated, then promoted to RetentionSpec)."""
    segment: Segment | None = Field(description="SMB, MID_MARKET or ENTERPRISE; null if not stated unambiguously")
    window_days: int | None = Field(description="contract end window in days from as-of; null if vague")
    as_of_date: date | None = Field(description="as-of date; today if not stated")
    risk_threshold: float | None = Field(description="churn score cut-off; null to use the governed 0.60")
    ambiguities: list[str] = Field(description="every field that could not be resolved with certainty")
    clarifying_question: str | None = Field(description="ONE short question that resolves all ambiguities")


class DraftOut(BaseModel):
    ro_code: Literal["RO-1", "RO-2", "RO-3", "RO-4", "RO-5", "RO-6", "NONE"]
    action_title: str = Field(description="short action, e.g. 'Competitive match at 18% on 36-month renewal'")
    discount_pct: float = Field(ge=0, le=30, description="incremental discount percent (0 if none)")
    rationale: str = Field(description="<= 60 words, cite score, contract terms and policy section")
    policy_chunk_ids: list[str] = Field(description="chunk_ids of the policy excerpts relied on")


class State(TypedDict, total=False):
    run_id: str
    requested_by: str
    request_text: str
    messages: list[dict[str, str]]
    intake: dict[str, Any]
    spec: dict[str, Any]
    extract: dict[str, Any]
    scored: list[dict[str, Any]]
    gate: dict[str, Any]
    recommendations: list[dict[str, Any]]
    decisions: dict[str, str]
    approver: str | None
    sf_result: dict[str, Any]
    status: str


# ============================================================== step instrumentation
def _usage(msg: Any) -> tuple[int, int]:
    u = getattr(msg, "usage_metadata", None) or {}
    return int(u.get("input_tokens", 0)), int(u.get("output_tokens", 0))


def _llm_cost(tin: int, tout: int) -> float:
    return tin / 1e6 * S.llm_usd_per_m_in + tout / 1e6 * S.llm_usd_per_m_out


def step(name: str) -> Callable:
    """Record a step event (latency, tokens, cost, detail) + keep rr.runs.current_step current."""
    def deco(fn: Callable[[State], dict]) -> Callable[[State], dict]:
        @wraps(fn)
        def wrapper(state: State) -> dict:
            run_id = state["run_id"]
            started = datetime.now(timezone.utc)
            t0 = time.perf_counter()
            registry.update_run(run_id, current_step=name, status="RUNNING")
            if mlflow is not None:
                try:
                    mlflow.update_current_trace(tags={"run_id": run_id, "workflow": "retention_review"})
                except Exception:
                    pass
            try:
                out = fn(state)
            except GraphInterrupt:
                registry.step_event(run_id, name, "waiting", started,
                                    latency_ms=int((time.perf_counter() - t0) * 1000))
                raise
            except Exception as e:
                registry.step_event(run_id, name, "failed", started,
                                    latency_ms=int((time.perf_counter() - t0) * 1000),
                                    detail={"error": str(e)[:2000]})
                raise
            meta = out.pop("_meta", {}) if isinstance(out, dict) else {}
            tin, tout = meta.get("tokens_in", 0), meta.get("tokens_out", 0)
            cost = meta.get("cost", 0.0) + _llm_cost(tin, tout)
            registry.step_event(run_id, name, meta.get("status", "ok"), started,
                                latency_ms=int((time.perf_counter() - t0) * 1000),
                                detail=meta.get("detail"), tokens_in=tin, tokens_out=tout, est_cost_usd=cost)
            registry.update_run(run_id, tokens_in=tin, tokens_out=tout, est_cost_usd=cost,
                                **meta.get("run_fields", {}))
            return out
        return wrapper
    return deco


def _llm():
    from databricks_langchain import ChatDatabricks
    return ChatDatabricks(endpoint=S.llm_endpoint, max_tokens=1500)  # Claude 5.x rejects `temperature`


def _json_objects(content: Any):
    """Yield every JSON object in a model reply: plain string, content blocks (text + reasoning),
    or JSON-encoded blocks. Answer blocks are yielded before anything else."""
    dec = json.JSONDecoder()

    def from_str(t: str):
        i = t.find("{")
        while i != -1:
            try:
                obj, end = dec.raw_decode(t, i)
                yield from walk(obj)
                i = t.find("{", end)
            except ValueError:
                i = t.find("{", i + 1)

    def walk(obj: Any):
        if isinstance(obj, dict):
            if obj.get("type") in ("reasoning", "thinking"):
                return
            if obj.get("type") == "text" and isinstance(obj.get("text"), str):
                yield from from_str(obj["text"])
                return
            yield obj
        elif isinstance(obj, list):
            for x in obj:
                yield from walk(x) if not isinstance(x, str) else from_str(x)
        elif isinstance(obj, str):
            yield from from_str(obj)

    yield from walk(content)


def _answer_text(content: Any) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "".join(p.get("text", "") if isinstance(p, dict) and p.get("type") == "text"
                       else (p if isinstance(p, str) else "") for p in content)
    return str(content)


def structured(model: type[BaseModel], messages: list[dict[str, str]], retries: int = 1):
    """Schema-enforced output without forced tool use (newer Claude models reject it).

    The JSON Schema goes in the prompt; the reply is validated with Pydantic; a validation failure
    is sent back once for correction. Returns (parsed, tokens_in, tokens_out).
    """
    schema = json.dumps(model.model_json_schema())
    msgs = list(messages)
    msgs[0] = {"role": "system", "content": msgs[0]["content"] +
               f"\n\nRespond with ONLY one JSON object (no prose, no code fences) that validates "
               f"against this JSON Schema:\n{schema}"}
    tin = tout = 0
    last_err = ""
    for _ in range(retries + 1):
        raw = _llm().invoke(msgs)
        a, b = _usage(raw)
        tin, tout = tin + a, tout + b
        text = _answer_text(raw.content)
        for cand in _json_objects(raw.content):
            try:
                return model.model_validate(cand), tin, tout
            except ValidationError as e:
                last_err = str(e)[:1500]
        last_err = last_err or "no JSON object found in the reply"
        msgs = msgs + [{"role": "assistant", "content": text or "(no answer)"},
                       {"role": "user", "content": f"That reply failed schema validation: {last_err}. "
                                                   "Return ONLY the corrected JSON object."}]
    raise RuntimeError(f"{model.__name__}: output failed schema validation: {last_err}")


# ============================================================== 1. intake
INTAKE_SYSTEM = """You are the intake agent for Telcompany Revenue Operations retention reviews.
Turn the manager's request into a structured specification. Today is {today}.

Segments (exact enum): SMB, MID_MARKET, ENTERPRISE.
- "mid-market", "mid market", "MM" -> MID_MARKET. "small business", "SMB" -> SMB.
  "enterprise", "large enterprise" -> ENTERPRISE.
- Vague sizes ("mid-size", "bigger accounts", "larger customers", "our key accounts") are AMBIGUOUS:
  set segment null and ask which segment.
Window: an explicit number of days/months/weeks -> window_days (1 month = 30 days). "This quarter"
-> days from today to quarter end. Vague words ("soon", "upcoming", "near term") are AMBIGUOUS.
as_of_date: today unless the request states another date.
risk_threshold: only if the user states a cut-off (e.g. "above 70%" -> 0.70); else null.
Governed metric definitions (do not redefine): {metrics}
Never guess a segment or window. If anything is ambiguous, list it in `ambiguities` and write ONE
short clarifying question that offers the concrete options."""


@step("intake")
def intake(state: State) -> dict:
    msgs = [{"role": "system", "content": INTAKE_SYSTEM.format(
        today=date.today().isoformat(), metrics=METRIC_DEFINITIONS)}] + state.get("messages", [])
    parsed, tin, tout = structured(IntakeOut, msgs)
    intake_out = parsed.model_dump(mode="json")
    spec, errors = None, []
    if not parsed.ambiguities:
        try:
            spec = RetentionSpec(segment=parsed.segment, window_days=parsed.window_days,
                                 as_of_date=parsed.as_of_date or date.today(),
                                 risk_threshold=parsed.risk_threshold or 0.60).model_dump(mode="json")
        except ValidationError as e:
            errors = [f"{'.'.join(map(str, er['loc']))}: {er['msg']}" for er in e.errors()]
    needs = spec is None
    question = parsed.clarifying_question or (
        "Which segment (SMB, MID_MARKET or ENTERPRISE) and what contract end window, in days?"
        if needs else None)
    intake_out.update({"schema_errors": errors, "needs_clarification": needs,
                       "clarifying_question": question if needs else None})
    meta = {"tokens_in": tin, "tokens_out": tout,
            "detail": {"output": intake_out, "spec": spec},
            "run_fields": {"spec": spec} if spec else {}}
    return {"intake": intake_out, "spec": spec, "_meta": meta}


@step("clarify")
def clarify(state: State) -> dict:
    q = state["intake"]["clarifying_question"]
    answer = interrupt({"type": "clarify", "question": q,
                        "ambiguities": state["intake"].get("ambiguities", [])})
    msgs = list(state.get("messages", [])) + [
        {"role": "assistant", "content": q}, {"role": "user", "content": str(answer)}]
    return {"messages": msgs, "_meta": {"detail": {"question": q, "answer": answer}}}


def route_intake(state: State) -> str:
    return "clarify" if state.get("spec") is None else "snowflake_extract"


# ============================================================== 2. snowflake extract
Q_CONTRACTS = """
SELECT a.account_id, a.account_name, a.segment, a.region, a.owner_sf_id, a.owner_name, a.sf_account_id,
       k.contract_id, k.end_date, k.term_months, k.auto_renew, k.current_discount_pct, k.mrc_total,
       c.circuit_id, c.product, c.bandwidth_mbps, c.mrc
FROM TELCO_DB.REVOPS.ACCOUNT a
JOIN TELCO_DB.REVOPS.CONTRACT k ON k.account_id = a.account_id
JOIN TELCO_DB.REVOPS.CIRCUIT  c ON c.account_id = a.account_id
WHERE a.segment = :segment
  AND k.contract_status = 'Active'
  AND k.end_date BETWEEN CAST(:as_of AS DATE) AND DATEADD(DAY, :window_days, CAST(:as_of AS DATE))
ORDER BY a.account_id, c.circuit_id"""

Q_BILLING = """
SELECT b.account_id,
       MAX(b.days_past_due)                       AS max_days_past_due,
       SUM(CASE WHEN b.disputed THEN 1 ELSE 0 END) AS disputed_invoices,
       ROUND(SUM(b.amount_billed), 2)             AS billed_12m,
       COUNT(*)                                   AS invoices
FROM TELCO_DB.REVOPS.BILLING b
JOIN TELCO_DB.REVOPS.CONTRACT k ON k.account_id = b.account_id
JOIN TELCO_DB.REVOPS.ACCOUNT  a ON a.account_id = b.account_id
WHERE a.segment = :segment
  AND k.end_date BETWEEN CAST(:as_of AS DATE) AND DATEADD(DAY, :window_days, CAST(:as_of AS DATE))
  AND b.invoice_month >= DATEADD(MONTH, -6, CAST(:as_of AS DATE))
GROUP BY b.account_id"""

Q_DISCONNECTS = """
SELECT d.account_id, d.circuit_id, d.order_id, d.order_status, d.created_date, d.reason
FROM TELCO_DB.REVOPS.DISCONNECT_ORDER d
JOIN TELCO_DB.REVOPS.CONTRACT k ON k.account_id = d.account_id
JOIN TELCO_DB.REVOPS.ACCOUNT  a ON a.account_id = d.account_id
WHERE a.segment = :segment
  AND d.order_status IN ('Pending', 'Submitted')
  AND k.end_date BETWEEN CAST(:as_of AS DATE) AND DATEADD(DAY, :window_days, CAST(:as_of AS DATE))"""


@step("snowflake_extract")
def snowflake_extract(state: State) -> dict:
    spec = state["spec"]
    params = {"segment": spec["segment"], "as_of": spec["as_of_date"], "window_days": spec["window_days"]}
    tag = {"run_id": state["run_id"], "requested_by": state["requested_by"], "step": "snowflake_extract"}
    sf = snowflake()
    jobs = {"CONTRACT_CIRCUITS": Q_CONTRACTS, "BILLING_SUMMARY": Q_BILLING, "OPEN_DISCONNECTS": Q_DISCONNECTS}
    with ThreadPoolExecutor(3) as ex:
        futs = {k: ex.submit(contextvars.copy_context().run, sf.execute, q, name=k, params=params,
                             query_tag=tag) for k, q in jobs.items()}
        res = {k: f.result() for k, f in futs.items()}
    queries = [r.summary() | {"sql": r.sql_text} for r in res.values()]
    extract = {
        "contracts": res["CONTRACT_CIRCUITS"].rows,
        "billing": res["BILLING_SUMMARY"].rows,
        "disconnects": res["OPEN_DISCONNECTS"].rows,
        "queries": queries,
    }
    est = sum(q["elapsed_ms"] for q in queries) / 3.6e6 * S.warehouse_usd_per_hour
    return {"extract": extract, "_meta": {
        "cost": est,
        "detail": {"queries": [{k: v for k, v in q.items() if k != "sql"} for q in queries],
                   "accounts": len({r["account_id"] for r in extract["contracts"]}),
                   "account_circuits": len(extract["contracts"])},
        "run_fields": {"sf_query_ids": [q["query_id"] for q in queries]}}}


# ============================================================== 3. score
FEATURES = ["avg_utilization_pct", "utilization_trend_pct", "trouble_tickets_90d", "outage_minutes_90d",
            "arpu_change_pct", "competitor_quote_flag", "nps_score",
            "days_to_contract_end", "max_days_past_due", "pending_disconnect_flag"]


@step("score")
def score(state: State) -> dict:
    spec, ex = state["spec"], state["extract"]
    accts = sorted({r["account_id"] for r in ex["contracts"]})
    if not accts:
        return {"scored": [], "_meta": {"detail": {"rows": 0}}}
    ids = ",".join(f"'{a}'" for a in accts if re.fullmatch(r"TC-A-\d{5}", a))
    _, feats, stmt_id, ms = run_sql(ws(), S.warehouse_id, f"""
        SELECT account_id, circuit_id, CAST(feature_date AS STRING) AS feature_date, snapshot_id,
               avg_utilization_pct, utilization_trend_pct, trouble_tickets_90d, outage_minutes_90d,
               arpu_change_pct, competitor_quote_flag, nps_score
        FROM `{S.catalog}`.`{S.schema}`.usage_features_latest WHERE account_id IN ({ids})""")
    contract = {r["account_id"]: r for r in ex["contracts"]}
    billing = {r["account_id"]: r for r in ex["billing"]}
    disc = {(r["account_id"], r["circuit_id"]) for r in ex["disconnects"]}
    as_of = date.fromisoformat(spec["as_of_date"])
    rows = []
    for f in feats:
        k = contract[f["account_id"]]
        rows.append({
            **f,
            "days_to_contract_end": (date.fromisoformat(str(k["end_date"])) - as_of).days,
            "max_days_past_due": int((billing.get(f["account_id"]) or {}).get("max_days_past_due") or 0),
            "pending_disconnect_flag": int((f["account_id"], f["circuit_id"]) in disc),
        })
    t0 = time.perf_counter()
    resp = ws().serving_endpoints.query(
        name=S.churn_endpoint,
        dataframe_records=[{c: float(r[c]) for c in FEATURES} for r in rows])
    serve_ms = int((time.perf_counter() - t0) * 1000)
    preds = resp.predictions or []
    for r, p in zip(rows, preds):
        r["churn_score"] = round(float(p[1] if isinstance(p, (list, tuple)) else p), 4)
    detail = {"feature_rows": len(rows), "feature_table": f"{S.catalog}.{S.schema}.usage_features_latest",
              "databricks_statement_id": stmt_id, "feature_query_ms": ms,
              "endpoint": S.churn_endpoint, "model": f"{S.catalog}.{S.schema}.churn_model@champion",
              "serving_ms": serve_ms}
    return {"scored": rows, "_meta": {
        "cost": ms / 3.6e6 * S.warehouse_usd_per_hour + S.serving_usd_per_call, "detail": detail}}


# ============================================================== 4. validation gate
@step("validate")
def validate(state: State) -> dict:
    spec, ex, scored = state["spec"], state["extract"], state["scored"]
    as_of = spec["as_of_date"]
    sf_keys = [(r["account_id"], r["circuit_id"]) for r in ex["contracts"]]
    dbx_keys = [(r["account_id"], r["circuit_id"]) for r in scored]
    missing = sorted(set(sf_keys) - set(dbx_keys))
    extra = sorted(set(dbx_keys) - set(sf_keys))
    seen: dict[tuple, int] = {}
    for k in dbx_keys:
        seen[k] = seen.get(k, 0) + 1
    dupes = sorted(k for k, n in seen.items() if n > 1)
    future = sorted({(r["account_id"], r["circuit_id"], r["feature_date"]) for r in scored
                     if r["feature_date"] >= as_of})
    bill_accts = {r["account_id"] for r in ex["billing"]}
    sf_accts = {k[0] for k in sf_keys}
    checks = [
        {"name": "record_counts_reconcile",
         "description": "Snowflake account x circuit rows == Databricks feature rows (and billing covers every account)",
         "passed": len(sf_keys) == len(dbx_keys) and not missing and not extra and bill_accts >= sf_accts,
         "detail": {"snowflake_rows": len(sf_keys), "databricks_rows": len(dbx_keys),
                    "missing_in_databricks": [list(k) for k in missing[:10]],
                    "extra_in_databricks": [list(k) for k in extra[:10]],
                    "accounts_without_billing": sorted(sf_accts - bill_accts)[:10]}},
        {"name": "one_row_per_account_circuit",
         "description": "Exactly one feature row per (account_id, circuit_id)",
         "passed": not dupes,
         "detail": {"duplicate_keys": [list(k) for k in dupes[:10]], "duplicates": len(dupes)}},
        {"name": "features_before_as_of",
         "description": f"Every feature_date is before the as-of date ({as_of})",
         "passed": not future,
         "detail": {"violations": [list(k) for k in future[:10]], "count": len(future)}},
    ]
    passed = all(c["passed"] for c in checks)
    gate = {"passed": passed, "checks": checks, "as_of_date": as_of,
            "snapshot_ids": sorted({r.get("snapshot_id") for r in scored if r.get("snapshot_id")})}
    if not passed:
        failed = [c["name"] for c in checks if not c["passed"]]
        return {"gate": gate, "status": "BLOCKED", "_meta": {
            "status": "blocked", "detail": gate,
            "run_fields": {"status": "BLOCKED", "error": f"Validation gate failed: {', '.join(failed)}",
                           "summary": {"blocked_by": failed}}}}
    return {"gate": gate, "_meta": {"detail": gate}}


def route_gate(state: State) -> str:
    return "draft" if state["gate"]["passed"] else END


# ============================================================== 5. drafting agent
DRAFT_SYSTEM = """You are the Telcompany retention drafting agent. Recommend ONE retention action for the
account below, strictly following the retrieved offer policy (RET-POL-7).
- Pick the RO code that fits the account's main risk driver and whose eligibility it meets.
- Size the discount to what the policy prescribes for that RO code and the risk; do NOT lower a
  discount to stay under an approval threshold. Approval routing is handled downstream.
- RO-5 (executive retention): use it whenever churn score >= 0.80 AND total MRC >= $5,000; discount
  18% to 22%.
- RO-4 (competitive match): only with a documented competitor quote; use 16% to 20% when churn score
  >= 0.70, otherwise 10% to 15%.
- Discount percent is INCREMENTAL to the current contract discount; current + incremental <= 25%.
In the rationale (<= 60 words) cite the churn score, the contract end date/term and current discount,
and the policy section number."""


def _retrieve(query: str, n: int = 3) -> list[dict[str, Any]]:
    res = ws().vector_search_indexes.query_index(
        index_name=S.vs_index, columns=["chunk_id", "section", "title", "content"],
        query_text=query, num_results=n)
    cols = [c.name for c in res.manifest.columns]
    return [dict(zip(cols, row)) for row in (res.result.data_array or [])]


def _signals(a: dict[str, Any]) -> list[str]:
    s = []
    if a["competitor_quote"]:
        s.append("competitor quote documented")
    if a["max_days_past_due"] > 30:
        s.append(f"{a['max_days_past_due']} days past due")
    if a["trouble_tickets_90d"] >= 4 or a["outage_minutes_90d"] >= 240:
        s.append("service quality issues: tickets and outages")
    if a["avg_utilization_pct"] > 75:
        s.append("high utilization, upgrade candidate")
    if a["disconnect_order_status"] == "Submitted":
        s.append("disconnect order submitted, save desk routing")
    elif a["disconnect_order_status"] == "Pending":
        s.append("pending disconnect order, retention offer")
    if a["churn_score"] >= 0.8:
        s.append("very high churn score, executive retention")
    s.append(f"contract ends in {a['days_to_end']} days, term extension")
    return s


def _accounts(state: State) -> list[dict[str, Any]]:
    spec = state["spec"]
    contract = {r["account_id"]: r for r in state["extract"]["contracts"]}
    billing = {r["account_id"]: r for r in state["extract"]["billing"]}
    disc_status: dict[str, set[str]] = {}
    for d in state["extract"]["disconnects"]:
        disc_status.setdefault(d["account_id"], set()).add(d["order_status"])
    by: dict[str, list[dict[str, Any]]] = {}
    for r in state["scored"]:
        by.setdefault(r["account_id"], []).append(r)
    out = []
    for acct, rows in by.items():
        k, b = contract[acct], billing.get(acct, {})
        top = max(rows, key=lambda r: r["churn_score"])
        out.append({
            "account_id": acct, "account_name": k["account_name"], "segment": k["segment"],
            "owner_sf_id": k["owner_sf_id"], "owner_name": k["owner_name"], "sf_account_id": k["sf_account_id"],
            "contract_id": k["contract_id"], "end_date": str(k["end_date"]), "term_months": k["term_months"],
            "auto_renew": k["auto_renew"], "current_discount_pct": float(k["current_discount_pct"]),
            "mrc_total": float(k["mrc_total"]), "circuits": len(rows),
            "churn_score": max(r["churn_score"] for r in rows), "top_circuit": top["circuit_id"],
            "days_to_end": top["days_to_contract_end"],
            "competitor_quote": any(r["competitor_quote_flag"] for r in rows),
            "max_days_past_due": int(b.get("max_days_past_due") or 0),
            "disputed_invoices": int(b.get("disputed_invoices") or 0),
            "trouble_tickets_90d": max(r["trouble_tickets_90d"] for r in rows),
            "outage_minutes_90d": max(r["outage_minutes_90d"] for r in rows),
            "avg_utilization_pct": round(sum(r["avg_utilization_pct"] for r in rows) / len(rows), 1),
            "pending_disconnect": any(r["pending_disconnect_flag"] for r in rows),
            # Policy Section 4: only a SUBMITTED order routes to the Save Desk; Pending is a risk signal.
            "disconnect_order_status": ("Submitted" if "Submitted" in disc_status.get(acct, set())
                                        else "Pending" if disc_status.get(acct) else "None"),
            "as_of_date": spec["as_of_date"],
        })
    at_risk = [a for a in out if a["churn_score"] >= spec["risk_threshold"]]
    at_risk.sort(key=lambda a: -a["churn_score"])
    return at_risk[: spec.get("max_accounts", 25)]


def _tier(pct: float) -> str:
    return "A" if pct <= 10 else "B" if pct <= 15 else "C"


def _draft_one(a: dict[str, Any], tiers: list[dict[str, Any]], q_contract: str | None) -> dict[str, Any]:
    chunks = {c["chunk_id"]: c for c in tiers + _retrieve("; ".join(_signals(a)), 3)}
    policy = "\n\n".join(f"[{c['chunk_id']}] {c['content']}" for c in chunks.values())
    facts = {k: a[k] for k in ("account_name", "churn_score", "end_date", "term_months", "auto_renew",
                               "current_discount_pct", "mrc_total", "circuits", "competitor_quote",
                               "max_days_past_due", "disputed_invoices", "trouble_tickets_90d",
                               "outage_minutes_90d", "avg_utilization_pct", "disconnect_order_status", "days_to_end")}
    d, tin, tout = structured(DraftOut, [
        {"role": "system", "content": DRAFT_SYSTEM},
        {"role": "user", "content": f"ACCOUNT FACTS:\n{facts}\n\nRETRIEVED POLICY:\n{policy}"},
    ])
    pct, notes = float(d.discount_pct), []
    if a["current_discount_pct"] + pct > S.max_total_discount_pct:
        pct = max(0.0, S.max_total_discount_pct - a["current_discount_pct"])
        notes.append(f"discount capped to {pct:.1f}% (25% total limit, RET-POL-7 Section 5)")
    used = [chunks[c] for c in d.policy_chunk_ids if c in chunks] or list(chunks.values())[:1]
    citations = [
        {"type": "model", "ref": f"churn_model@champion via {S.churn_endpoint}",
         "text": f"churn score {a['churn_score']:.2f} as of {a['as_of_date']} (top circuit {a['top_circuit']})"},
        {"type": "contract", "ref": f"{a['contract_id']} (Snowflake TELCO_DB.REVOPS.CONTRACT, query {q_contract})",
         "text": f"ends {a['end_date']}, {a['term_months']}-month term, current discount "
                 f"{a['current_discount_pct']:.0f}%, MRC ${a['mrc_total']:,.0f}"},
    ] + [{"type": "policy", "ref": f"RET-POL-7 {c['section']} [{c['chunk_id']}]", "text": c["title"]} for c in used]
    return {
        "account_id": a["account_id"], "account_name": a["account_name"], "owner_sf_id": a["owner_sf_id"],
        "owner_name": a["owner_name"], "sf_account_id": a["sf_account_id"], "contract_id": a["contract_id"],
        "end_date": a["end_date"], "churn_score": a["churn_score"], "ro_code": d.ro_code,
        "action_title": d.action_title, "discount_pct": round(pct, 1), "tier": _tier(pct),
        "needs_approval": pct > S.approval_threshold_pct, "rationale": d.rationale,
        "policy_notes": notes, "citations": citations, "facts": facts,
        "_tokens": (tin, tout),
    }


@step("draft")
def draft(state: State) -> dict:
    accounts = _accounts(state)
    tiers = _retrieve("discount authority tiers manager approval above 15 percent", 1)
    q_contract = next((q["query_id"] for q in state["extract"]["queries"] if q["name"] == "CONTRACT_CIRCUITS"), None)
    with ThreadPoolExecutor(6) as ex:
        futs = [ex.submit(contextvars.copy_context().run, _draft_one, a, tiers, q_contract) for a in accounts]
        recs = [f.result() for f in futs]
    tin = sum(r["_tokens"][0] for r in recs)
    tout = sum(r["_tokens"][1] for r in recs)
    for r in recs:
        r.pop("_tokens", None)
    recs.sort(key=lambda r: -r["churn_score"])
    registry.save_recommendations(state["run_id"], recs)
    n_appr = sum(r["needs_approval"] for r in recs)
    return {"recommendations": recs, "_meta": {
        "tokens_in": tin, "tokens_out": tout,
        "detail": {"at_risk_accounts": len(recs), "needs_approval": n_appr,
                   "by_ro_code": {c: sum(r["ro_code"] == c for r in recs) for c in sorted({r["ro_code"] for r in recs})}},
        "run_fields": {"summary": {"at_risk_accounts": len(recs), "needs_approval": n_appr}}}}


def route_draft(state: State) -> str:
    return "approval" if any(r["needs_approval"] for r in state["recommendations"]) else "sf_write"


# ============================================================== 6. approval gate
@step("approval")
def approval(state: State) -> dict:
    pending = [r["account_id"] for r in state["recommendations"] if r["needs_approval"]]
    resp = interrupt({"type": "approval", "pending": pending,
                      "threshold_pct": S.approval_threshold_pct})
    decisions = {a: ("approved" if (resp.get("decisions") or {}).get(a) == "approved" else "rejected")
                 for a in pending}
    approver = resp.get("approver")
    return {"decisions": decisions, "approver": approver, "_meta": {
        "detail": {"approver": approver, "decisions": decisions},
        "run_fields": {"approver": approver}}}


# ============================================================== 7. salesforce write-back
def _business_days(start: date, n: int) -> date:
    d = start
    while n > 0:
        d += timedelta(days=1)
        if d.weekday() < 5:
            n -= 1
    return d


def build_tasks(state: State) -> tuple[list[dict[str, Any]], list[str]]:
    decisions = state.get("decisions") or {}
    recs = [r for r in state["recommendations"]
            if not r["needs_approval"] or decisions.get(r["account_id"]) == "approved"]
    due = _business_days(date.today(), 5).isoformat()
    tasks, keys = [], []
    for r in recs:
        # Idempotency key = account + contract + renewal cycle: stable across re-runs AND new runs.
        ext = external_id(r["account_id"], r["contract_id"], r["end_date"], prefix="RR")
        tasks.append({
            "External_Id__c": ext,
            "Subject": f"Retention: {r['ro_code']} {r['action_title']}"[:255],
            "Description": (f"{r['rationale']}\n\nCitations:\n" +
                            "\n".join(f"- {c['ref']}: {c['text']}" for c in r["citations"]))[:3900],
            "WhatId": r["sf_account_id"],
            "OwnerId": r["owner_sf_id"],
            "ActivityDate": due,
            "Status": "Not Started",
            "Priority": "High" if r["churn_score"] >= 0.8 else "Normal",
            "Account_Name__c": r["account_name"],
            "Churn_Score__c": r["churn_score"],
            "Discount_Pct__c": r["discount_pct"],
            "RO_Code__c": r["ro_code"],
            "Run_Id__c": state["run_id"],
        })
        keys.append(r["account_id"])
    return tasks, keys


def write_tasks(state: State, *, rerun: bool = False) -> dict[str, Any]:
    tasks, keys = build_tasks(state)
    ctx = WriteContext(run_id=state["run_id"], source="interactive", workflow="retention_review",
                       requested_by=state["requested_by"], approved_by=state.get("approver"))
    if not tasks:
        return {"batch_id": ctx.batch_id, "created": 0, "existing": 0, "failed": 0, "confirmed": 0,
                "records": [], "rerun": rerun}
    res = sf_writer().upsert("Task", tasks, ctx, business_keys=keys)
    by_acct = {o.key: o.sf_id or res.confirmed_ids.get(o.external_id) for o in res.outcomes}
    registry.set_task_ids(state["run_id"], {k: v for k, v in by_acct.items() if v})
    return res.summary() | {"rerun": rerun, "records": [
        {"account_id": o.key, "external_id": o.external_id, "status": o.status, "attempt": o.attempt,
         "sf_id": o.sf_id, "confirmed_id": res.confirmed_ids.get(o.external_id), "error": o.error}
        for o in res.outcomes]}


@step("sf_write")
def sf_write(state: State) -> dict:
    result = write_tasks(state)
    ids = [r["confirmed_id"] for r in result["records"] if r.get("confirmed_id")]
    return {"sf_result": result, "status": "COMPLETED", "_meta": {
        "detail": {k: v for k, v in result.items() if k != "records"},
        "run_fields": {"status": "COMPLETED", "sf_record_ids": ids, "current_step": "done",
                       "summary": {**{k: v for k, v in result.items() if k != "records"},
                                   "at_risk_accounts": len(state["recommendations"]),
                                   "needs_approval": sum(r["needs_approval"] for r in state["recommendations"])}}}}


# ============================================================== graph
def build_graph(checkpointer):
    g = StateGraph(State)
    for name, fn in [("intake", intake), ("clarify", clarify), ("snowflake_extract", snowflake_extract),
                     ("score", score), ("validate", validate), ("draft", draft),
                     ("approval", approval), ("sf_write", sf_write)]:
        g.add_node(name, fn)
    g.add_edge(START, "intake")
    g.add_conditional_edges("intake", route_intake, ["clarify", "snowflake_extract"])
    g.add_edge("clarify", "intake")
    g.add_edge("snowflake_extract", "score")
    g.add_edge("score", "validate")
    g.add_conditional_edges("validate", route_gate, ["draft", END])
    g.add_conditional_edges("draft", route_draft, ["approval", "sf_write"])
    g.add_edge("approval", "sf_write")
    g.add_edge("sf_write", END)
    return g.compile(checkpointer=checkpointer)
