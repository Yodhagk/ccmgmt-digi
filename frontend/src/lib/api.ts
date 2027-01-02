"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

export class ApiError extends Error {
  constructor(message: string, public status: number) {
    super(message);
  }
}

export async function api<T = any>(path: string, body?: unknown, headers: Record<string, string> = {}): Promise<T> {
  return send<T>(path, {
    method: body === undefined ? "GET" : "POST",
    headers: { "Content-Type": "application/json", ...headers },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
}

/** Sends a file as the raw request body. */
export function apiUpload<T = any>(path: string, file: File, headers: Record<string, string> = {}): Promise<T> {
  return send<T>(path, { method: "POST", headers: { "Content-Type": "application/octet-stream", ...headers }, body: file });
}

async function send<T>(path: string, init: RequestInit & { headers: Record<string, string> }): Promise<T> {
  const response = await fetch(`/api/v1${path}`, { ...init, headers: { "X-Requested-With": "finedge", ...init.headers } });
  if (!response.ok) {
    const detail = (await response.json().catch(() => null))?.detail;
    const message = Array.isArray(detail)
      ? detail.map((d) => `${d.loc?.at(-1)}: ${d.msg}`).join("; ")
      : (detail ?? "The server could not complete the request");
    throw new ApiError(message, response.status);
  }
  return response.status === 204 ? (undefined as T) : response.json();
}

export function useApi<T = any>(path: string, enabled = true) {
  return useQuery<T, ApiError>({ queryKey: [path], queryFn: () => api<T>(path), enabled });
}

/** A write that refreshes every cached read afterwards, since balances are interrelated. */
export function useWrite<V>(run: (value: V) => Promise<unknown>) {
  const client = useQueryClient();
  return useMutation<unknown, ApiError, V>({ mutationFn: run, onSuccess: () => client.invalidateQueries() });
}

export type Me = {
  currency: string;
  locale: string;
  email_verified: boolean;
  workspace_id: string;
  workspace_name: string;
  account_type: "individual" | "workspace";
  employee_id: string | null;
  id: string;
  email: string;
  full_name: string;
  role: string;
  customer_id: string | null;
  permissions: string[];
};

export function useMe() {
  const query = useApi<Me>("/auth/me");
  return { ...query, can: (permission: string) => !!query.data?.permissions.includes(permission) };
}
