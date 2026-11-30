import type { Failure, Stats } from "./types";

const API_URL = import.meta.env.VITE_API_URL ?? "http://localhost:8000";

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const headers = new Headers(init?.headers);
  const key = sessionStorage.getItem("fi-api-key");
  if (key) headers.set("X-API-Key", key);
  if (init?.body) headers.set("Content-Type", "application/json");
  const response = await fetch(`${API_URL}${path}`, { ...init, headers });
  if (!response.ok) {
    const message = await response.text();
    throw new Error(message || `HTTP ${response.status}`);
  }
  return response.json() as Promise<T>;
}

export type Enrichment = { analysis_id?: string; semantic_status: string; rca_status: string;
  matches: {incident_id: string; test_name: string; similarity: number}[];
  evidence: Record<string,string>; rca?: {claims: {hypothesis: string; evidence_ids: string[]}[]}; };
export type Flaky = {repo: string; environment: string; test_key: string; test_name: string; observed_runs: number; flaky_runs: number; rate: number};
export type Feedback = {id: string; verdict: string; owner: string; note: string};
export const api = {
  flaky: () => request<Flaky[]>("/api/v1/flakiness"),
  enterprise: () => request<Record<string,Record<string,number>>>("/api/v1/enterprise/stats"),
  enrichment: (id: string) => request<Enrichment | null>(`/api/v1/failures/${id}/enrich`),
  enrich: (id: string) => request<Enrichment>(`/api/v1/failures/${id}/enrich`, {method:"POST"}),
  feedback: (id: string) => request<Feedback[]>(`/api/v1/failures/${id}/feedback`),
  review: (id: string, body: object) => request(`/api/v1/failures/${id}/feedback`, {method:"POST", body:JSON.stringify(body)}),
  integrations: () => request<Record<string,boolean>>("/api/v1/integrations"),
  deliver: (id:string,target:string) => request<{status:string;external_ref:string|null}>(`/api/v1/failures/${id}/deliver/${target}`, {method:"POST"}),
  stats: () => request<Stats>("/api/v1/stats"),
  failures: () => request<Failure[]>("/api/v1/failures?limit=100"),
  failure: (id: string) => request<Failure>(`/api/v1/failures/${id}`),
  reanalyze: (id: string) =>
    request(`/api/v1/failures/${id}/reanalyze`, { method: "POST" }),
};
