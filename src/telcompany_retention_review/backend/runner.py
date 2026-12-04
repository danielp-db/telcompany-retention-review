"""Durable execution: LangGraph + Lakebase checkpointer.

* Every step's state is checkpointed in Lakebase (schema `lg`), keyed by thread_id = run_id.
* A run waiting for clarification / approval holds NO process resources; the browser can close
  and the app can be redeployed. The next action resumes the same thread with Command(resume=...).
* On startup, any run left RUNNING (e.g. the app restarted mid-step) is resumed from its last
  checkpoint.
"""
from __future__ import annotations

import logging
import threading
import uuid
from concurrent.futures import ThreadPoolExecutor
from typing import Any

from langgraph.checkpoint.postgres import PostgresSaver
from langgraph.types import Command

from . import registry
from .services import experiment_id, lakebase
from .settings import SETTINGS as S
from .workflow import build_graph

log = logging.getLogger("telcompany.runner")

try:
    import mlflow
except Exception:  # pragma: no cover
    mlflow = None  # type: ignore

_EXEC = ThreadPoolExecutor(max_workers=6, thread_name_prefix="run")
_GRAPH = None
_LOCK = threading.Lock()
_ACTIVE: set[str] = set()


def graph():
    global _GRAPH
    with _LOCK:
        if _GRAPH is None:
            # LangGraph's checkpoint tables live in schema lg (created by Setup, granted to the app SP).
            saver = PostgresSaver(_lg_pool())  # type: ignore[arg-type]
            saver.setup()
            _GRAPH = build_graph(saver)
        return _GRAPH


def _lg_pool():
    from psycopg_pool import ConnectionPool
    import psycopg
    lb = lakebase()

    class _OAuthConnection(psycopg.Connection):  # type: ignore[type-arg]
        @classmethod
        def connect(cls, conninfo: str = "", **kwargs):  # type: ignore[override]
            kwargs["password"] = lb.token()
            return super().connect(conninfo, **kwargs)

    def _configure(conn):
        conn.execute("SET search_path TO lg")

    return ConnectionPool(conninfo=lb.conninfo(), connection_class=_OAuthConnection,
                          kwargs={"autocommit": True, "prepare_threshold": 0},
                          configure=_configure, min_size=1, max_size=8, max_lifetime=45 * 60,
                          check=ConnectionPool.check_connection, open=True)


def init_tracing() -> None:
    if mlflow is None:
        return
    try:
        mlflow.set_tracking_uri("databricks")
        if experiment_id():
            mlflow.set_experiment(experiment_id=experiment_id())
        mlflow.langchain.autolog()
    except Exception as e:  # tracing must never block the app
        log.warning("tracing disabled: %s", e)


# ------------------------------------------------------------------ public API
def start(*, requested_by: str, request_text: str) -> str:
    run_id = f"RR-{uuid.uuid4().hex[:8].upper()}"
    registry.create_run(run_id, requested_by=requested_by, request_text=request_text)
    state = {"run_id": run_id, "requested_by": requested_by, "request_text": request_text,
             "messages": [{"role": "user", "content": request_text}]}
    _submit(run_id, state)
    return run_id


def resume(run_id: str, value: Any) -> None:
    registry.update_run(run_id, status="RUNNING")
    _submit(run_id, Command(resume=value))


def snapshot(run_id: str) -> dict[str, Any]:
    st = graph().get_state({"configurable": {"thread_id": run_id}})
    interrupts = [i.value for t in (st.tasks or []) for i in (t.interrupts or [])]
    return {"values": st.values or {}, "next": list(st.next or []), "interrupt": interrupts[0] if interrupts else None}


def resume_orphans() -> None:
    """Runs left RUNNING by a restart/redeploy continue from their last checkpoint."""
    try:
        for run_id in registry.runs_in_status("RUNNING"):
            log.info("resuming orphaned run %s", run_id)
            _submit(run_id, None)
    except Exception as e:
        log.warning("orphan resume failed: %s", e)


def is_active(run_id: str) -> bool:
    return run_id in _ACTIVE


# ------------------------------------------------------------------ internals
def _submit(run_id: str, inp: Any) -> None:
    _EXEC.submit(_drive, run_id, inp)


def _drive(run_id: str, inp: Any) -> None:
    if run_id in _ACTIVE:
        return
    _ACTIVE.add(run_id)
    config = {"configurable": {"thread_id": run_id}}
    trace_id = None
    try:
        if mlflow is not None:
            with mlflow.start_span(name="retention_review", span_type="CHAIN") as root:
                root.set_inputs({"run_id": run_id, "resume": inp is None or isinstance(inp, Command)})
                mlflow.update_current_trace(tags={"run_id": run_id, "workflow": "retention_review",
                                                  "source": "interactive"})
                graph().invoke(inp, config)
                trace_id = root.trace_id
        else:
            graph().invoke(inp, config)
        snap = snapshot(run_id)
        intr = snap["interrupt"]
        fields: dict[str, Any] = {}
        if trace_id:
            fields["trace_ids"] = [trace_id]
        if intr:
            fields["status"] = "NEEDS_CLARIFICATION" if intr.get("type") == "clarify" else "AWAITING_APPROVAL"
        registry.update_run(run_id, **fields)
    except Exception as e:
        log.exception("run %s failed", run_id)
        registry.update_run(run_id, status="FAILED", error=str(e)[:2000],
                            **({"trace_ids": [trace_id]} if trace_id else {}))
    finally:
        _ACTIVE.discard(run_id)


def trace_url(trace_id: str) -> str | None:
    from .services import ws, workspace_id
    eid = experiment_id()
    if not eid:
        return None
    host = ws().config.host.rstrip("/")
    return f"{host}/ml/experiments/{eid}/traces?o={workspace_id()}&selectedEvaluationId={trace_id}"


__all__ = ["start", "resume", "snapshot", "resume_orphans", "graph", "init_tracing", "trace_url", "S"]
