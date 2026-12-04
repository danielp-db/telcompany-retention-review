import { createFileRoute, Link } from "@tanstack/react-router";
import { Fragment, useEffect, useState } from "react";
import { ChevronDown, ChevronRight, ExternalLink, Loader2, MessageCircleQuestion, RotateCw, Send, ShieldAlert } from "lucide-react";
import { toast } from "sonner";

import { Cost, Denied, GateChecks, QueriesTable, Section, SfWritesTable, StatusBadge, StepTimeline, TraceLinks, WriteStatus } from "@/components/widgets";
import { ApiError, ago, useAction, useConfig, useMe, useRun, type Draft } from "@/lib/rr";

export const Route = createFileRoute("/runs/$runId")({ component: RunPage });

function RunPage() {
  const { runId } = Route.useParams();
  const q = useRun(runId);
  const me = useMe();
  const cfg = useConfig();
  const act = useAction();
  const [answer, setAnswer] = useState("");
  const [open, setOpen] = useState<Record<string, boolean>>({});
  const [dec, setDec] = useState<Record<string, string>>({});
  const [rerun, setRerun] = useState<any>(null);
  const [actionErr, setActionErr] = useState<ApiError | null>(null);

  const d = q.data;
  const drafts = d?.drafts ?? [];
  const recState = Object.fromEntries((d?.recommendations ?? []).map((r) => [r.account_id, r]));
  useEffect(() => {
    if (d?.run.status === "AWAITING_APPROVAL") {
      setDec((prev) => Object.keys(prev).length ? prev : Object.fromEntries(drafts.filter((x) => x.needs_approval).map((x) => [x.account_id, "approved"])));
    }
  }, [d?.run.status, drafts.length]);

  if (q.isLoading) return <Loader2 className="h-5 w-5 animate-spin" />;
  if (q.error) return (q.error as ApiError).status === 403 ? <Denied err={q.error} /> : <div className="text-sm text-red-700">{String(q.error)}</div>;
  if (!d) return null;
  const run = d.run;
  const isRequester = me.data?.email === run.requested_by;
  const waitingApproval = run.status === "AWAITING_APPROVAL";
  const mgr = !!me.data?.is_manager;

  async function doAction(method: string, url: string, body?: unknown, ok?: string) {
    setActionErr(null);
    try {
      const r = await act.mutateAsync({ method, url, body });
      if (ok) toast.success(ok);
      return r;
    } catch (e) {
      setActionErr(e as ApiError);
      throw e;
    }
  }

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <div className="flex items-center gap-3">
            <Link to="/runs" className="text-xs text-slate-500 hover:underline">← My runs</Link>
            <span className="font-mono text-xs text-slate-500">{run.run_id}</span>
            <StatusBadge status={run.status} />
            {d.active && <span className="inline-flex items-center gap-1 text-xs text-blue-700"><Loader2 className="h-3 w-3 animate-spin" />working</span>}
          </div>
          <h1 className="mt-2 max-w-3xl text-lg font-semibold">“{run.request_text}”</h1>
          <div className="mt-1 text-xs text-slate-500">
            Requested by {run.requested_by} · {ago(run.created_at)}{run.approver ? ` · approved by ${run.approver}` : ""} · <Cost tokensIn={run.tokens_in} tokensOut={run.tokens_out} cost={run.est_cost_usd} />
          </div>
        </div>
        <div className="flex items-center gap-3 text-xs">
          <span className="text-slate-500">MLflow:</span><TraceLinks links={d.trace_links} />
        </div>
      </div>

      {actionErr && (actionErr.status === 403 ? <Denied err={actionErr} /> : <div className="rounded-md border border-red-200 bg-red-50 p-3 text-sm text-red-800">{actionErr.message}</div>)}

      <div className="grid gap-5 lg:grid-cols-[1fr_280px]">
        <div className="space-y-5">
          {d.interrupt?.type === "clarify" && (
            <div className="rounded-lg border border-amber-300 bg-amber-50 p-4">
              <div className="flex items-center gap-2 text-sm font-semibold text-amber-900"><MessageCircleQuestion className="h-4 w-4" /> The intake agent needs one detail</div>
              <p className="mt-2 text-sm">{d.interrupt.question}</p>
              {d.interrupt.ambiguities?.length > 0 && <p className="mt-1 text-xs text-amber-800">Ambiguous: {d.interrupt.ambiguities.join("; ")}</p>}
              {isRequester ? (
                <div className="mt-3 flex gap-2">
                  <input value={answer} onChange={(e) => setAnswer(e.target.value)} onKeyDown={(e) => e.key === "Enter" && answer && doAction("POST", `/api/runs/${run.run_id}/clarify`, { answer }).then(() => setAnswer(""))}
                    className="flex-1 rounded-md border bg-white px-3 py-2 text-sm" placeholder="Your answer" />
                  <button disabled={!answer || act.isPending} onClick={() => doAction("POST", `/api/runs/${run.run_id}/clarify`, { answer }).then(() => setAnswer(""))}
                    className="inline-flex items-center gap-1 rounded-md bg-slate-900 px-3 py-2 text-sm text-white disabled:opacity-40"><Send className="h-4 w-4" />Answer</button>
                </div>
              ) : <p className="mt-2 text-xs text-amber-800">Waiting for the requester to answer.</p>}
            </div>
          )}

          {d.spec && (
            <Section title="Structured specification (validated against the schema)">
              <div className="grid grid-cols-2 gap-3 text-sm md:grid-cols-5">
                {[["Segment", d.spec.segment], ["Window", `${d.spec.window_days} days`], ["As-of", d.spec.as_of_date], ["At-risk if score ≥", d.spec.risk_threshold], ["Max accounts", d.spec.max_accounts]].map(([k, v]) => (
                  <div key={k} className="rounded-md bg-slate-50 p-2"><div className="text-[11px] uppercase text-slate-500">{k}</div><div className="font-medium">{String(v)}</div></div>
                ))}
              </div>
            </Section>
          )}

          {!!d.queries?.length && (
            <Section title="Snowflake: contract, billing, disconnect orders" right={<span className="text-xs text-slate-500">{d.extract_counts?.contracts} account×circuit rows</span>}>
              <QueriesTable queries={d.queries} />
            </Section>
          )}

          {d.gate && (
            <Section title={<span className="flex items-center gap-2">{!d.gate.passed && <ShieldAlert className="h-4 w-4 text-red-600" />}Validation gate {d.gate.passed ? "passed" : "FAILED: run stopped before drafting or any Salesforce write"}</span>}
              right={<span className="text-xs text-slate-500">as-of {d.gate.as_of_date} · snapshot {d.gate.snapshot_ids.join(", ")}</span>}>
              <GateChecks checks={d.gate.checks} />
            </Section>
          )}

          {drafts.length > 0 && (
            <Section title={`Recommended retention actions (${drafts.length} at-risk accounts)`}
              right={<span className="text-xs text-slate-500">Offers above {cfg.data?.approval_threshold_pct ?? 15}% need manager approval</span>}>
              <div className="overflow-auto">
                <table className="w-full text-xs">
                  <thead><tr className="border-b text-left text-slate-500">
                    <th className="w-5" /><th className="py-1.5 pr-2 font-medium">Account</th><th className="pr-2 text-right font-medium">Churn</th>
                    <th className="pr-2 font-medium">Contract end</th><th className="pr-2 font-medium">Action</th><th className="pr-2 text-right font-medium">Discount</th>
                    <th className="pr-2 font-medium">Tier</th><th className="pr-2 font-medium">Approval</th><th className="font-medium">SF Task</th>
                  </tr></thead>
                  <tbody>
                    {drafts.map((r: Draft) => {
                      const st = recState[r.account_id];
                      const decision = st?.decision ?? (r.needs_approval ? "pending" : "auto");
                      return (
                        <Fragment key={r.account_id}>
                          <tr className={`border-b ${r.needs_approval ? "bg-violet-50/40" : ""}`}>
                            <td className="cursor-pointer py-1.5" onClick={() => setOpen({ ...open, [r.account_id]: !open[r.account_id] })}>
                              {open[r.account_id] ? <ChevronDown className="h-3.5 w-3.5" /> : <ChevronRight className="h-3.5 w-3.5" />}
                            </td>
                            <td className="pr-2"><div className="font-medium">{r.account_name}</div><div className="text-[11px] text-slate-500">{r.account_id} · owner {r.owner_name}</div></td>
                            <td className="pr-2 text-right tabular-nums font-semibold">{r.churn_score.toFixed(2)}</td>
                            <td className="pr-2 whitespace-nowrap">{r.end_date}</td>
                            <td className="pr-2"><span className="mr-1 rounded bg-slate-100 px-1 font-mono">{r.ro_code}</span>{r.action_title}</td>
                            <td className="pr-2 text-right tabular-nums">{r.discount_pct}%</td>
                            <td className="pr-2">{r.tier}</td>
                            <td className="pr-2">
                              {waitingApproval && r.needs_approval && mgr ? (
                                <select value={dec[r.account_id] ?? "approved"} onChange={(e) => setDec({ ...dec, [r.account_id]: e.target.value })} className="rounded border px-1 py-0.5">
                                  <option value="approved">Approve</option><option value="rejected">Reject</option>
                                </select>
                              ) : <span className={`rounded px-1.5 py-0.5 ${decision === "approved" ? "bg-emerald-100 text-emerald-800" : decision === "rejected" ? "bg-red-100 text-red-800" : decision === "pending" ? "bg-violet-100 text-violet-800" : "bg-slate-100 text-slate-600"}`}>{decision}</span>}
                            </td>
                            <td className="font-mono text-[11px] text-[#0176d3]">{st?.sf_task_id ?? "—"}</td>
                          </tr>
                          {open[r.account_id] && (
                            <tr className="border-b bg-slate-50/60">
                              <td />
                              <td colSpan={8} className="py-2 pr-2">
                                <p className="text-xs">{r.rationale}</p>
                                {r.policy_notes?.map((n) => <p key={n} className="mt-1 text-[11px] text-amber-800">Policy check: {n}</p>)}
                                <ul className="mt-2 space-y-0.5">
                                  {r.citations.map((c, i) => (
                                    <li key={i} className="text-[11px]"><span className="mr-1 rounded bg-white px-1 uppercase text-slate-500 ring-1 ring-slate-200">{c.type}</span><span className="font-medium">{c.ref}</span>: {c.text}</li>
                                  ))}
                                </ul>
                              </td>
                            </tr>
                          )}
                        </Fragment>
                      );
                    })}
                  </tbody>
                </table>
              </div>
              {waitingApproval && (
                <div className="mt-4 flex items-center justify-between rounded-md border border-violet-200 bg-violet-50 p-3">
                  <div className="text-xs text-violet-900">
                    This run is <b>paused</b> and holds no compute. Its state is checkpointed in Lakebase, so you can close the browser or redeploy the app; it resumes from here.
                    {cfg.data?.require_different_approver ? " Separation of duties is on: the requester cannot approve." : ""}
                  </div>
                  {mgr ? (
                    <button disabled={act.isPending} onClick={() => doAction("POST", `/api/runs/${run.run_id}/approve`, { decisions: dec }, "Decision recorded, resuming run")}
                      className="ml-4 shrink-0 rounded-md bg-violet-700 px-4 py-2 text-sm font-medium text-white disabled:opacity-40">Submit decisions</button>
                  ) : <span className="text-xs text-violet-900">Only {me.data?.manager_group} can approve.</span>}
                </div>
              )}
            </Section>
          )}

          {(d.sf_result || d.sf_writes.length > 0) && (
            <Section title="Salesforce write-back (governed writer)"
              right={run.status === "COMPLETED" && mgr && (
                <button disabled={act.isPending} onClick={async () => setRerun(await doAction("POST", `/api/runs/${run.run_id}/rerun-sf-write`, undefined, "Salesforce step re-run"))}
                  className="inline-flex items-center gap-1 rounded-md border px-2.5 py-1 text-xs hover:bg-slate-50 disabled:opacity-40"><RotateCw className="h-3.5 w-3.5" />Re-run Salesforce step</button>
              )}>
              {d.sf_result && (
                <div className="mb-3 grid grid-cols-2 gap-2 text-sm md:grid-cols-5">
                  {[["Created", d.sf_result.created], ["Already existed", d.sf_result.existing], ["Failed", d.sf_result.failed], ["Retried", d.sf_result.retried ?? 0], ["IDs confirmed by read-back", d.sf_result.confirmed]].map(([k, v]) => (
                    <div key={String(k)} className="rounded-md bg-slate-50 p-2"><div className="text-[11px] uppercase text-slate-500">{k}</div><div className="text-lg font-semibold tabular-nums">{v ?? 0}</div></div>
                  ))}
                </div>
              )}
              {rerun && (
                <div className="mb-3 rounded-md border border-emerald-200 bg-emerald-50 p-3 text-xs text-emerald-900">
                  Re-run finished: <b>{rerun.created}</b> created, <b>{rerun.existing}</b> already existed (matched by External_Id__c), {rerun.failed} failed. No duplicate tasks.
                  <div className="mt-2 flex flex-wrap gap-1">{rerun.records?.map((r: any) => <WriteStatus key={r.external_id} s={r.status} />)}</div>
                </div>
              )}
              <SfWritesTable writes={d.sf_writes} />
              {cfg.data?.links?.mock_salesforce && (
                <a href={cfg.data.links.mock_salesforce} target="_blank" rel="noreferrer" className="mt-3 inline-flex items-center gap-1 text-xs text-blue-700 hover:underline">
                  Open the Salesforce sandbox <ExternalLink className="h-3 w-3" />
                </a>
              )}
            </Section>
          )}

          {run.status === "FAILED" && <div className="rounded-md border border-red-200 bg-red-50 p-3 text-sm text-red-800">Run failed: {run.error}</div>}
        </div>

        <div className="space-y-5">
          <Section title="Workflow steps"><StepTimeline steps={d.steps} current={run.current_step} status={run.status} /></Section>
          {d.messages && d.messages.length > 1 && (
            <Section title="Conversation">
              <div className="space-y-2 text-xs">
                {d.messages.map((m, i) => (
                  <div key={i} className={m.role === "user" ? "text-slate-900" : "italic text-slate-500"}><b>{m.role === "user" ? "You" : "Agent"}:</b> {m.content}</div>
                ))}
              </div>
            </Section>
          )}
        </div>
      </div>
    </div>
  );
}
