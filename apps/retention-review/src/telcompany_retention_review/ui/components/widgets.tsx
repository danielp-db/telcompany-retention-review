import { CheckCircle2, CircleDashed, Clock, ExternalLink, Loader2, PauseCircle, ShieldAlert, XCircle } from "lucide-react";
import type { ReactNode } from "react";

import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { PIPELINE, STATUS, STEP_LABEL, usd, type Check, type Query, type SfWrite, type Step, type TraceLink } from "@/lib/rr";

export function StatusBadge({ status }: { status: string }) {
  const s = STATUS[status] ?? { label: status, cls: "bg-slate-100 text-slate-700 border-slate-200" };
  return <span className={`inline-flex items-center rounded-full border px-2 py-0.5 text-xs font-medium ${s.cls}`}>{s.label}</span>;
}

export function Section({ title, right, children }: { title: ReactNode; right?: ReactNode; children: ReactNode }) {
  return (
    <Card className="shadow-none">
      <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-3">
        <CardTitle className="text-sm font-semibold">{title}</CardTitle>
        {right}
      </CardHeader>
      <CardContent>{children}</CardContent>
    </Card>
  );
}

const ICON: Record<string, ReactNode> = {
  ok: <CheckCircle2 className="h-4 w-4 text-emerald-600" />,
  failed: <XCircle className="h-4 w-4 text-red-600" />,
  blocked: <ShieldAlert className="h-4 w-4 text-red-600" />,
  waiting: <PauseCircle className="h-4 w-4 text-violet-600" />,
  running: <Loader2 className="h-4 w-4 animate-spin text-blue-600" />,
  pending: <CircleDashed className="h-4 w-4 text-slate-300" />,
};

/** Planned pipeline with the latest event per step. */
export function StepTimeline({ steps, current, status }: { steps: Step[]; current: string | null; status: string }) {
  const last: Record<string, Step> = {};
  for (const s of steps) last[s.step] = s;
  const names = [...PIPELINE];
  if (last["clarify"]) names.splice(1, 0, "clarify");
  if (last["sf_write (re-run)"]) names.push("sf_write (re-run)");
  return (
    <ol className="space-y-1.5">
      {names.map((n) => {
        const ev = last[n];
        let st = ev?.status ?? "pending";
        if (!ev && n === current && status === "RUNNING") st = "running";
        if (ev?.status === "waiting" && current === n && status === "RUNNING") st = "running";
        return (
          <li key={n} className="flex items-center gap-2 text-sm">
            {ICON[st] ?? ICON.pending}
            <span className={st === "pending" ? "text-slate-400" : ""}>{STEP_LABEL[n] ?? n}</span>
            {ev && <span className="ml-auto flex items-center gap-1 text-xs tabular-nums text-slate-500"><Clock className="h-3 w-3" />{(ev.latency_ms / 1000).toFixed(1)}s</span>}
          </li>
        );
      })}
    </ol>
  );
}

export function QueriesTable({ queries }: { queries: Query[] }) {
  return (
    <table className="w-full text-xs">
      <thead><tr className="border-b text-left text-slate-500">
        <th className="py-1.5 pr-2 font-medium">Query</th><th className="pr-2 font-medium">Snowflake query ID</th>
        <th className="pr-2 font-medium">Role / warehouse</th><th className="pr-2 text-right font-medium">Rows</th><th className="text-right font-medium">ms</th>
      </tr></thead>
      <tbody>
        {queries.map((q) => (
          <tr key={q.query_id} className="border-b last:border-0" title={q.sql}>
            <td className="py-1.5 pr-2 font-medium">{q.name}</td>
            <td className="pr-2 font-mono text-[11px]">{q.query_id}</td>
            <td className="pr-2 text-slate-600">{q.role} / {q.warehouse}</td>
            <td className="pr-2 text-right tabular-nums">{q.rows}</td>
            <td className="text-right tabular-nums">{q.elapsed_ms}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

export function GateChecks({ checks }: { checks: Check[] }) {
  return (
    <div className="space-y-2">
      {checks.map((c) => (
        <div key={c.name} className={`rounded-md border p-3 ${c.passed ? "border-emerald-200 bg-emerald-50/50" : "border-red-300 bg-red-50"}`}>
          <div className="flex items-center gap-2 text-sm font-medium">
            {c.passed ? <CheckCircle2 className="h-4 w-4 text-emerald-600" /> : <XCircle className="h-4 w-4 text-red-600" />}
            {c.description}
          </div>
          {!c.passed && <pre className="mt-2 overflow-auto whitespace-pre-wrap rounded bg-white/70 p-2 text-[11px] text-red-900">{JSON.stringify(c.detail, null, 2)}</pre>}
          {c.passed && c.name === "record_counts_reconcile" && (
            <div className="mt-1 text-xs text-emerald-800">Snowflake rows {c.detail.snowflake_rows} = Databricks rows {c.detail.databricks_rows}</div>
          )}
        </div>
      ))}
    </div>
  );
}

export function SfWritesTable({ writes }: { writes: SfWrite[] }) {
  if (!writes.length) return <div className="text-xs text-slate-500">No Salesforce writes yet.</div>;
  return (
    <div className="overflow-auto">
      <table className="w-full text-xs">
        <thead><tr className="border-b text-left text-slate-500">
          {["Time", "Source", "Object", "Op", "Status", "External Id", "Salesforce Id", "Try", "Service identity", "Batch"].map((h) => <th key={h} className="py-1.5 pr-2 font-medium">{h}</th>)}
        </tr></thead>
        <tbody>
          {writes.map((w, i) => (
            <tr key={i} className="border-b last:border-0">
              <td className="whitespace-nowrap py-1 pr-2">{new Date(w.ts).toLocaleTimeString()}</td>
              <td className="pr-2">{w.source}</td>
              <td className="pr-2">{w.sobject}</td>
              <td className="pr-2">{w.operation}</td>
              <td className="pr-2"><WriteStatus s={w.status} err={w.error} /></td>
              <td className="pr-2 font-mono text-[11px]">{w.external_id}</td>
              <td className="pr-2 font-mono text-[11px] text-[#0176d3]">{w.sf_id ?? "—"}</td>
              <td className="pr-2 tabular-nums">{w.attempt}</td>
              <td className="pr-2">{w.service_identity} <span className="text-slate-400">as {w.sf_user}</span></td>
              <td className="font-mono text-[11px]">{w.batch_id}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function WriteStatus({ s, err }: { s: string; err?: string | null }) {
  const cls: Record<string, string> = {
    created: "bg-emerald-100 text-emerald-800", existing: "bg-slate-100 text-slate-700",
    skipped: "bg-amber-100 text-amber-900", failed: "bg-red-100 text-red-800", rolled_back: "bg-slate-200 text-slate-600 line-through",
  };
  return <span title={err ?? undefined} className={`rounded px-1.5 py-0.5 text-[11px] font-medium ${cls[s] ?? "bg-slate-100"}`}>{s === "existing" ? "existing (no dup)" : s}</span>;
}

export function TraceLinks({ links }: { links: TraceLink[] }) {
  if (!links?.length) return <span className="text-xs text-slate-400">—</span>;
  return (
    <span className="flex flex-wrap gap-2">
      {links.map((l, i) => l.url ? (
        <a key={l.trace_id} href={l.url} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 text-xs text-blue-700 hover:underline">
          trace {i + 1}<ExternalLink className="h-3 w-3" />
        </a>
      ) : <span key={l.trace_id} className="font-mono text-[11px]">{l.trace_id}</span>)}
    </span>
  );
}

export function Cost({ tokensIn, tokensOut, cost }: { tokensIn: number; tokensOut: number; cost: number }) {
  return <span className="tabular-nums">{(tokensIn + tokensOut).toLocaleString()} tok · {usd(cost)} <span className="text-slate-400">est.</span></span>;
}

export function Denied({ err }: { err: any }) {
  const d = err?.body?.detail ?? {};
  return (
    <div className="rounded-lg border border-red-300 bg-red-50 p-4">
      <div className="flex items-center gap-2 text-sm font-semibold text-red-800"><ShieldAlert className="h-4 w-4" /> Access denied</div>
      <p className="mt-1 text-sm text-red-900">{d.message ?? String(err?.message ?? err)}</p>
      {d.user && (
        <p className="mt-2 text-xs text-red-800">
          Signed in as <b>{d.user}</b>. Your groups: {d.groups?.length ? d.groups.join(", ") : "none"}. Required: <b>{d.required_group}</b>.
          This attempt was recorded in the access audit log.
        </p>
      )}
    </div>
  );
}
