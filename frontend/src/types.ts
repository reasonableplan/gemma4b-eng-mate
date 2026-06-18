// Mirrors backend/app/schemas.py — the types ARE the API contract.

export type Role = "user" | "assistant";

export interface ChatTurn {
  role: Role;
  content: string;
}

export interface Mode {
  id: string;
  label: string;
}

export interface HealthResponse {
  ollama_ok: boolean;
  chat_model: string;
  chat_model_ready: boolean;
}
