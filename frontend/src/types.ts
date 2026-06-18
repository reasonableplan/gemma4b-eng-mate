// Mirrors backend/app/schemas.py — the types ARE the API contract.

export interface Source {
  text: string;
  source: string;
  score: number;
}

export interface ChatResponse {
  answer: string;
  sources: Source[];
}

export interface HealthResponse {
  ollama_ok: boolean;
  chat_model: string;
  chat_model_ready: boolean;
  embed_model: string;
  embed_model_ready: boolean;
  indexed_chunks: number;
}
