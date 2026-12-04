import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

export class ApiError extends Error {
  status: number;
  body: any;
  constructor(status: number, body: any) {
    super(typeof body?.detail === "string" ? body.detail : body?.detail?.message ?? `HTTP ${status}`);
    this.status = status;
    this.body = body;
  }
}

export async function call<T>(method: string, url: string, body?: unknown): Promise<T> {
  const r = await fetch(url, {
    method,
    headers: body ? { "Content-Type": "application/json" } : undefined,
    body: body ? JSON.stringify(body) : undefined,
  });
  const text = await r.text();
  let data: any = null;
  try { data = text ? JSON.parse(text) : null; } catch { data = { detail: text }; }
  if (!r.ok) throw new ApiError(r.status, data);
  return data as T;
}

export interface Me {
  email: string; display_name: string; groups: string[]; role: "manager" | "operator" | "none";
  is_manager: boolean; is_operator: boolean; manager_group: string; operator_group: string;
}
export interface TraceLink { trace_id: string; url: string | null }
export interface Run {
  run_id: string; workflow: string; source: string; status: string; current_step: string | null;
  requested_by: string; request_text: string; spec: any; approver: string | null; summary: any;
  error: string | null; trace_ids: string[]; sf_query_ids: string[]; sf_record_ids: string[];
  tokens_in: number; tokens_out: number; est_cost_usd: number; created_at: string; updated_at: string;
  completed_at: string | null; wall_s?: number; trace_links?: TraceLink[];
}
export interface Step {
  step: string; status: string; started_at: string; ended_at: string; latency_ms: number;
  tokens_in: number; tokens_out: number; est_cost_usd: number; detail: any;
}
export interface Query { query_id: string; name: string; rows: number; elapsed_ms: number; role: string; warehouse: string; sql?: string }
export interface Check { name: string; description: string; passed: boolean; detail: any }
export interface Citation { type: string; ref: string; text: string }
export interface Draft {
  account_id: string; account_name: string; owner_name: string; contract_id: string; end_date: string;
  churn_score: number; ro_code: string; action_title: string; discount_pct: number; tier: string;
  needs_approval: boolean; rationale: string; policy_notes: string[]; citations: Citation[];
  facts: Record<string, any>;
}
export interface Rec { account_id: string; decision: string; decided_by: string | null; sf_task_id: string | null }
export interface SfWrite {
  ts: string; source: string; workflow: string; requested_by: string; approved_by: string | null;
  service_identity: string; sf_user: string; sobject: string; operation: string; external_id: string;
  sf_id: string | null; status: string; error: string | null; batch_id: string; attempt: number;
}
export interface RunDetail {
  run: Run; steps: Step[]; interrupt: any; active?: boolean; intake?: any; spec?: any; queries?: Query[];
  extract_counts?: Record<string, number>;
  gate?: { passed: boolean; checks: Check[]; as_of_date: string; snapshot_ids: string[] } | null;
  recommendations?: Rec[]; drafts?: Draft[]; sf_result?: any; messages?: { role: string; content: string }[];
  sf_writes: SfWrite[]; trace_links: TraceLink[]; snowflake_query_history?: any[];
}

export const useMe = () =>
  useQuery({ queryKey: ["me"], queryFn: () => call<Me>("GET", "/api/me"), refetchInterval: 15000 });
export const useConfig = () =>
  useQuery({ queryKey: ["config"], queryFn: () => call<any>("GET", "/api/config"), retry: false, staleTime: 60000 });
export const useRuns = () =>
  useQuery({ queryKey: ["runs"], queryFn: () => call<{ runs: Run[] }>("GET", "/api/runs"), refetchInterval: 4000 });
export const useApprovals = (enabled: boolean) =>
  useQuery({ queryKey: ["approvals"], enabled, queryFn: () => call<{ approvals: any[] }>("GET", "/api/approvals"), refetchInterval: 4000 });
export const useRun = (id: string, operator = false) =>
  useQuery({
    queryKey: ["run", id, operator],
    queryFn: () => call<RunDetail>("GET", operator ? `/api/operator/runs/${id}` : `/api/runs/${id}`),
    refetchInterval: (q) => (q.state.data && (q.state.data.run.status === "RUNNING" || q.state.data.active) ? 1500 : 5000),
  });
export const useOperatorRuns = (enabled: boolean) =>
  useQuery({ queryKey: ["oprun"], enabled, queryFn: () => call<{ runs: Run[]; denials: any[] }>("GET", "/api/operator/runs"), refetchInterval: 5000 });

export function useAction() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ method, url, body }: { method: string; url: string; body?: unknown }) => call<any>(method, url, body),
    onSuccess: () => qc.invalidateQueries(),
  });
}

export const STATUS: Record<string, { label: string; cls: string }> = {
  RUNNING: { label: "Running", cls: "bg-blue-100 text-blue-800 border-blue-200" },
  NEEDS_CLARIFICATION: { label: "Needs clarification", cls: "bg-amber-100 text-amber-900 border-amber-200" },
  AWAITING_APPROVAL: { label: "Awaiting approval", cls: "bg-violet-100 text-violet-800 border-violet-200" },
  BLOCKED: { label: "Blocked by validation gate", cls: "bg-red-100 text-red-800 border-red-200" },
  COMPLETED: { label: "Completed", cls: "bg-emerald-100 text-emerald-800 border-emerald-200" },
  FAILED: { label: "Failed", cls: "bg-red-100 text-red-800 border-red-200" },
};
export const usd = (v: number) => `$${Number(v || 0).toFixed(4)}`;
export const ago = (s: string) => {
  const d = (Date.now() - new Date(s).getTime()) / 1000;
  return d < 60 ? `${Math.max(0, Math.round(d))}s ago` : d < 3600 ? `${Math.round(d / 60)}m ago` : d < 86400 ? `${Math.round(d / 3600)}h ago` : new Date(s).toLocaleDateString();
};
export const STEP_LABEL: Record<string, string> = {
  intake: "Intake agent", clarify: "Clarifying question", snowflake_extract: "Snowflake SQL",
  score: "Churn scoring", validate: "Validation gate", draft: "Drafting agent", approval: "Manager approval",
  sf_write: "Salesforce write-back", "sf_write (re-run)": "Salesforce write-back (re-run)",
  load_candidates: "Load prospects", dedupe_open_mqos: "Skip open MQOs", write_mqos: "Salesforce write (MQO)",
};
export const PIPELINE = ["intake", "snowflake_extract", "score", "validate", "draft", "approval", "sf_write"];
