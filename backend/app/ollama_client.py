"""Thin async client over the local Ollama HTTP API.

Everything goes through one module so the embedding/generation calls share a
single base URL and error-handling path. Ollama is treated as an external
service: a network/transport failure is wrapped in `OllamaError` (a
developer-facing RuntimeError), while the routers translate that into a 503 for
clients — we never return an error inside a 200 body.

    embeddings = await embed_texts(["a sentence"], model="bge-m3", base_url=url)
    reply = await chat(messages, model="gemma3:4b", base_url=url)
"""

import json
import logging
from collections.abc import AsyncIterator

import httpx

logger = logging.getLogger(__name__)

_TIMEOUT = httpx.Timeout(120.0, connect=5.0)


class OllamaError(RuntimeError):
    """Ollama was unreachable or returned an unexpected payload.

    RuntimeError (not HTTPException) because an unreachable model server is an
    operational failure to surface in logs, not a client input error.
    """


async def embed_texts(
    texts: list[str],
    *,
    model: str,
    base_url: str,
) -> list[list[float]]:
    """Return one embedding vector per input string via `POST /api/embed`."""
    if not texts:
        return []
    payload = {"model": model, "input": texts}
    data = await _post_json(f"{base_url}/api/embed", payload)
    embeddings = data.get("embeddings")
    if not isinstance(embeddings, list) or len(embeddings) != len(texts):
        raise OllamaError(f"unexpected embed response shape for model {model!r}")
    return embeddings


async def chat(
    messages: list[dict[str, str]],
    *,
    model: str,
    base_url: str,
    options: dict[str, float] | None = None,
    format: dict | None = None,
) -> str:
    """Return the assistant message content for a non-streaming chat call.

    Pass `format` (a JSON schema) to force the reply to match that schema —
    Ollama constrains decoding so the content is always valid JSON.
    """
    payload: dict = {"model": model, "messages": messages, "stream": False}
    if options:
        payload["options"] = options
    if format:
        payload["format"] = format
    data = await _post_json(f"{base_url}/api/chat", payload)
    content = data.get("message", {}).get("content")
    if not isinstance(content, str):
        raise OllamaError(f"unexpected chat response shape for model {model!r}")
    return content


async def chat_stream(
    messages: list[dict[str, str]],
    *,
    model: str,
    base_url: str,
    options: dict[str, float] | None = None,
) -> AsyncIterator[str]:
    """Yield assistant content deltas from a streaming chat call.

    Ollama streams newline-delimited JSON objects, each carrying a partial
    `message.content`; we surface only the non-empty text deltas.
    """
    payload: dict = {"model": model, "messages": messages, "stream": True}
    if options:
        payload["options"] = options
    async with httpx.AsyncClient(timeout=_TIMEOUT) as client:
        try:
            async with client.stream("POST", f"{base_url}/api/chat", json=payload) as resp:
                resp.raise_for_status()
                async for line in resp.aiter_lines():
                    if not line.strip():
                        continue
                    delta = json.loads(line).get("message", {}).get("content")
                    if delta:
                        yield delta
        except httpx.HTTPError as exc:
            logger.warning("Ollama stream to %s failed: %s", base_url, exc)
            raise OllamaError(f"Ollama stream failed: {exc}") from exc


async def list_models(*, base_url: str) -> list[str]:
    """Return installed model names — used by the health check."""
    async with httpx.AsyncClient(timeout=_TIMEOUT) as client:
        try:
            resp = await client.get(f"{base_url}/api/tags")
            resp.raise_for_status()
        except httpx.HTTPError as exc:
            raise OllamaError(f"cannot reach Ollama at {base_url}: {exc}") from exc
    return [m["name"] for m in resp.json().get("models", [])]


async def _post_json(url: str, payload: dict) -> dict:
    async with httpx.AsyncClient(timeout=_TIMEOUT) as client:
        try:
            resp = await client.post(url, json=payload)
            resp.raise_for_status()
        except httpx.HTTPError as exc:
            logger.warning("Ollama request to %s failed: %s", url, exc)
            raise OllamaError(f"Ollama request failed: {exc}") from exc
    return resp.json()
