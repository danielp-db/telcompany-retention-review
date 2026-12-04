"""The ONE governed Salesforce writer.

Used verbatim by:
  * the interactive Retention Review workflow (follow-up Tasks after approval), and
  * the scheduled MQO batch job (MQO__c records, no human in the loop).

Guarantees
  * One service identity: Databricks SP `telcompany-sf-writer` (M2M OAuth) calls Salesforce
    as one integration user. The human requester/approver is recorded, never used to write.
  * Idempotent: every record is upserted by a deterministic External_Id__c, so re-running a
    step never creates duplicates (Salesforce returns created=false for existing keys).
  * Dedup for MQOs: prospects with an open MQO are skipped before any write.
  * Limits: composite batches of <=200 records, Sforce-Limit-Info throttling, retry with
    backoff for retryable per-record errors, allOrNone=false for partial failures.
  * Confirmation: record IDs are read back from Salesforce after the write.
  * Reversible: rollback_batch(batch_id) deletes what a batch created.
  * Audited: every record outcome -> audit.sf_write_log (Lakebase).

Points at the MOCK Salesforce app; swap `base_url` + creds for a real sandbox.
"""
from __future__ import annotations

import hashlib
import time
import uuid
from dataclasses import dataclass, field
from typing import Any, Callable

import requests
from databricks.sdk import WorkspaceClient

from .audit import AuditLog
from .tracing import span

API = "/services/data/v61.0"
BATCH_SIZE = 200
RETRYABLE = {"UNABLE_TO_LOCK_ROW", "REQUEST_LIMIT_EXCEEDED", "SERVER_UNAVAILABLE"}
SERVICE_IDENTITY = "telcompany-sf-writer"


def external_id(*parts: Any, prefix: str) -> str:
    """Deterministic idempotency key (stable across re-runs of the same logical step)."""
    h = hashlib.sha1("|".join(str(p) for p in parts).encode()).hexdigest()[:16].upper()
    return f"{prefix}-{h}"


@dataclass
class WriteContext:
    run_id: str
    source: str                   # interactive | scheduled
    workflow: str                 # retention_review | mqo_batch
    requested_by: str | None = None
    approved_by: str | None = None
    batch_id: str = field(default_factory=lambda: f"B-{uuid.uuid4().hex[:10].upper()}")


@dataclass
class RecordOutcome:
    external_id: str
    status: str                   # created | existing | skipped | failed | rolled_back
    sf_id: str | None = None
    error: str | None = None
    attempt: int = 1
    key: str | None = None        # caller's business key (account_id, prospect_id, ...)


@dataclass
class WriteResult:
    sobject: str
    batch_id: str
    outcomes: list[RecordOutcome]
    confirmed_ids: dict[str, str]  # external_id -> Salesforce Id, read back after write
    api_usage: str | None = None
    elapsed_ms: int = 0

    def count(self, status: str) -> int:
        return sum(1 for o in self.outcomes if o.status == status)

    def summary(self) -> dict[str, Any]:
        return {
            "sobject": self.sobject,
            "batch_id": self.batch_id,
            "created": self.count("created"),
            "existing": self.count("existing"),
            "skipped": self.count("skipped"),
            "failed": self.count("failed"),
            "retried": sum(1 for o in self.outcomes if o.attempt > 1),
            "confirmed": len(self.confirmed_ids),
            "api_usage": self.api_usage,
            "elapsed_ms": self.elapsed_ms,
        }


class SalesforceWriter:
    def __init__(
        self,
        *,
        host: str,
        base_url: str,
        writer_client_id: str,
        writer_client_secret: str,
        sf_client_id: str,
        sf_client_secret: str,
        audit: AuditLog,
        sleep: Callable[[float], None] = time.sleep,
    ):
        self.base_url = base_url.rstrip("/")
        self.audit = audit
        self.sleep = sleep
        self._sf_client = (sf_client_id, sf_client_secret)
        # Databricks identity used to reach the Salesforce endpoint: the writer SP (M2M).
        self._dbx = WorkspaceClient(host=host, client_id=writer_client_id,
                                    client_secret=writer_client_secret, auth_type="oauth-m2m")
        self._sf_token: str | None = None
        self.sf_user: str | None = None
        self.api_usage: str | None = None
        self.http = requests.Session()

    # ------------------------------------------------------------------ http
    def _headers(self) -> dict[str, str]:
        h = dict(self._dbx.config.authenticate())  # Authorization: Bearer <writer SP token>
        if self._sf_token:
            h["X-SFDC-Authorization"] = f"Bearer {self._sf_token}"
        return h

    def login(self) -> None:
        r = self.http.post(
            f"{self.base_url}/services/oauth2/token",
            data={"grant_type": "client_credentials", "client_id": self._sf_client[0],
                  "client_secret": self._sf_client[1]},
            headers=self._headers(), timeout=30,
        )
        r.raise_for_status()
        body = r.json()
        self._sf_token = body["access_token"]
        self.sf_user = body.get("username")

    def _req(self, method: str, path: str, **kw) -> requests.Response:
        if self._sf_token is None:
            self.login()
        for attempt in range(5):
            r = self.http.request(method, f"{self.base_url}{path}", headers=self._headers(),
                                  timeout=60, **kw)
            self._track_limits(r)
            if r.status_code == 401 and attempt == 0:
                self.login()
                continue
            if r.status_code in (429, 503):
                self.sleep(min(2 ** attempt, 10))
                continue
            r.raise_for_status()
            return r
        r.raise_for_status()
        return r

    def _track_limits(self, r: requests.Response) -> None:
        info = r.headers.get("Sforce-Limit-Info")  # "api-usage=123/15000"
        if not info:
            return
        self.api_usage = info.split("=", 1)[-1]
        try:
            used, cap = (int(x) for x in self.api_usage.split("/"))
            if cap and used / cap > 0.9:
                self.sleep(2.0)  # back off near the daily API cap
        except ValueError:
            pass

    # ----------------------------------------------------------------- reads
    def query(self, soql: str) -> list[dict[str, Any]]:
        r = self._req("GET", f"{API}/query", params={"q": soql})
        return r.json().get("records", [])

    def open_mqo_prospects(self, prospect_ids: list[str]) -> set[str]:
        if not prospect_ids:
            return set()
        ids = ",".join(f"'{p}'" for p in prospect_ids)
        recs = self.query(f"SELECT Id, Prospect__c FROM MQO__c WHERE Status__c = 'Open' "
                          f"AND Prospect__c IN ({ids})")
        return {r["Prospect__c"] for r in recs}

    # ---------------------------------------------------------------- writes
    def upsert(
        self,
        sobject: str,
        records: list[dict[str, Any]],
        ctx: WriteContext,
        *,
        key_field: str = "External_Id__c",
        business_keys: list[str] | None = None,
        max_attempts: int = 3,
    ) -> WriteResult:
        t0 = time.perf_counter()
        keys = business_keys or [None] * len(records)
        outcomes: dict[str, RecordOutcome] = {}
        with span(f"sf_writer.upsert:{sobject}", "TOOL", run_id=ctx.run_id, source=ctx.source,
                  batch_id=ctx.batch_id, records=len(records)) as sp:
            pending = list(zip(records, keys))
            attempt = 1
            while pending and attempt <= max_attempts:
                retry: list[tuple[dict[str, Any], Any]] = []
                for i in range(0, len(pending), BATCH_SIZE):
                    chunk = pending[i:i + BATCH_SIZE]
                    body = {"allOrNone": False, "records": [
                        {"attributes": {"type": sobject}, **rec} for rec, _ in chunk]}
                    resp = self._req("PATCH", f"{API}/composite/sobjects/{sobject}/{key_field}",
                                     json=body).json()
                    for (rec, bkey), res in zip(chunk, resp):
                        ext = rec[key_field]
                        if res.get("success"):
                            outcomes[ext] = RecordOutcome(
                                ext, "created" if res.get("created") else "existing",
                                res.get("id"), attempt=attempt, key=bkey)
                        else:
                            err = (res.get("errors") or [{}])[0]
                            code = err.get("statusCode", "UNKNOWN")
                            if code in RETRYABLE and attempt < max_attempts:
                                retry.append((rec, bkey))
                            outcomes[ext] = RecordOutcome(
                                ext, "failed", None, f"{code}: {err.get('message', '')}",
                                attempt=attempt, key=bkey)
                if retry:
                    self.sleep(0.5 * 2 ** (attempt - 1))
                pending = retry
                attempt += 1

            confirmed = self._confirm(sobject, key_field, list(outcomes))
            result = WriteResult(sobject, ctx.batch_id, list(outcomes.values()), confirmed,
                                 self.api_usage, int((time.perf_counter() - t0) * 1000))
            sp.set_outputs(result.summary())

        self._audit(sobject, "upsert", result.outcomes, ctx, records, key_field)
        return result

    def _confirm(self, sobject: str, key_field: str, ext_ids: list[str]) -> dict[str, str]:
        out: dict[str, str] = {}
        for i in range(0, len(ext_ids), 100):
            ids = ",".join(f"'{e}'" for e in ext_ids[i:i + 100])
            for r in self.query(f"SELECT Id, {key_field} FROM {sobject} WHERE {key_field} IN ({ids})"):
                out[r[key_field]] = r["Id"]
        return out

    def skip(self, sobject: str, items: list[tuple[str, str]], ctx: WriteContext,
             reason: str) -> list[RecordOutcome]:
        """Record deliberate skips (e.g. prospect already has an open MQO)."""
        outs = [RecordOutcome(ext, "skipped", None, reason, key=key) for ext, key in items]
        self._audit(sobject, "skip", outs, ctx, None, None)
        return outs

    def rollback_batch(self, batch_id: str, ctx: WriteContext) -> dict[str, Any]:
        """Reverse a bad batch: delete every record that batch created (not pre-existing ones)."""
        created = self.audit.created_in_batch(batch_id)
        deleted: list[RecordOutcome] = []
        by_obj: dict[str, list[dict[str, Any]]] = {}
        for c in created:
            by_obj.setdefault(c["sobject"], []).append(c)
        with span("sf_writer.rollback_batch", "TOOL", batch_id=batch_id, records=len(created)):
            for sobject, rows in by_obj.items():
                for i in range(0, len(rows), BATCH_SIZE):
                    chunk = rows[i:i + BATCH_SIZE]
                    resp = self._req("DELETE", f"{API}/composite/sobjects",
                                     params={"ids": ",".join(r["sf_id"] for r in chunk),
                                             "allOrNone": "false"}).json()
                    for row, res in zip(chunk, resp):
                        deleted.append(RecordOutcome(
                            row["external_id"], "rolled_back" if res.get("success") else "failed",
                            row["sf_id"], None if res.get("success") else str(res.get("errors"))))
                ctx_obj = WriteContext(ctx.run_id, ctx.source, ctx.workflow, ctx.requested_by,
                                       ctx.approved_by, batch_id)
                self._audit(sobject, "delete", [d for d in deleted], ctx_obj, None, None)
        return {"batch_id": batch_id, "rolled_back": sum(d.status == "rolled_back" for d in deleted),
                "failed": sum(d.status == "failed" for d in deleted)}

    # ----------------------------------------------------------------- audit
    def _audit(self, sobject: str, op: str, outcomes: list[RecordOutcome], ctx: WriteContext,
               records: list[dict[str, Any]] | None, key_field: str | None) -> None:
        payloads = {r[key_field]: r for r in records} if (records and key_field) else {}
        self.audit.record({
            "run_id": ctx.run_id, "source": ctx.source, "workflow": ctx.workflow,
            "requested_by": ctx.requested_by, "approved_by": ctx.approved_by,
            "service_identity": SERVICE_IDENTITY, "sf_user": self.sf_user,
            "sobject": sobject, "operation": op, "external_id": o.external_id,
            "sf_id": o.sf_id, "status": o.status, "error": o.error, "batch_id": ctx.batch_id,
            "attempt": o.attempt, "latency_ms": None, "payload": payloads.get(o.external_id),
        } for o in outcomes)
