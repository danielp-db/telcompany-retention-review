import { useQuery } from "@tanstack/react-query";

export interface SfRecord { Id: string; External_Id__c: string | null; IsDeleted: boolean; CreatedDate: string; CreatedById: string | null; [k: string]: unknown }
export interface Summary { org: string; api_version: string; objects: { sobject: string; live: number; deleted: number }[]; api_usage: { used: number; max: number } }
export interface ApiCall { ts: string; caller: string; sf_user: string; method: string; path: string; status: number; records: number; latency_ms: number }

async function get<T>(url: string): Promise<T> {
  const r = await fetch(url);
  if (!r.ok) throw new Error(`HTTP ${r.status}`);
  return r.json();
}

export const useSummary = () => useQuery({ queryKey: ["summary"], queryFn: () => get<Summary>("/api/summary"), refetchInterval: 4000 });
export const useRecords = (sobject: string, includeDeleted: boolean) =>
  useQuery({ queryKey: ["records", sobject, includeDeleted], refetchInterval: 4000,
    queryFn: () => get<{ records: SfRecord[] }>(`/api/records?sobject=${sobject}&include_deleted=${includeDeleted}`) });
export const useApiLog = () => useQuery({ queryKey: ["apilog"], queryFn: () => get<{ calls: ApiCall[] }>("/api/api-log?limit=40"), refetchInterval: 4000 });
