from __future__ import annotations

import logging
import threading
from contextlib import asynccontextmanager
from typing import Any, AsyncGenerator

from fastapi import Depends, FastAPI, HTTPException
from pydantic import BaseModel

from telcompany_core.dbsql import run_sql
from telcompany_core.sf_writer import WriteContext

from . import registry, runner
from .access import Principal, current_principal, require_manager, require_member, require_operator
from .core import create_router
from .core._base import LifespanDependency
from .models import VersionOut
from .services import experiment_id, mock_sf_url, sf_writer, workspace_id, ws
from .settings import SETTINGS as S
from .workflow import METRIC_DEFINITIONS, RetentionSpec, write_tasks

log = logging.getLogger("telcompany.app")
router = create_router()


# ================================================================== startup
class _Startup(LifespanDependency):
    @asynccontextmanager
    async def lifespan(self, app: FastAPI) -> AsyncGenerator[None, None]:
        def boot():
            try:
                runner.init_tracing()
                runner.graph()            # opens the Lakebase checkpointer, runs migrations
                runner.resume_orphans()   # continue runs interrupted by a restart/redeploy
            except Exception:
                log.exception("startup: workflow engine init failed")
            try:  # warm the scale-to-zero churn endpoint so the first review is fast
                ws().serving_endpoints.query(name=S.churn_endpoint, dataframe_records=[{
                    "avg_utilization_pct": 50.0, "utilization_trend_pct": 0.0, "trouble_tickets_90d": 1.0,
                    "outage_minutes_90d": 30.0, "arpu_change_pct": 0.0, "competitor_quote_flag": 0.0,
                    "nps_score": 20.0, "days_to_contract_end": 60.0, "max_days_past_due": 0.0,
                    "pending_disconnect_flag": 0.0}])
            except Exception as e:
                log.warning("churn endpoint warm-up failed: %s", e)
        threading.Thread(target=boot, daemon=True).start()
        yield

    @staticmethod
    def __call__() -> None:  # not used as a request dependency
        return None


# ================================================================== models
class NewRun(BaseModel):
    request: str


class Clarify(BaseModel):
    answer: str


class Approve(BaseModel):
    decisions: dict[str, str]   # account_id -> approved | rejected


# ================================================================== misc
@router.get("/version", response_model=VersionOut, operation_id="version")
async def version():
    return VersionOut.from_metadata()


@router.get("/me", operation_id="me")
def me(p: Principal = Depends(current_principal)) -> dict[str, Any]:
    return p.as_dict()


@router.get("/config", operation_id="config")
def config(p: Principal = Depends(require_member)) -> dict[str, Any]:
    host = ws().config.host.rstrip("/")
    eid = experiment_id()
    try:
        sf_url = mock_sf_url()
    except Exception:
        sf_url = None
    return {
        "spec_schema": RetentionSpec.model_json_schema(),
        "metric_definitions": METRIC_DEFINITIONS,
        "approval_threshold_pct": S.approval_threshold_pct,
        "require_different_approver": S.require_different_approver,
        "links": {
            "mock_salesforce": sf_url,
            "experiment": f"{host}/ml/experiments/{eid}/traces?o={workspace_id()}" if eid else None,
            "dashboard": f"{host}/dashboardsv3/{S.dashboard_id}/published?o={workspace_id()}" if S.dashboard_id else None,
        },
        "llm_endpoint": S.llm_endpoint, "churn_endpoint": S.churn_endpoint,
    }


# ================================================================== business user flow
@router.post("/runs", operation_id="createRun")
def create_run(body: NewRun, p: Principal = Depends(require_manager("Requesting a retention review"))):
    if not body.request.strip():
        raise HTTPException(400, "empty request")
    return {"run_id": runner.start(requested_by=p.email, request_text=body.request.strip())}


@router.get("/runs", operation_id="listRuns")
def list_runs(p: Principal = Depends(require_member)):
    return {"runs": registry.list_runs(requested_by=p.email)}


def _detail(run_id: str) -> dict[str, Any]:
    run = registry.get_run(run_id)
    if not run:
        raise HTTPException(404, "run not found")
    out: dict[str, Any] = {"run": run, "steps": registry.steps(run_id)}
    if run["workflow"] == "retention_review":
        snap = runner.snapshot(run_id)
        v = snap["values"]
        ex = v.get("extract") or {}
        out.update({
            "interrupt": snap["interrupt"],
            "active": runner.is_active(run_id),
            "intake": v.get("intake"),
            "spec": v.get("spec"),
            "queries": ex.get("queries", []),
            "extract_counts": {k: len(ex.get(k, [])) for k in ("contracts", "billing", "disconnects")},
            "gate": v.get("gate"),
            "recommendations": registry.recommendations(run_id) if v.get("recommendations") else [],
            "drafts": v.get("recommendations") or [],
            "sf_result": v.get("sf_result"),
            "messages": v.get("messages", []),
        })
    out["sf_writes"] = registry.sf_writes(run_id)
    out["trace_links"] = [{"trace_id": t, "url": runner.trace_url(t)} for t in (run.get("trace_ids") or [])]
    return out


@router.get("/runs/{run_id}", operation_id="getRun")
def get_run(run_id: str, p: Principal = Depends(require_member)):
    d = _detail(run_id)
    if not (p.is_operator or p.is_manager):
        raise HTTPException(403, "not allowed")
    return d


@router.post("/runs/{run_id}/clarify", operation_id="clarifyRun")
def clarify(run_id: str, body: Clarify, p: Principal = Depends(require_manager("Answering a clarification"))):
    run = registry.get_run(run_id)
    if not run or run["status"] != "NEEDS_CLARIFICATION":
        raise HTTPException(409, "run is not waiting for clarification")
    if run["requested_by"] != p.email:
        raise HTTPException(403, "only the requester can answer the clarifying question")
    runner.resume(run_id, body.answer)
    return {"ok": True}


@router.get("/approvals", operation_id="listApprovals")
def approvals(p: Principal = Depends(require_manager("Viewing the approval inbox", audit_allowed=False))):
    return {"approvals": registry.pending_approvals()}


@router.post("/runs/{run_id}/approve", operation_id="approveRun")
def approve(run_id: str, body: Approve, p: Principal = Depends(require_manager("Approving retention offers"))):
    run = registry.get_run(run_id)
    if not run or run["status"] != "AWAITING_APPROVAL":
        raise HTTPException(409, "run is not waiting for approval")
    if S.require_different_approver and run["requested_by"] == p.email:
        raise HTTPException(403, "separation of duties: the requester cannot approve their own offers")
    registry.decide(run_id, body.decisions, p.email)
    runner.resume(run_id, {"decisions": body.decisions, "approver": p.email})
    return {"ok": True}


@router.post("/runs/{run_id}/rerun-sf-write", operation_id="rerunSfWrite")
def rerun_sf_write(run_id: str, p: Principal = Depends(require_manager("Re-running the Salesforce step"))):
    """Re-executes ONLY the Salesforce step with the same inputs: proves no duplicate Tasks."""
    run = registry.get_run(run_id)
    if not run or run["status"] != "COMPLETED":
        raise HTTPException(409, "only completed runs can re-run the Salesforce step")
    v = runner.snapshot(run_id)["values"]
    from datetime import datetime, timezone
    import time
    started, t0 = datetime.now(timezone.utc), time.perf_counter()
    result = write_tasks(v, rerun=True)
    registry.step_event(run_id, "sf_write (re-run)", "ok", started,
                        latency_ms=int((time.perf_counter() - t0) * 1000),
                        detail={k: val for k, val in result.items() if k != "records"})
    return result


# ================================================================== operator view
@router.get("/operator/runs", operation_id="operatorRuns")
def operator_runs(p: Principal = Depends(require_operator("Viewing the operator console"))):
    runs = registry.list_runs(limit=200)
    for r in runs:
        r["trace_links"] = [{"trace_id": t, "url": runner.trace_url(t)} for t in (r.get("trace_ids") or [])]
    return {"runs": runs, "denials": registry.access_denials(25)}


@router.get("/operator/runs/{run_id}", operation_id="operatorRun")
def operator_run(run_id: str, p: Principal = Depends(require_operator("Viewing the operator console"))):
    d = _detail(run_id)
    ids = d["run"].get("sf_query_ids") or []
    if ids:
        try:
            in_list = ",".join(f"'{i}'" for i in ids if all(ch.isalnum() or ch == "-" for ch in i))
            _, rows, _, _ = run_sql(ws(), S.warehouse_id, f"""
                SELECT query_id, query_name, role_name, warehouse_name, user_name, query_tag, rows_produced,
                       execution_ms, CAST(start_time AS STRING) AS start_time, databricks_statement_id
                FROM `{S.catalog}`.`{S.sf_schema}`.query_history WHERE query_id IN ({in_list})
                ORDER BY start_time""")
            d["snowflake_query_history"] = rows
        except Exception as e:
            d["snowflake_query_history_error"] = str(e)
    return d


@router.post("/operator/batches/{batch_id}/rollback", operation_id="rollbackBatch")
def rollback(batch_id: str, p: Principal = Depends(require_operator("Rolling back a Salesforce batch"))):
    ctx = WriteContext(run_id=f"ROLLBACK-{batch_id}", source="interactive", workflow="rollback",
                       requested_by=p.email)
    return sf_writer().rollback_batch(batch_id, ctx)
