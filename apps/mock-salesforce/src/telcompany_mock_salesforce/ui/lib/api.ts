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
export interface Body_token_services_oauth2_token_post {
    client_id: string;
    client_secret: string;
    grant_type: string;
}
export interface HTTPValidationError {
    detail?: ValidationError[];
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
export interface ApiLogParams {
    limit?: number;
}
export const apiLog = async (params?: ApiLogParams, options?: RequestInit): Promise<{
    data: Record<string, unknown>;
}> =>{
    const searchParams = new URLSearchParams();
    if (params?.limit != null) searchParams.set("limit", String(params?.limit));
    const queryString = searchParams.toString();
    const url = queryString ? `/api/api-log?${queryString}` : "/api/api-log";
    const res = await fetch(url, {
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
export const apiLogKey = (params?: ApiLogParams)=>{
    return [
        "/api/api-log",
        params
    ] as const;
};
export function useApiLog<TData = {
    data: Record<string, unknown>;
}>(options?: {
    params?: ApiLogParams;
    query?: Omit<UseQueryOptions<{
        data: Record<string, unknown>;
    }, ApiError, TData>, "queryKey" | "queryFn">;
}) {
    return useQuery({
        queryKey: apiLogKey(options?.params),
        queryFn: ()=>apiLog(options?.params),
        ...options?.query
    });
}
export function useApiLogSuspense<TData = {
    data: Record<string, unknown>;
}>(options?: {
    params?: ApiLogParams;
    query?: Omit<UseSuspenseQueryOptions<{
        data: Record<string, unknown>;
    }, ApiError, TData>, "queryKey" | "queryFn">;
}) {
    return useSuspenseQuery({
        queryKey: apiLogKey(options?.params),
        queryFn: ()=>apiLog(options?.params),
        ...options?.query
    });
}
export interface RecordsParams {
    sobject?: string;
    include_deleted?: boolean;
    limit?: number;
}
export const records = async (params?: RecordsParams, options?: RequestInit): Promise<{
    data: Record<string, unknown>;
}> =>{
    const searchParams = new URLSearchParams();
    if (params?.sobject != null) searchParams.set("sobject", String(params?.sobject));
    if (params?.include_deleted != null) searchParams.set("include_deleted", String(params?.include_deleted));
    if (params?.limit != null) searchParams.set("limit", String(params?.limit));
    const queryString = searchParams.toString();
    const url = queryString ? `/api/records?${queryString}` : "/api/records";
    const res = await fetch(url, {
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
export const recordsKey = (params?: RecordsParams)=>{
    return [
        "/api/records",
        params
    ] as const;
};
export function useRecords<TData = {
    data: Record<string, unknown>;
}>(options?: {
    params?: RecordsParams;
    query?: Omit<UseQueryOptions<{
        data: Record<string, unknown>;
    }, ApiError, TData>, "queryKey" | "queryFn">;
}) {
    return useQuery({
        queryKey: recordsKey(options?.params),
        queryFn: ()=>records(options?.params),
        ...options?.query
    });
}
export function useRecordsSuspense<TData = {
    data: Record<string, unknown>;
}>(options?: {
    params?: RecordsParams;
    query?: Omit<UseSuspenseQueryOptions<{
        data: Record<string, unknown>;
    }, ApiError, TData>, "queryKey" | "queryFn">;
}) {
    return useSuspenseQuery({
        queryKey: recordsKey(options?.params),
        queryFn: ()=>records(options?.params),
        ...options?.query
    });
}
export const summary = async (options?: RequestInit): Promise<{
    data: Record<string, unknown>;
}> =>{
    const res = await fetch("/api/summary", {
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
export const summaryKey = ()=>{
    return [
        "/api/summary"
    ] as const;
};
export function useSummary<TData = {
    data: Record<string, unknown>;
}>(options?: {
    query?: Omit<UseQueryOptions<{
        data: Record<string, unknown>;
    }, ApiError, TData>, "queryKey" | "queryFn">;
}) {
    return useQuery({
        queryKey: summaryKey(),
        queryFn: ()=>summary(),
        ...options?.query
    });
}
export function useSummarySuspense<TData = {
    data: Record<string, unknown>;
}>(options?: {
    query?: Omit<UseSuspenseQueryOptions<{
        data: Record<string, unknown>;
    }, ApiError, TData>, "queryKey" | "queryFn">;
}) {
    return useSuspenseQuery({
        queryKey: summaryKey(),
        queryFn: ()=>summary(),
        ...options?.query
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
export interface Composite_delete_services_data_v61_0_composite_sobjects_deleteParams {
    ids: string;
    allOrNone?: string;
    "x-sfdc-authorization"?: string | null;
}
export const composite_delete_services_data_v61_0_composite_sobjects_delete = async (params: Composite_delete_services_data_v61_0_composite_sobjects_deleteParams, options?: RequestInit): Promise<{
    data: unknown;
}> =>{
    const searchParams = new URLSearchParams();
    if (params.ids != null) searchParams.set("ids", String(params.ids));
    if (params?.allOrNone != null) searchParams.set("allOrNone", String(params?.allOrNone));
    const queryString = searchParams.toString();
    const url = queryString ? `/services/data/v61.0/composite/sobjects?${queryString}` : "/services/data/v61.0/composite/sobjects";
    const res = await fetch(url, {
        ...options,
        method: "DELETE",
        headers: {
            ...(params?.["x-sfdc-authorization"] != null && {
                "x-sfdc-authorization": params["x-sfdc-authorization"]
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
export function useComposite_delete_services_data_v61_0_composite_sobjects_delete(options?: {
    mutation?: UseMutationOptions<{
        data: unknown;
    }, ApiError, {
        params: Composite_delete_services_data_v61_0_composite_sobjects_deleteParams;
    }>;
}) {
    return useMutation({
        mutationFn: (vars)=>composite_delete_services_data_v61_0_composite_sobjects_delete(vars.params),
        ...options?.mutation
    });
}
export interface Composite_upsert_services_data_v61_0_composite_sobjects__sobject___key_field__patchParams {
    sobject: string;
    key_field: string;
    "x-sfdc-authorization"?: string | null;
}
export const composite_upsert_services_data_v61_0_composite_sobjects__sobject___key_field__patch = async (params: Composite_upsert_services_data_v61_0_composite_sobjects__sobject___key_field__patchParams, options?: RequestInit): Promise<{
    data: unknown;
}> =>{
    const res = await fetch(`/services/data/v61.0/composite/sobjects/${params.sobject}/${params.key_field}`, {
        ...options,
        method: "PATCH",
        headers: {
            ...(params?.["x-sfdc-authorization"] != null && {
                "x-sfdc-authorization": params["x-sfdc-authorization"]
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
export function useComposite_upsert_services_data_v61_0_composite_sobjects__sobject___key_field__patch(options?: {
    mutation?: UseMutationOptions<{
        data: unknown;
    }, ApiError, {
        params: Composite_upsert_services_data_v61_0_composite_sobjects__sobject___key_field__patchParams;
    }>;
}) {
    return useMutation({
        mutationFn: (vars)=>composite_upsert_services_data_v61_0_composite_sobjects__sobject___key_field__patch(vars.params),
        ...options?.mutation
    });
}
export interface Limits_services_data_v61_0_limits_getParams {
    "x-sfdc-authorization"?: string | null;
}
export const limits_services_data_v61_0_limits_get = async (params?: Limits_services_data_v61_0_limits_getParams, options?: RequestInit): Promise<{
    data: unknown;
}> =>{
    const res = await fetch("/services/data/v61.0/limits", {
        ...options,
        method: "GET",
        headers: {
            ...(params?.["x-sfdc-authorization"] != null && {
                "x-sfdc-authorization": params["x-sfdc-authorization"]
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
export const limits_services_data_v61_0_limits_getKey = (params?: Limits_services_data_v61_0_limits_getParams)=>{
    return [
        "/services/data/v61.0/limits",
        params
    ] as const;
};
export function useLimits_services_data_v61_0_limits_get<TData = {
    data: unknown;
}>(options?: {
    params?: Limits_services_data_v61_0_limits_getParams;
    query?: Omit<UseQueryOptions<{
        data: unknown;
    }, ApiError, TData>, "queryKey" | "queryFn">;
}) {
    return useQuery({
        queryKey: limits_services_data_v61_0_limits_getKey(options?.params),
        queryFn: ()=>limits_services_data_v61_0_limits_get(options?.params),
        ...options?.query
    });
}
export function useLimits_services_data_v61_0_limits_getSuspense<TData = {
    data: unknown;
}>(options?: {
    params?: Limits_services_data_v61_0_limits_getParams;
    query?: Omit<UseSuspenseQueryOptions<{
        data: unknown;
    }, ApiError, TData>, "queryKey" | "queryFn">;
}) {
    return useSuspenseQuery({
        queryKey: limits_services_data_v61_0_limits_getKey(options?.params),
        queryFn: ()=>limits_services_data_v61_0_limits_get(options?.params),
        ...options?.query
    });
}
export interface Query_services_data_v61_0_query_getParams {
    q: string;
    "x-sfdc-authorization"?: string | null;
}
export const query_services_data_v61_0_query_get = async (params: Query_services_data_v61_0_query_getParams, options?: RequestInit): Promise<{
    data: unknown;
}> =>{
    const searchParams = new URLSearchParams();
    if (params.q != null) searchParams.set("q", String(params.q));
    const queryString = searchParams.toString();
    const url = queryString ? `/services/data/v61.0/query?${queryString}` : "/services/data/v61.0/query";
    const res = await fetch(url, {
        ...options,
        method: "GET",
        headers: {
            ...(params?.["x-sfdc-authorization"] != null && {
                "x-sfdc-authorization": params["x-sfdc-authorization"]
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
export const query_services_data_v61_0_query_getKey = (params?: Query_services_data_v61_0_query_getParams)=>{
    return [
        "/services/data/v61.0/query",
        params
    ] as const;
};
export function useQuery_services_data_v61_0_query_get<TData = {
    data: unknown;
}>(options: {
    params: Query_services_data_v61_0_query_getParams;
    query?: Omit<UseQueryOptions<{
        data: unknown;
    }, ApiError, TData>, "queryKey" | "queryFn">;
}) {
    return useQuery({
        queryKey: query_services_data_v61_0_query_getKey(options.params),
        queryFn: ()=>query_services_data_v61_0_query_get(options.params),
        ...options?.query
    });
}
export function useQuery_services_data_v61_0_query_getSuspense<TData = {
    data: unknown;
}>(options: {
    params: Query_services_data_v61_0_query_getParams;
    query?: Omit<UseSuspenseQueryOptions<{
        data: unknown;
    }, ApiError, TData>, "queryKey" | "queryFn">;
}) {
    return useSuspenseQuery({
        queryKey: query_services_data_v61_0_query_getKey(options.params),
        queryFn: ()=>query_services_data_v61_0_query_get(options.params),
        ...options?.query
    });
}
export const token_services_oauth2_token_post = async (data: Body_token_services_oauth2_token_post, options?: RequestInit): Promise<{
    data: unknown;
}> =>{
    const res = await fetch("/services/oauth2/token", {
        ...options,
        method: "POST",
        headers: {
            "Content-Type": "application/x-www-form-urlencoded",
            ...options?.headers
        },
        body: new URLSearchParams(data as Record<string, string>)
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
export function useToken_services_oauth2_token_post(options?: {
    mutation?: UseMutationOptions<{
        data: unknown;
    }, ApiError, Body_token_services_oauth2_token_post>;
}) {
    return useMutation({
        mutationFn: (data)=>token_services_oauth2_token_post(data),
        ...options?.mutation
    });
}
