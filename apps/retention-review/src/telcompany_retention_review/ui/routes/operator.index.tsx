import { createFileRoute, Link } from "@tanstack/react-router";
import { ExternalLink, Loader2 } from "lucide-react";

import { Cost, Denied, Section, StatusBadge, TraceLinks } from "@/components/widgets";
import { ago, usd, useConfig, useMe, useOperatorRuns } from "@/lib/rr";

export const Route = createFileRoute("/operator/")({ component: Operator });

function Kpi({ label, value, sub }: { label: string; value: string | number; sub?: string }) {
  return (
    <div className="rounded-lg border bg-white p-3">
      <div className="text-[11px] uppercase text-slate-500">{label}</div>
      <div className="text-2xl font-semibold tabular-nums">{value}</div>
      {sub && <div className="text-[11px] text-slate-500">{sub}</div>}
    </div>
  );
}

function Operator() {
  const me = useMe();
  const cfg = useConfig();
  const q = useOperatorRuns(!!me.data);
  if (q.isLoading || me.isLoading) return <Loader2 className="h-5 w-5 animate-spin" />;
  if (q.error) return <Denied err={q.error} />;
  const runs = q.data?.runs ?? [];
  const done = runs.filter((r) => r.completed_at);
  const walls = done.map((r) => r.wall_s ?? 0).sort((a, b) => a - b);
  const p50 = walls.length ? walls[Math.floor(walls.length / 2)] : 0;
  const cost = runs.reduce((s, r) => s + Number(r.est_cost_usd || 0), 0);
  return (
    <div className="space-y-5">
      <div className="flex items-end justify-between">
        <div>
          <h1 className="text-xl font-semibold">Operator console</h1>
          <p className="text-sm text-slate-600">Every run, interactive and scheduled, across every step. Snowflake query IDs and Salesforce record IDs are linked to the run that produced them.</p>
        </div>
        <div className="flex gap-3 text-xs">
          {cfg.data?.links?.experiment && <a className="inline-flex items-center gap-1 text-blue-700 hover:underline" href={cfg.data.links.experiment} target="_blank" rel="noreferrer">MLflow traces <ExternalLink className="h-3 w-3" /></a>}
          {cfg.data?.links?.dashboard && <a className="inline-flex items-center gap-1 text-blue-700 hover:underline" href={cfg.data.links.dashboard} target="_blank" rel="noreferrer">Ops dashboard <ExternalLink className="h-3 w-3" /></a>}
        </div>
      </div>
      <div className="grid grid-cols-2 gap-3 md:grid-cols-6">
        <Kpi label="Runs" value={runs.length} sub={`${runs.filter((r) => r.source === "interactive").length} interactive · ${runs.filter((r) => r.source === "scheduled").length} scheduled`} />
        <Kpi label="Completed" value={runs.filter((r) => r.status === "COMPLETED").length} />
        <Kpi label="Blocked by gate" value={runs.filter((r) => r.status === "BLOCKED").length} />
        <Kpi label="Waiting" value={runs.filter((r) => ["AWAITING_APPROVAL", "NEEDS_CLARIFICATION"].includes(r.status)).length} sub="approval / clarification" />
        <Kpi label="Salesforce records" value={runs.reduce((s, r) => s + (r.sf_record_ids?.length ?? 0), 0)} />
        <Kpi label="Est. cost" value={usd(cost)} sub={`p50 wall ${p50}s`} />
      </div>
      <div className="overflow-auto rounded-lg border bg-white">
        <table className="w-full text-xs">
          <thead className="bg-slate-50 text-left text-slate-500">
            <tr>{["Run", "Workflow", "Source", "Requested by", "Status", "Step", "Wall", "Usage", "Snowflake query IDs", "SF record IDs", "Traces", "Started"].map((h) => <th key={h} className="px-2 py-2 font-medium">{h}</th>)}</tr>
          </thead>
          <tbody>
            {runs.map((r) => (
              <tr key={r.run_id} className={`border-t ${r.status === "BLOCKED" ? "bg-red-50/50" : ""}`}>
                <td className="px-2 py-1.5 font-mono"><Link to="/operator/$runId" params={{ runId: r.run_id }} className="text-blue-700 hover:underline">{r.run_id}</Link></td>
                <td className="px-2">{r.workflow}</td>
                <td className="px-2"><span className={`rounded px-1.5 py-0.5 ${r.source === "scheduled" ? "bg-sky-100 text-sky-800" : "bg-slate-100"}`}>{r.source}</span></td>
                <td className="max-w-[180px] truncate px-2" title={r.requested_by}>{r.requested_by}</td>
                <td className="px-2"><StatusBadge status={r.status} /></td>
                <td className="px-2">{r.current_step}</td>
                <td className="px-2 tabular-nums">{r.wall_s ?? "—"}s</td>
                <td className="px-2"><Cost tokensIn={r.tokens_in} tokensOut={r.tokens_out} cost={r.est_cost_usd} /></td>
                <td className="px-2 font-mono text-[10px]" title={(r.sf_query_ids ?? []).join("\n")}>{(r.sf_query_ids ?? []).length ? `${r.sf_query_ids[0].slice(0, 18)}… (${r.sf_query_ids.length})` : "—"}</td>
                <td className="px-2 font-mono text-[10px]" title={(r.sf_record_ids ?? []).join("\n")}>{(r.sf_record_ids ?? []).length ? `${r.sf_record_ids[0]} (${r.sf_record_ids.length})` : "—"}</td>
                <td className="px-2"><TraceLinks links={r.trace_links ?? []} /></td>
                <td className="whitespace-nowrap px-2 text-slate-500">{ago(r.created_at)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <Section title="Access denials (audit)">
        <table className="w-full text-xs">
          <thead><tr className="border-b text-left text-slate-500">{["Time", "User", "Action", "Groups", "Reason"].map((h) => <th key={h} className="py-1 pr-2 font-medium">{h}</th>)}</tr></thead>
          <tbody>
            {(q.data?.denials ?? []).map((d: any, i: number) => (
              <tr key={i} className="border-b last:border-0">
                <td className="py-1 pr-2 whitespace-nowrap">{new Date(d.ts).toLocaleString()}</td><td className="pr-2">{d.user_email}</td>
                <td className="pr-2">{d.action}</td><td className="pr-2">{(d.groups ?? []).join(", ") || "—"}</td><td>{d.reason}</td>
              </tr>
            ))}
            {!q.data?.denials?.length && <tr><td colSpan={5} className="py-3 text-slate-500">No denials recorded.</td></tr>}
          </tbody>
        </table>
      </Section>
    </div>
  );
}
