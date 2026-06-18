// Typed generic API helper: a failed call throws, a successful one returns the
// inferred T. The type annotation at each call site is the API contract, so a
// backend shape change surfaces as a compile error rather than a runtime one.

import type { ChatResponse, HealthResponse } from "../types";

const BASE_URL = "http://localhost:8000";

class ApiError extends Error {}

async function fetchJSON<T>(path: string, init?: RequestInit): Promise<T> {
  const resp = await fetch(`${BASE_URL}${path}`, {
    headers: { "Content-Type": "application/json" },
    ...init,
  });
  if (!resp.ok) {
    const detail = await resp.text();
    throw new ApiError(`${resp.status}: ${detail}`);
  }
  return (await resp.json()) as T;
}

export const api = {
  getHealth: () => fetchJSON<HealthResponse>("/api/health"),
  sendMessage: (message: string) =>
    fetchJSON<ChatResponse>("/api/chat", {
      method: "POST",
      body: JSON.stringify({ message }),
    }),
};
