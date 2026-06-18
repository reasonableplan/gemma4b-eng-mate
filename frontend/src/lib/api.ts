// Typed API helpers. The type at each call site is the API contract, so a
// backend shape change surfaces as a compile error instead of a runtime one.

import type { ChatTurn, HealthResponse, Mode } from "../types";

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

export interface StreamHandlers {
  onToken: (text: string) => void;
  onDone: () => void;
  onError: (detail: string) => void;
}

// Consume the /api/chat/stream SSE response: a run of `token` deltas then
// `done`. Buffer by the SSE record separator (\n\n) so a network chunk that
// splits a record mid-way is reassembled before parsing. `history` carries the
// prior turns so the conversation has memory.
async function streamChat(
  message: string,
  mode: string,
  history: ChatTurn[],
  handlers: StreamHandlers,
): Promise<void> {
  const resp = await fetch(`${BASE_URL}/api/chat/stream`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ message, mode, history }),
  });
  if (!resp.ok || !resp.body) {
    handlers.onError(`${resp.status}: ${await resp.text()}`);
    return;
  }
  const reader = resp.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  for (;;) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    const records = buffer.split("\n\n");
    buffer = records.pop() ?? "";
    for (const record of records) parseSseRecord(record, handlers);
  }
}

function parseSseRecord(record: string, handlers: StreamHandlers): void {
  let event = "";
  let data = "";
  for (const line of record.split("\n")) {
    if (line.startsWith("event:")) event = line.slice(6).trim();
    else if (line.startsWith("data:")) data += line.slice(5).trim();
  }
  if (!data) return;
  const parsed = JSON.parse(data) as { text?: string; detail?: string };
  if (event === "token") handlers.onToken(parsed.text ?? "");
  else if (event === "done") handlers.onDone();
  else if (event === "error") handlers.onError(parsed.detail ?? "stream error");
}

export const api = {
  getHealth: () => fetchJSON<HealthResponse>("/api/health"),
  getModes: () => fetchJSON<Mode[]>("/api/modes"),
  streamChat,
};
