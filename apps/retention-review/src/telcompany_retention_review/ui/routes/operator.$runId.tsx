import { createFileRoute, Link } from "@tanstack/react-router";
import { Fragment, useState } from "react";
import { Loader2, Undo2 } from "lucide-react";
import { toast } from "sonner";

import { Cost, Denied, GateChecks, Section, SfWritesTable, StatusBadge, TraceLinks } from "@/components/widgets";
import { STEP_LABEL, usd, useAction, useRun } from "@/lib/rr";

export const Route = createFileRoute("/operator/$runId")({ component: OperatorRun });

const BAR: Record<string, string> = { ok: "bg-emerald-500", failed: "bg-red-500", blocked: "bg-red-500", waiting: "bg-violet-400", skipped: "bg-slate-300" };

function OperatorRun() {
  const { runId } = Route.useParams();
  const q = useRun(runId, true);
  const act = useAction();
  const [open, setOpen] = useState<number | null>(null);
  if (q.isLoading) return <Loader2 className="h-5 w-5 animate-spin" />;
  if (q.error) return <Denied err={q.error} />;
  const d = q.data!;
  const run = d.run;
  const t0 = Math.min(...d.steps.map((s) => new Date(s.started_at).getTime()), new Date(run.created_at).getTime());
  const t1 = Math.max(...d.steps.map((s) => new Date(s.ended_at).getTime()), t0 + 1000);
  const span = t1 - t0;
  const batches = [...new Set(d.sf_writes.filter((w) => w.status === "created").map((w) => w.batch_id))];

  return (
    <div className="space-y-5">
      <div>
        <div className="flex items-center gap-3"><Link to="/operator" className="text-xs text-slate-500 hover:underline">← Operator console</Link><span className="font-mono text-xs">{run.run_id}</span><StatusBadge status={run.status} /></div>
        <h1 className="mt-2 text-lg font-semibold">{run.workflow} · {run.source}</h1>
        <div className="mt-1 flex flex-wrap gap-4 text-xs text-slate-600">
          <span>Requested by {run.requested_by}</span>{run.approver && <span>Approved by {run.approver}</span>}
          <span><Cost tokensIn={run.tokens_in} tokensOut={run.tokens_out} cost={run.est_cost_usd} /></span>
          <span className="flex items-center gap-1">MLflow: <TraceLinks links={d.trace_links} /></span>
        </div>
        {run.error && <div className="mt-2 rounded-md border border-red-200 bg-red-50 p-2 text-xs text-red-800">{run.error}</div>}
      </div>

      <Section title="Step trace (wall-clock)">
        <div className="space-y-1">
          {d.steps.map((s, i) => {
            const a = new Date(s.started_at).getTime(), b = new Date(s.ended_at).getTime();
            return (
              <Fragment key={i}>
                <div className="grid cursor-pointer grid-cols-[180px_1fr_220px] items-center gap-3 text-xs hover:bg-slate-50" onClick={() => setOpen(open === i ? null : i)}>
                  <span>{STEP_LABEL[s.step] ?? s.step} <span className="text-slate-400">({s.status})</span></span>
                  <div className="relative h-4 rounded bg-slate-100">
                    <div className={`absolute h-4 rounded ${BAR[s.status] ?? "bg-slate-400"}`} style={{ left: `${((a - t0) / span) * 100}%`, width: `${Math.max(0.6, ((b - a) / span) * 100)}%` }} />
                  </div>
                  <span className="text-right tabular-nums text-slate-600">{(s.latency_ms / 1000).toFixed(2)}s · {(s.tokens_in + s.tokens_out).toLocaleString()} tok · {usd(s.est_cost_usd)}</span>
                </div>
                {open === i && <pre className="max-h-72 overflow-auto rounded bg-slate-900 p-3 text-[11px] text-slate-100">{JSON.stringify(s.detail, null, 2)}</pre>}
              </Fragment>
            );
          })}
        </div>
      </Section>

      {d.gate && !d.gate.passed && <Section title="Blocked run: validation gate report"><GateChecks checks={d.gate.checks} /></Section>}

      {!!d.snowflake_query_history?.length && (
        <Section title="Snowflake QUERY_HISTORY for this run">
          <div className="overflow-auto">
            <table className="w-full text-xs">
              <thead><tr className="border-b text-left text-slate-500">{["Query ID", "Name", "Role", "Warehouse", "User", "Rows", "ms", "Start", "QUERY_TAG"].map((h) => <th key={h} className="py-1 pr-2 font-medium">{h}</th>)}</tr></thead>
              <tbody>
                {d.snowflake_query_history.map((h: any) => (
                  <tr key={h.query_id} className="border-b last:border-0">
                    <td className="py-1 pr-2 font-mono text-[11px]">{h.query_id}</td><td className="pr-2">{h.query_name}</td><td className="pr-2">{h.role_name}</td>
                    <td className="pr-2">{h.warehouse_name}</td><td className="pr-2">{h.user_name}</td><td className="pr-2 tabular-nums">{h.rows_produced}</td>
                    <td className="pr-2 tabular-nums">{h.execution_ms}</td><td className="pr-2 whitespace-nowrap">{h.start_time}</td><td className="font-mono text-[10px]">{h.query_tag}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Section>
      )}

      <Section title="Salesforce writes (audit.sf_write_log)"
        right={batches.length > 0 && (
          <div className="flex gap-2">
            {batches.map((b) => (
              <button key={b} disabled={act.isPending} className="inline-flex items-center gap-1 rounded-md border border-red-200 px-2 py-1 text-xs text-red-700 hover:bg-red-50"
                onClick={async () => {
                  if (!confirm(`Delete every record batch ${b} created in Salesforce?`)) return;
                  const r = await act.mutateAsync({ method: "POST", url: `/api/operator/batches/${b}/rollback` });
                  toast.success(`Rolled back ${r.rolled_back} records`);
                }}><Undo2 className="h-3.5 w-3.5" />Roll back {b}</button>
            ))}
          </div>
        )}>
        <SfWritesTable writes={d.sf_writes} />
      </Section>
    </div>
  );
}
