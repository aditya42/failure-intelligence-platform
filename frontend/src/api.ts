import type { Failure, Stats } from "./types";

const API_URL = import.meta.env.VITE_API_URL ?? "http://localhost:8000";

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_URL}${path}`, init);
  if (!response.ok) {
    const message = await response.text();
    throw new Error(message || `HTTP ${response.status}`);
  }
  return response.json() as Promise<T>;
}

export const api = {
  stats: () => request<Stats>("/api/v1/stats"),
  failures: () => request<Failure[]>("/api/v1/failures?limit=100"),
  failure: (id: string) => request<Failure>(`/api/v1/failures/${id}`),
  reanalyze: (id: string) =>
    request(`/api/v1/failures/${id}/reanalyze`, { method: "POST" }),
};
