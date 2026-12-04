# Scheduled job (no human in the loop): create MQO__c records for synthetic prospects.
#
# Same governed path as the interactive workflow:
#   * runs as SP telcompany-sf-writer (job run_as)       -> same service identity
#   * telcompany_core.SalesforceWriter                   -> same writer (idempotent upsert, limits, retry)
#   * audit.sf_write_log + rr.runs / rr.step_events      -> same audit trail + operator view
# Skips any prospect that already has an OPEN MQO in Salesforce.
from __future__ import annotations

import time
from datetime import datetime, timezone

from databricks.sdk import WorkspaceClient
from databricks.sdk.runtime import dbutils
from pyspark.sql import SparkSession

import os, sys  # noqa: E401
sys.path.insert(0, os.path.dirname(os.getcwd()))  # make src/ importable (job tasks run with cwd = this script's folder)

from telcompany_core import AuditLog, Lakebase, SalesforceWriter, WriteContext
from telcompany_core.jobparams import params
from telcompany_core.sf_writer import external_id

try:
    import mlflow
except Exception:  # pragma: no cover
    mlflow = None

p = params("catalog", "schema", "secret_scope", "mock_sf_app", "lakebase_endpoint", "experiment_path",
           batch_size="20", job_run_id="local", job_id="")
spark = SparkSession.builder.getOrCreate()
w = WorkspaceClient()
me = w.current_user.me()
identity = me.display_name or me.user_name
RUN_ID = f"MQO-{p['job_run_id']}"

lb = Lakebase(w, p["lakebase_endpoint"], "workflow_state")
audit = AuditLog(lb)


def secret(k: str) -> str:
    return dbutils.secrets.get(p["secret_scope"], k)


def run_upd(sql: str, args: tuple) -> None:
    with lb.connect() as c, c.cursor() as cur:
        cur.execute(sql, args)


def step(name: str, started: datetime, t0: float, status: str = "ok", detail: dict | None = None) -> None:
    import json
    run_upd("""INSERT INTO rr.step_events (run_id, step, status, started_at, latency_ms, detail)
               VALUES (%s, %s, %s, %s, %s, %s::jsonb)""",
            (RUN_ID, name, status, started, int((time.perf_counter() - t0) * 1000), json.dumps(detail, default=str)))
    run_upd("UPDATE rr.runs SET current_step = %s, updated_at = now() WHERE run_id = %s", (name, RUN_ID))


run_upd("""INSERT INTO rr.runs (run_id, thread_id, workflow, source, status, current_step, requested_by, request_text)
           VALUES (%s, %s, 'mqo_batch', 'scheduled', 'RUNNING', 'load_candidates', %s, %s)
           ON CONFLICT (run_id) DO NOTHING""",
        (RUN_ID, RUN_ID, f"job:{p['job_id']} (run_as {identity})",
         "Scheduled: create MQOs for today's marketing-qualified prospects"))


def main() -> dict:
    # 1) candidates (Databricks)
    s, t0 = datetime.now(timezone.utc), time.perf_counter()
    rows = (spark.table(f"`{p['catalog']}`.`{p['schema']}`.mqo_prospect_candidates")
            .orderBy("prospect_id").limit(int(p["batch_size"])).toPandas().to_dict("records"))
    step("load_candidates", s, t0, detail={"candidates": len(rows)})

    writer = SalesforceWriter(
        host=w.config.host, base_url=w.apps.get(p["mock_sf_app"]).url,
        writer_client_id=secret("writer_client_id"), writer_client_secret=secret("writer_client_secret"),
        sf_client_id=secret("sf_client_id"), sf_client_secret=secret("sf_client_secret"), audit=audit)
    ctx = WriteContext(run_id=RUN_ID, source="scheduled", workflow="mqo_batch",
                       requested_by=f"job:{p['job_id']}", approved_by=None)

    # 2) dedupe against open MQOs in Salesforce
    s, t0 = datetime.now(timezone.utc), time.perf_counter()
    open_ids = writer.open_mqo_prospects([r["prospect_id"] for r in rows])
    todo = [r for r in rows if r["prospect_id"] not in open_ids]
    skipped = [r for r in rows if r["prospect_id"] in open_ids]
    writer.skip("MQO__c", [(external_id(r["prospect_id"], str(r["scored_date"]), prefix="MQO"), r["prospect_id"])
                           for r in skipped], ctx, "prospect already has an open MQO")
    step("dedupe_open_mqos", s, t0, detail={"open_mqo_prospects": sorted(open_ids), "to_create": len(todo)})

    # 3) write through the shared writer
    s, t0 = datetime.now(timezone.utc), time.perf_counter()
    records = [{
        "External_Id__c": external_id(r["prospect_id"], str(r["scored_date"]), prefix="MQO"),
        "Name": f"MQO {r['prospect_id']} {r['company']}"[:80],
        "Prospect__c": r["prospect_id"], "Company__c": r["company"], "Status__c": "Open",
        "Intent_Score__c": float(r["intent_score"]), "Product_Interest__c": r["product_interest"],
        "Source__c": r["source"], "OwnerId": r["owner_sf_id"], "Run_Id__c": RUN_ID,
    } for r in todo]
    res = writer.upsert("MQO__c", records, ctx, business_keys=[r["prospect_id"] for r in todo]) if records else None
    summary = (res.summary() if res else {"created": 0, "existing": 0, "failed": 0, "retried": 0, "confirmed": 0,
                                          "batch_id": ctx.batch_id})
    summary.update({"candidates": len(rows), "skipped_open_mqo": len(skipped)})
    step("write_mqos", s, t0, detail=summary)
    ids = list(res.confirmed_ids.values()) if res else []
    import json
    run_upd("""UPDATE rr.runs SET status = 'COMPLETED', current_step = 'done', summary = %s::jsonb,
                 sf_record_ids = %s, completed_at = now(), updated_at = now() WHERE run_id = %s""",
            (json.dumps(summary), ids, RUN_ID))
    return summary


if mlflow is not None:
    mlflow.set_experiment(p["experiment_path"])
    with mlflow.start_span(name="mqo_batch", span_type="CHAIN") as root:
        mlflow.update_current_trace(tags={"run_id": RUN_ID, "workflow": "mqo_batch", "source": "scheduled"})
        try:
            out = main()
            root.set_outputs(out)
        except Exception as e:
            run_upd("UPDATE rr.runs SET status='FAILED', error=%s, completed_at=now() WHERE run_id=%s",
                    (str(e)[:2000], RUN_ID))
            raise
        trace_id = root.trace_id
    run_upd("UPDATE rr.runs SET trace_ids = array_append(trace_ids, %s) WHERE run_id = %s", (trace_id, RUN_ID))
else:
    out = main()
print(out)
