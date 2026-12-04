import { createFileRoute, useNavigate } from "@tanstack/react-router";
import { useState } from "react";
import { ArrowRight, Loader2, Sparkles } from "lucide-react";

import { Denied, Section } from "@/components/widgets";
import { ApiError, call, useConfig, useMe } from "@/lib/rr";

export const Route = createFileRoute("/")({ component: NewReview });

const EXAMPLES = [
  "Give me a retention review of mid-market accounts with contracts ending in the next 90 days.",
  "Which of our mid-size customers renewing soon are at risk?",
  "Run a retention review for enterprise accounts with contracts ending in the next 90 days.",
];

function NewReview() {
  const me = useMe();
  const cfg = useConfig();
  const nav = useNavigate();
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<ApiError | null>(null);

  async function submit() {
    setBusy(true); setErr(null);
    try {
      const r = await call<{ run_id: string }>("POST", "/api/runs", { request: text });
      nav({ to: "/runs/$runId", params: { runId: r.run_id } });
    } catch (e) {
      setErr(e as ApiError);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="grid gap-6 lg:grid-cols-[1fr_360px]">
      <div className="space-y-4">
        <div>
          <h1 className="text-2xl font-semibold">Retention review</h1>
          <p className="mt-1 text-sm text-slate-600">
            Ask in plain language. The workflow resolves your request into a governed specification, pulls contract and billing data from Snowflake,
            scores churn on Databricks, validates the data, drafts one action per account, and routes large discounts to a manager before anything is written to Salesforce.
          </p>
        </div>
        <div className="rounded-lg border bg-white p-4">
          <textarea value={text} onChange={(e) => setText(e.target.value)} rows={4}
            placeholder="e.g. Retention review of mid-market accounts with contracts ending in the next 90 days"
            className="w-full resize-none rounded-md border p-3 text-sm outline-none focus:ring-2 focus:ring-slate-300" />
          <div className="mt-3 flex items-center justify-between">
            <div className="flex flex-wrap gap-2">
              {EXAMPLES.map((e) => (
                <button key={e} onClick={() => setText(e)} className="rounded-full border px-2.5 py-1 text-xs text-slate-600 hover:bg-slate-50">
                  <Sparkles className="mr-1 inline h-3 w-3" />{e.length > 52 ? e.slice(0, 52) + "…" : e}
                </button>
              ))}
            </div>
            <button disabled={!text.trim() || busy} onClick={submit}
              className="inline-flex items-center gap-2 rounded-md bg-slate-900 px-4 py-2 text-sm font-medium text-white disabled:opacity-40">
              {busy ? <Loader2 className="h-4 w-4 animate-spin" /> : <ArrowRight className="h-4 w-4" />} Start review
            </button>
          </div>
        </div>
        {err && (err.status === 403 ? <Denied err={err} /> : <div className="rounded-md border border-red-200 bg-red-50 p-3 text-sm text-red-800">{err.message}</div>)}
        {me.data && !me.data.is_manager && !err && (
          <div className="rounded-md border border-amber-200 bg-amber-50 p-3 text-xs text-amber-900">
            You are not in <b>{me.data.manager_group}</b>. You can view this page, but requesting a review will be denied.
          </div>
        )}
      </div>
      <div className="space-y-4">
        <Section title="Specification schema (every request must match)">
          <ul className="space-y-1 text-xs">
            {cfg.data && Object.entries(cfg.data.spec_schema.properties ?? {}).filter(([k]) => k !== "metric_definitions").map(([k, v]: [string, any]) => (
              <li key={k} className="flex justify-between gap-2 border-b pb-1 last:border-0">
                <span className="font-mono">{k}</span>
                <span className="text-right text-slate-500">{v.enum ? v.enum.join(" | ") : v.$ref ? "SMB | MID_MARKET | ENTERPRISE" : v.type ?? v.format}{v.default !== undefined ? ` (default ${v.default})` : ""}</span>
              </li>
            ))}
          </ul>
        </Section>
        <Section title="Governed metric definitions">
          <dl className="space-y-2 text-xs">
            {cfg.data && Object.entries(cfg.data.metric_definitions).map(([k, v]) => (
              <div key={k}><dt className="font-mono font-medium">{k}</dt><dd className="text-slate-600">{String(v)}</dd></div>
            ))}
          </dl>
        </Section>
      </div>
    </div>
  );
}
