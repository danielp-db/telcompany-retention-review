import { Link, useRouterState } from "@tanstack/react-router";
import { ShieldCheck, ShieldX, Radio } from "lucide-react";
import type { ReactNode } from "react";

import { useApprovals, useMe } from "@/lib/rr";

export function Shell({ children }: { children: ReactNode }) {
  const me = useMe();
  const path = useRouterState({ select: (s) => s.location.pathname });
  const isMgr = !!me.data?.is_manager;
  const isOp = !!me.data?.is_operator;
  const appr = useApprovals(isMgr);
  const pending = appr.data?.approvals.length ?? 0;
  const tabs: { to: string; label: string; show: boolean; badge?: number }[] = [
    { to: "/", label: "New review", show: true },
    { to: "/runs", label: "My runs", show: true },
    { to: "/approvals", label: "Approvals", show: isMgr, badge: pending },
    { to: "/operator", label: "Operator", show: isOp },
  ];
  const active = (to: string) => (to === "/" ? path === "/" : path.startsWith(to));
  return (
    <div className="min-h-screen bg-slate-50 text-slate-900">
      <header className="border-b bg-white">
        <div className="mx-auto flex max-w-7xl items-center gap-6 px-6 py-3">
          <div className="flex items-center gap-2">
            <div className="flex h-8 w-8 items-center justify-center rounded-md bg-[#0b3d91] text-sm font-bold text-white">T</div>
            <div className="leading-tight">
              <div className="text-sm font-semibold">Telcompany Revenue Ops</div>
              <div className="text-xs text-slate-500">Retention Review</div>
            </div>
          </div>
          <nav className="flex gap-1">
            {tabs.filter((t) => t.show).map((t) => (
              <Link key={t.to} to={t.to}
                className={`relative rounded-md px-3 py-1.5 text-sm ${active(t.to) ? "bg-slate-900 text-white" : "text-slate-600 hover:bg-slate-100"}`}>
                {t.label}
                {!!t.badge && <span className="ml-1.5 rounded-full bg-violet-600 px-1.5 text-[10px] font-semibold text-white">{t.badge}</span>}
              </Link>
            ))}
          </nav>
          <div className="ml-auto flex items-center gap-3 text-xs">
            {me.data && (
              <>
                <span className={`inline-flex items-center gap-1 rounded-full border px-2 py-0.5 font-medium ${
                  isMgr ? "border-emerald-200 bg-emerald-50 text-emerald-800" : isOp ? "border-sky-200 bg-sky-50 text-sky-800" : "border-red-200 bg-red-50 text-red-800"}`}>
                  {isMgr || isOp ? <ShieldCheck className="h-3.5 w-3.5" /> : <ShieldX className="h-3.5 w-3.5" />}
                  {isMgr ? me.data.manager_group : isOp ? me.data.operator_group : "no service-team group"}
                </span>
                <span className="text-slate-600">{me.data.display_name || me.data.email}</span>
              </>
            )}
          </div>
        </div>
      </header>
      <main className="mx-auto max-w-7xl px-6 py-6">{children}</main>
      <footer className="mx-auto flex max-w-7xl items-center gap-2 px-6 pb-6 text-[11px] text-slate-400">
        <Radio className="h-3 w-3" /> Served on Databricks Apps. Workflow state in Lakebase. Data from Snowflake (mock) + Databricks. Writes via the governed Salesforce writer.
      </footer>
    </div>
  );
}
