import { createFileRoute, Link } from "@tanstack/react-router";
import { Loader2 } from "lucide-react";

import { Cost, Denied, StatusBadge } from "@/components/widgets";
import { STEP_LABEL, ago, useRuns } from "@/lib/rr";

export const Route = createFileRoute("/runs/")({ component: MyRuns });

function MyRuns() {
  const q = useRuns();
  if (q.isLoading) return <Loader2 className="h-5 w-5 animate-spin" />;
  if (q.error) return <Denied err={q.error} />;
  const runs = q.data?.runs ?? [];
  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-xl font-semibold">My runs</h1>
        <p className="text-sm text-slate-600">Runs keep their place. Close the browser, come back later, and pick up where the workflow paused.</p>
      </div>
      <div className="overflow-hidden rounded-lg border bg-white">
        <table className="w-full text-sm">
          <thead className="bg-slate-50 text-left text-xs text-slate-500">
            <tr><th className="px-3 py-2 font-medium">Run</th><th className="px-3 py-2 font-medium">Request</th><th className="px-3 py-2 font-medium">Status</th>
              <th className="px-3 py-2 font-medium">Step</th><th className="px-3 py-2 font-medium">Started</th><th className="px-3 py-2 font-medium">Usage</th></tr>
          </thead>
          <tbody>
            {runs.map((r) => (
              <tr key={r.run_id} className="border-t hover:bg-slate-50">
                <td className="px-3 py-2 font-mono text-xs"><Link to="/runs/$runId" params={{ runId: r.run_id }} className="text-blue-700 hover:underline">{r.run_id}</Link></td>
                <td className="max-w-md truncate px-3 py-2" title={r.request_text}>{r.request_text}</td>
                <td className="px-3 py-2"><StatusBadge status={r.status} /></td>
                <td className="px-3 py-2 text-xs text-slate-600">{STEP_LABEL[r.current_step ?? ""] ?? r.current_step}</td>
                <td className="px-3 py-2 text-xs text-slate-600">{ago(r.created_at)}</td>
                <td className="px-3 py-2 text-xs"><Cost tokensIn={r.tokens_in} tokensOut={r.tokens_out} cost={r.est_cost_usd} /></td>
              </tr>
            ))}
            {runs.length === 0 && <tr><td colSpan={6} className="px-3 py-8 text-center text-sm text-slate-500">No runs yet. <Link to="/" className="text-blue-700 underline">Start a review</Link>.</td></tr>}
          </tbody>
        </table>
      </div>
    </div>
  );
}
