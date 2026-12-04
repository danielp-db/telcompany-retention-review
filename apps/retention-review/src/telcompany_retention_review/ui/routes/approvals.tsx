import { createFileRoute, Link } from "@tanstack/react-router";
import { Loader2 } from "lucide-react";

import { Denied } from "@/components/widgets";
import { ago, useApprovals, useMe } from "@/lib/rr";

export const Route = createFileRoute("/approvals")({ component: Approvals });

function Approvals() {
  const me = useMe();
  const q = useApprovals(!!me.data);
  if (q.isLoading || me.isLoading) return <Loader2 className="h-5 w-5 animate-spin" />;
  if (q.error) return <Denied err={q.error} />;
  const items = q.data?.approvals ?? [];
  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-xl font-semibold">Approval inbox</h1>
        <p className="text-sm text-slate-600">Retention offers above 15% (RET-POL-7 Tier C) wait here. Paused runs hold no compute and survive app redeploys.</p>
      </div>
      <div className="space-y-2">
        {items.map((a) => (
          <Link key={a.run_id} to="/runs/$runId" params={{ runId: a.run_id }} className="flex items-center justify-between rounded-lg border bg-white p-4 hover:border-violet-300">
            <div>
              <div className="text-sm font-medium">{a.request_text}</div>
              <div className="mt-0.5 text-xs text-slate-500">{a.run_id} · requested by {a.requested_by} · {a.spec?.segment} · {a.spec?.window_days} days · waiting {ago(a.updated_at)}</div>
            </div>
            <span className="rounded-full bg-violet-600 px-2.5 py-1 text-xs font-semibold text-white">{a.pending} offer{a.pending === 1 ? "" : "s"} to decide</span>
          </Link>
        ))}
        {items.length === 0 && <div className="rounded-lg border bg-white p-8 text-center text-sm text-slate-500">Nothing waiting for approval.</div>}
      </div>
    </div>
  );
}
