import { useQuery, useSuspenseQuery, useMutation } from "@tanstack/react-query";
import type { UseQueryOptions, UseSuspenseQueryOptions, UseMutationOptions } from "@tanstack/react-query";
export class ApiError extends Error {
    status: number;
    statusText: string;
    body: unknown;
    constructor(status: number, statusText: string, body: unknown){
        super(`HTTP ${status}: ${statusText}`);
        this.name = "ApiError";
        this.status = status;
        this.statusText = statusText;
        this.body = body;
    }
}
export interface Approve {
    decisions: Record<string, string>;
}
export interface Clarify {
    answer: string;
}
export interface HTTPValidationError {
    detail?: ValidationError[];
}
export interface NewRun {
    request: string;
}
export interface ValidationError {
    ctx?: Record<string, unknown>;
    input?: unknown;
    loc: (string | number)[];
    msg: string;
    type: string;
}
export interface VersionOut {
    version: string;
}
export interface ListApprovalsParams {
    "x-forwarded-access-token"?: string | null;
}
export const listApprovals = async (params?: ListApprovalsParams, options?: RequestInit): Promise<{
    data: unknown;
}> =>{
    const res = await fetch("/api/approvals", {
        ...options,
        method: "GET",
        headers: {
            ...(params?.["x-forwarded-access-token"] != null && {
                "x-forwarded-access-token": params["x-forwarded-access-token"]
            }),
            ...options?.headers
        }
    });
    if (!res.ok) {
        const body = await res.text();
        let parsed: unknown;
        try {
            parsed = JSON.parse(body);
        } catch  {
            parsed = body;
        }
        throw new ApiError(res.status, res.statusText, parsed);
    }
    return {
        data: await res.json()
    };
};
export const listApprovalsKey = (params?: ListApprovalsParams)=>{
    return [
        "/api/approvals",
        params
    ] as const;
};
export function useListApprovals<TData = {
    data: unknown;
}>(options?: {
    params?: ListApprovalsParams;
    query?: Omit<UseQueryOptions<{
        data: unknown;
    }, ApiError, TData>, "queryKey" | "queryFn">;
}) {
    return useQuery({
        queryKey: listApprovalsKey(options?.params),
        queryFn: ()=>listApprovals(options?.params),
        ...options?.query
    });
}
export function useListApprovalsSuspense<TData = {
    data: unknown;
}>(options?: {
    params?: ListApprovalsParams;
    query?: Omit<UseSuspenseQueryOptions<{
        data: unknown;
    }, ApiError, TData>, "queryKey" | "queryFn">;
}) {
    return useSuspenseQuery({
        queryKey: listApprovalsKey(options?.params),
        queryFn: ()=>listApprovals(options?.params),
        ...options?.query
    });
}
export interface ConfigParams {
    "x-forwarded-access-token"?: string | null;
}
export const config = async (params?: ConfigParams, options?: RequestInit): Promise<{
    data: Record<string, unknown>;
}> =>{
    const res = await fetch("/api/config", {
        ...options,
        method: "GET",
        headers: {
            ...(params?.["x-forwarded-access-token"] != null && {
                "x-forwarded-access-token": params["x-forwarded-access-token"]
            }),
            ...options?.headers
        }
    });
    if (!res.ok) {
        const body = await res.text();
        let parsed: unknown;
        try {
            parsed = JSON.parse(body);
        } catch  {
            parsed = body;
        }
        throw new ApiError(res.status, res.statusText, parsed);
    }
    return {
        data: await res.json()
    };
};
export const configKey = (params?: ConfigParams)=>{
    return [
        "/api/config",
        params
    ] as const;
};
export function useConfig<TData = {
    data: Record<string, unknown>;
}>(options?: {
    params?: ConfigParams;
    query?: Omit<UseQueryOptions<{
        data: Record<string, unknown>;
    }, ApiError, TData>, "queryKey" | "queryFn">;
}) {
    return useQuery({
        queryKey: configKey(options?.params),
        queryFn: ()=>config(options?.params),
        ...options?.query
    });
}
export function useConfigSuspense<TData = {
    data: Record<string, unknown>;
}>(options?: {
    params?: ConfigParams;
    query?: Omit<UseSuspenseQueryOptions<{
        data: Record<string, unknown>;
    }, ApiError, TData>, "queryKey" | "queryFn">;
}) {
    return useSuspenseQuery({
        queryKey: configKey(options?.params),
        queryFn: ()=>config(options?.params),
        ...options?.query
    });
}
export interface MeParams {
    "x-forwarded-access-token"?: string | null;
}
export const me = async (params?: MeParams, options?: RequestInit): Promise<{
    data: Record<string, unknown>;
}> =>{
    const res = await fetch("/api/me", {
        ...options,
        method: "GET",
        headers: {
            ...(params?.["x-forwarded-access-token"] != null && {
                "x-forwarded-access-token": params["x-forwarded-access-token"]
            }),
            ...options?.headers
        }
    });
    if (!res.ok) {
        const body = await res.text();
        let parsed: unknown;
        try {
            parsed = JSON.parse(body);
        } catch  {
            parsed = body;
        }
        throw new ApiError(res.status, res.statusText, parsed);
    }
    return {
        data: await res.json()
    };
};
export const meKey = (params?: MeParams)=>{
    return [
        "/api/me",
        params
    ] as const;
};
export function useMe<TData = {
    data: Record<string, unknown>;
}>(options?: {
    params?: MeParams;
    query?: Omit<UseQueryOptions<{
        data: Record<string, unknown>;
    }, ApiError, TData>, "queryKey" | "queryFn">;
}) {
    return useQuery({
        queryKey: meKey(options?.params),
        queryFn: ()=>me(options?.params),
        ...options?.query
    });
}
export function useMeSuspense<TData = {
    data: Record<string, unknown>;
}>(options?: {
    params?: MeParams;
    query?: Omit<UseSuspenseQueryOptions<{
        data: Record<string, unknown>;
    }, ApiError, TData>, "queryKey" | "queryFn">;
}) {
    return useSuspenseQuery({
        queryKey: meKey(options?.params),
        queryFn: ()=>me(options?.params),
        ...options?.query
    });
}
export interface RollbackBatchParams {
    batch_id: string;
    "x-forwarded-access-token"?: string | null;
}
export const rollbackBatch = async (params: RollbackBatchParams, options?: RequestInit): Promise<{
    data: unknown;
}> =>{
    const res = await fetch(`/api/operator/batches/${params.batch_id}/rollback`, {
        ...options,
        method: "POST",
        headers: {
            ...(params?.["x-forwarded-access-token"] != null && {
                "x-forwarded-access-token": params["x-forwarded-access-token"]
            }),
            ...options?.headers
        }
    });
    if (!res.ok) {
        const body = await res.text();
        let parsed: unknown;
        try {
            parsed = JSON.parse(body);
        } catch  {
            parsed = body;
        }
        throw new ApiError(res.status, res.statusText, parsed);
    }
    return {
        data: await res.json()
    };
};
export function useRollbackBatch(options?: {
    mutation?: UseMutationOptions<{
        data: unknown;
    }, ApiError, {
        params: RollbackBatchParams;
    }>;
}) {
    return useMutation({
        mutationFn: (vars)=>rollbackBatch(vars.params),
        ...options?.mutation
    });
}
export interface OperatorRunsParams {
    "x-forwarded-access-token"?: string | null;
}
export const operatorRuns = async (params?: OperatorRunsParams, options?: RequestInit): Promise<{
    data: unknown;
}> =>{
    const res = await fetch("/api/operator/runs", {
        ...options,
        method: "GET",
        headers: {
            ...(params?.["x-forwarded-access-token"] != null && {
                "x-forwarded-access-token": params["x-forwarded-access-token"]
            }),
            ...options?.headers
        }
    });
    if (!res.ok) {
        const body = await res.text();
        let parsed: unknown;
        try {
            parsed = JSON.parse(body);
        } catch  {
            parsed = body;
        }
        throw new ApiError(res.status, res.statusText, parsed);
    }
    return {
        data: await res.json()
    };
};
export const operatorRunsKey = (params?: OperatorRunsParams)=>{
    return [
        "/api/operator/runs",
        params
    ] as const;
};
export function useOperatorRuns<TData = {
    data: unknown;
}>(options?: {
    params?: OperatorRunsParams;
    query?: Omit<UseQueryOptions<{
        data: unknown;
    }, ApiError, TData>, "queryKey" | "queryFn">;
}) {
    return useQuery({
        queryKey: operatorRunsKey(options?.params),
        queryFn: ()=>operatorRuns(options?.params),
        ...options?.query
    });
}
export function useOperatorRunsSuspense<TData = {
    data: unknown;
}>(options?: {
    params?: OperatorRunsParams;
    query?: Omit<UseSuspenseQueryOptions<{
        data: unknown;
    }, ApiError, TData>, "queryKey" | "queryFn">;
}) {
    return useSuspenseQuery({
        queryKey: operatorRunsKey(options?.params),
        queryFn: ()=>operatorRuns(options?.params),
        ...options?.query
    });
}
export interface OperatorRunParams {
    run_id: string;
    "x-forwarded-access-token"?: string | null;
}
export const operatorRun = async (params: OperatorRunParams, options?: RequestInit): Promise<{
    data: unknown;
}> =>{
    const res = await fetch(`/api/operator/runs/${params.run_id}`, {
        ...options,
        method: "GET",
        headers: {
            ...(params?.["x-forwarded-access-token"] != null && {
                "x-forwarded-access-token": params["x-forwarded-access-token"]
            }),
            ...options?.headers
        }
    });
    if (!res.ok) {
        const body = await res.text();
        let parsed: unknown;
        try {
            parsed = JSON.parse(body);
        } catch  {
            parsed = body;
        }
        throw new ApiError(res.status, res.statusText, parsed);
    }
    return {
        data: await res.json()
    };
};
export const operatorRunKey = (params?: OperatorRunParams)=>{
    return [
        "/api/operator/runs/{run_id}",
        params
    ] as const;
};
export function useOperatorRun<TData = {
    data: unknown;
}>(options: {
    params: OperatorRunParams;
    query?: Omit<UseQueryOptions<{
        data: unknown;
    }, ApiError, TData>, "queryKey" | "queryFn">;
}) {
    return useQuery({
        queryKey: operatorRunKey(options.params),
        queryFn: ()=>operatorRun(options.params),
        ...options?.query
    });
}
export function useOperatorRunSuspense<TData = {
    data: unknown;
}>(options: {
    params: OperatorRunParams;
    query?: Omit<UseSuspenseQueryOptions<{
        data: unknown;
    }, ApiError, TData>, "queryKey" | "queryFn">;
}) {
    return useSuspenseQuery({
        queryKey: operatorRunKey(options.params),
        queryFn: ()=>operatorRun(options.params),
        ...options?.query
    });
}
export interface ListRunsParams {
    "x-forwarded-access-token"?: string | null;
}
export const listRuns = async (params?: ListRunsParams, options?: RequestInit): Promise<{
    data: unknown;
}> =>{
    const res = await fetch("/api/runs", {
        ...options,
        method: "GET",
        headers: {
            ...(params?.["x-forwarded-access-token"] != null && {
                "x-forwarded-access-token": params["x-forwarded-access-token"]
            }),
            ...options?.headers
        }
    });
    if (!res.ok) {
        const body = await res.text();
        let parsed: unknown;
        try {
            parsed = JSON.parse(body);
        } catch  {
            parsed = body;
        }
        throw new ApiError(res.status, res.statusText, parsed);
    }
    return {
        data: await res.json()
    };
};
export const listRunsKey = (params?: ListRunsParams)=>{
    return [
        "/api/runs",
        params
    ] as const;
};
export function useListRuns<TData = {
    data: unknown;
}>(options?: {
    params?: ListRunsParams;
    query?: Omit<UseQueryOptions<{
        data: unknown;
    }, ApiError, TData>, "queryKey" | "queryFn">;
}) {
    return useQuery({
        queryKey: listRunsKey(options?.params),
        queryFn: ()=>listRuns(options?.params),
        ...options?.query
    });
}
export function useListRunsSuspense<TData = {
    data: unknown;
}>(options?: {
    params?: ListRunsParams;
    query?: Omit<UseSuspenseQueryOptions<{
        data: unknown;
    }, ApiError, TData>, "queryKey" | "queryFn">;
}) {
    return useSuspenseQuery({
        queryKey: listRunsKey(options?.params),
        queryFn: ()=>listRuns(options?.params),
        ...options?.query
    });
}
export interface CreateRunParams {
    "x-forwarded-access-token"?: string | null;
}
export const createRun = async (data: NewRun, params?: CreateRunParams, options?: RequestInit): Promise<{
    data: unknown;
}> =>{
    const res = await fetch("/api/runs", {
        ...options,
        method: "POST",
        headers: {
            "Content-Type": "application/json",
            ...(params?.["x-forwarded-access-token"] != null && {
                "x-forwarded-access-token": params["x-forwarded-access-token"]
            }),
            ...options?.headers
        },
        body: JSON.stringify(data)
    });
    if (!res.ok) {
        const body = await res.text();
        let parsed: unknown;
        try {
            parsed = JSON.parse(body);
        } catch  {
            parsed = body;
        }
        throw new ApiError(res.status, res.statusText, parsed);
    }
    return {
        data: await res.json()
    };
};
export function useCreateRun(options?: {
    mutation?: UseMutationOptions<{
        data: unknown;
    }, ApiError, {
        params: CreateRunParams;
        data: NewRun;
    }>;
}) {
    return useMutation({
        mutationFn: (vars)=>createRun(vars.data, vars.params),
        ...options?.mutation
    });
}
export interface GetRunParams {
    run_id: string;
    "x-forwarded-access-token"?: string | null;
}
export const getRun = async (params: GetRunParams, options?: RequestInit): Promise<{
    data: unknown;
}> =>{
    const res = await fetch(`/api/runs/${params.run_id}`, {
        ...options,
        method: "GET",
        headers: {
            ...(params?.["x-forwarded-access-token"] != null && {
                "x-forwarded-access-token": params["x-forwarded-access-token"]
            }),
            ...options?.headers
        }
    });
    if (!res.ok) {
        const body = await res.text();
        let parsed: unknown;
        try {
            parsed = JSON.parse(body);
        } catch  {
            parsed = body;
        }
        throw new ApiError(res.status, res.statusText, parsed);
    }
    return {
        data: await res.json()
    };
};
export const getRunKey = (params?: GetRunParams)=>{
    return [
        "/api/runs/{run_id}",
        params
    ] as const;
};
export function useGetRun<TData = {
    data: unknown;
}>(options: {
    params: GetRunParams;
    query?: Omit<UseQueryOptions<{
        data: unknown;
    }, ApiError, TData>, "queryKey" | "queryFn">;
}) {
    return useQuery({
        queryKey: getRunKey(options.params),
        queryFn: ()=>getRun(options.params),
        ...options?.query
    });
}
export function useGetRunSuspense<TData = {
    data: unknown;
}>(options: {
    params: GetRunParams;
    query?: Omit<UseSuspenseQueryOptions<{
        data: unknown;
    }, ApiError, TData>, "queryKey" | "queryFn">;
}) {
    return useSuspenseQuery({
        queryKey: getRunKey(options.params),
        queryFn: ()=>getRun(options.params),
        ...options?.query
    });
}
export interface ApproveRunParams {
    run_id: string;
    "x-forwarded-access-token"?: string | null;
}
export const approveRun = async (params: ApproveRunParams, data: Approve, options?: RequestInit): Promise<{
    data: unknown;
}> =>{
    const res = await fetch(`/api/runs/${params.run_id}/approve`, {
        ...options,
        method: "POST",
        headers: {
            "Content-Type": "application/json",
            ...(params?.["x-forwarded-access-token"] != null && {
                "x-forwarded-access-token": params["x-forwarded-access-token"]
            }),
            ...options?.headers
        },
        body: JSON.stringify(data)
    });
    if (!res.ok) {
        const body = await res.text();
        let parsed: unknown;
        try {
            parsed = JSON.parse(body);
        } catch  {
            parsed = body;
        }
        throw new ApiError(res.status, res.statusText, parsed);
    }
    return {
        data: await res.json()
    };
};
export function useApproveRun(options?: {
    mutation?: UseMutationOptions<{
        data: unknown;
    }, ApiError, {
        params: ApproveRunParams;
        data: Approve;
    }>;
}) {
    return useMutation({
        mutationFn: (vars)=>approveRun(vars.params, vars.data),
        ...options?.mutation
    });
}
export interface ClarifyRunParams {
    run_id: string;
    "x-forwarded-access-token"?: string | null;
}
export const clarifyRun = async (params: ClarifyRunParams, data: Clarify, options?: RequestInit): Promise<{
    data: unknown;
}> =>{
    const res = await fetch(`/api/runs/${params.run_id}/clarify`, {
        ...options,
        method: "POST",
        headers: {
            "Content-Type": "application/json",
            ...(params?.["x-forwarded-access-token"] != null && {
                "x-forwarded-access-token": params["x-forwarded-access-token"]
            }),
            ...options?.headers
        },
        body: JSON.stringify(data)
    });
    if (!res.ok) {
        const body = await res.text();
        let parsed: unknown;
        try {
            parsed = JSON.parse(body);
        } catch  {
            parsed = body;
        }
        throw new ApiError(res.status, res.statusText, parsed);
    }
    return {
        data: await res.json()
    };
};
export function useClarifyRun(options?: {
    mutation?: UseMutationOptions<{
        data: unknown;
    }, ApiError, {
        params: ClarifyRunParams;
        data: Clarify;
    }>;
}) {
    return useMutation({
        mutationFn: (vars)=>clarifyRun(vars.params, vars.data),
        ...options?.mutation
    });
}
export interface RerunSfWriteParams {
    run_id: string;
    "x-forwarded-access-token"?: string | null;
}
export const rerunSfWrite = async (params: RerunSfWriteParams, options?: RequestInit): Promise<{
    data: unknown;
}> =>{
    const res = await fetch(`/api/runs/${params.run_id}/rerun-sf-write`, {
        ...options,
        method: "POST",
        headers: {
            ...(params?.["x-forwarded-access-token"] != null && {
                "x-forwarded-access-token": params["x-forwarded-access-token"]
            }),
            ...options?.headers
        }
    });
    if (!res.ok) {
        const body = await res.text();
        let parsed: unknown;
        try {
            parsed = JSON.parse(body);
        } catch  {
            parsed = body;
        }
        throw new ApiError(res.status, res.statusText, parsed);
    }
    return {
        data: await res.json()
    };
};
export function useRerunSfWrite(options?: {
    mutation?: UseMutationOptions<{
        data: unknown;
    }, ApiError, {
        params: RerunSfWriteParams;
    }>;
}) {
    return useMutation({
        mutationFn: (vars)=>rerunSfWrite(vars.params),
        ...options?.mutation
    });
}
export const version = async (options?: RequestInit): Promise<{
    data: VersionOut;
}> =>{
    const res = await fetch("/api/version", {
        ...options,
        method: "GET"
    });
    if (!res.ok) {
        const body = await res.text();
        let parsed: unknown;
        try {
            parsed = JSON.parse(body);
        } catch  {
            parsed = body;
        }
        throw new ApiError(res.status, res.statusText, parsed);
    }
    return {
        data: await res.json()
    };
};
export const versionKey = ()=>{
    return [
        "/api/version"
    ] as const;
};
export function useVersion<TData = {
    data: VersionOut;
}>(options?: {
    query?: Omit<UseQueryOptions<{
        data: VersionOut;
    }, ApiError, TData>, "queryKey" | "queryFn">;
}) {
    return useQuery({
        queryKey: versionKey(),
        queryFn: ()=>version(),
        ...options?.query
    });
}
export function useVersionSuspense<TData = {
    data: VersionOut;
}>(options?: {
    query?: Omit<UseSuspenseQueryOptions<{
        data: VersionOut;
    }, ApiError, TData>, "queryKey" | "queryFn">;
}) {
    return useSuspenseQuery({
        queryKey: versionKey(),
        queryFn: ()=>version(),
        ...options?.query
    });
}
