import { createFileRoute } from "@tanstack/react-router";
import { useState } from "react";
import { Cloud, Database, Activity, Trash2 } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { useApiLog, useRecords, useSummary, type SfRecord } from "@/lib/sf";

export const Route = createFileRoute("/")({ component: Index });

const OBJECTS: { name: string; label: string; cols: [string, string][] }[] = [
  { name: "Task", label: "Tasks", cols: [["Subject", "Subject"], ["WhatId", "Related To (Account)"], ["OwnerId", "Assigned To"], ["ActivityDate", "Due"], ["Priority", "Priority"], ["Status", "Status"], ["Run_Id__c", "Workflow Run"]] },
  { name: "MQO__c", label: "MQOs", cols: [["Name", "Name"], ["Prospect__c", "Prospect"], ["Company__c", "Company"], ["Status__c", "Status"], ["Intent_Score__c", "Intent"], ["OwnerId", "Owner"], ["Run_Id__c", "Job Run"]] },
  { name: "User", label: "Users", cols: [["Name", "Name"], ["Username", "Username"], ["IsActive", "Active"]] },
];

const fmt = (v: unknown) => (v === null || v === undefined || v === "" ? "—" : String(v));
const ts = (s: string) => new Date(s).toLocaleString();

function Index() {
  const [obj, setObj] = useState(OBJECTS[0]);
  const [showDeleted, setShowDeleted] = useState(false);
  const summary = useSummary();
  const recs = useRecords(obj.name, showDeleted);
  const log = useApiLog();
  const count = (n: string) => summary.data?.objects.find((o) => o.sobject === n)?.live ?? 0;

  return (
    <div className="min-h-screen bg-[#f3f3f3] text-[#181818]">
      <header className="bg-[#0176d3] text-white">
        <div className="mx-auto flex max-w-7xl items-center gap-3 px-6 py-3">
          <Cloud className="h-7 w-7" />
          <div className="flex-1">
            <div className="text-lg font-semibold leading-tight">Salesforce · Telcompany UAT Sandbox</div>
            <div className="text-xs opacity-90">MOCK org for the demo · REST API {summary.data?.api_version ?? "v61.0"} · integration user svc-integration@telcompany.sandbox</div>
          </div>
          <Badge className="bg-[#fe9339] text-[#181818] hover:bg-[#fe9339]">SANDBOX (MOCK)</Badge>
        </div>
      </header>

      <main className="mx-auto max-w-7xl space-y-5 px-6 py-6">
        <div className="grid grid-cols-2 gap-4 md:grid-cols-4">
          {OBJECTS.map((o) => (
            <Card key={o.name} className={`cursor-pointer border-2 ${o.name === obj.name ? "border-[#0176d3]" : "border-transparent"}`} onClick={() => setObj(o)}>
              <CardContent className="p-4">
                <div className="flex items-center gap-2 text-xs uppercase text-[#706e6b]"><Database className="h-3.5 w-3.5" />{o.label}</div>
                <div className="mt-1 text-3xl font-semibold tabular-nums">{count(o.name)}</div>
              </CardContent>
            </Card>
          ))}
          <Card>
            <CardContent className="p-4">
              <div className="flex items-center gap-2 text-xs uppercase text-[#706e6b]"><Activity className="h-3.5 w-3.5" />API requests today</div>
              <div className="mt-1 text-3xl font-semibold tabular-nums">{summary.data?.api_usage.used ?? 0}<span className="text-base text-[#706e6b]"> / {summary.data?.api_usage.max.toLocaleString() ?? "15,000"}</span></div>
            </CardContent>
          </Card>
        </div>

        <Card>
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
            <CardTitle className="text-base">{obj.label} <span className="font-normal text-[#706e6b]">({recs.data?.records.length ?? 0})</span></CardTitle>
            <label className="flex items-center gap-2 text-xs text-[#706e6b]">
              <input type="checkbox" checked={showDeleted} onChange={(e) => setShowDeleted(e.target.checked)} />
              <Trash2 className="h-3.5 w-3.5" /> show Recycle Bin (rolled-back)
            </label>
          </CardHeader>
          <CardContent className="overflow-auto">
            <table className="w-full text-xs">
              <thead>
                <tr className="border-b bg-[#fafaf9] text-left text-[#706e6b]">
                  <th className="px-2 py-2 font-semibold">Record Id</th>
                  <th className="px-2 py-2 font-semibold">External Id</th>
                  {obj.cols.map(([, l]) => <th key={l} className="px-2 py-2 font-semibold">{l}</th>)}
                  <th className="px-2 py-2 font-semibold">Created By</th>
                  <th className="px-2 py-2 font-semibold">Created</th>
                </tr>
              </thead>
              <tbody>
                {(recs.data?.records ?? []).map((r: SfRecord) => (
                  <tr key={r.Id} className={`border-b last:border-0 ${r.IsDeleted ? "text-[#a0a0a0] line-through" : ""}`}>
                    <td className="px-2 py-1.5 font-mono text-[#0176d3]">{r.Id}</td>
                    <td className="px-2 py-1.5 font-mono">{fmt(r.External_Id__c)}</td>
                    {obj.cols.map(([c]) => <td key={c} className="max-w-[260px] truncate px-2 py-1.5" title={fmt(r[c])}>{fmt(r[c])}</td>)}
                    <td className="px-2 py-1.5">{fmt(r.CreatedById)}</td>
                    <td className="whitespace-nowrap px-2 py-1.5">{ts(r.CreatedDate)}</td>
                  </tr>
                ))}
                {recs.data && recs.data.records.length === 0 && (
                  <tr><td colSpan={obj.cols.length + 4} className="px-2 py-6 text-center text-[#706e6b]">No records.</td></tr>
                )}
              </tbody>
            </table>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-2"><CardTitle className="text-base">API call log</CardTitle></CardHeader>
          <CardContent className="overflow-auto">
            <table className="w-full text-xs">
              <thead>
                <tr className="border-b bg-[#fafaf9] text-left text-[#706e6b]">
                  {["Time", "Databricks caller", "Salesforce user", "Method", "Path", "Status", "Records", "ms"].map((h) => <th key={h} className="px-2 py-2 font-semibold">{h}</th>)}
                </tr>
              </thead>
              <tbody>
                {(log.data?.calls ?? []).map((c, i) => (
                  <tr key={i} className="border-b last:border-0">
                    <td className="whitespace-nowrap px-2 py-1">{ts(c.ts)}</td>
                    <td className="px-2 py-1 font-mono">{c.caller}</td>
                    <td className="px-2 py-1">{c.sf_user}</td>
                    <td className="px-2 py-1 font-mono">{c.method}</td>
                    <td className="px-2 py-1 font-mono">{c.path}</td>
                    <td className="px-2 py-1">{c.status}</td>
                    <td className="px-2 py-1 tabular-nums">{c.records}</td>
                    <td className="px-2 py-1 tabular-nums">{c.latency_ms}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </CardContent>
        </Card>
      </main>
    </div>
  );
}
