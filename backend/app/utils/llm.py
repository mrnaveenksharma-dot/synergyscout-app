"""Thin wrappers around the OpenAI client.

Every call degrades gracefully: if no LLM endpoint is configured the
application still runs using deterministic keyword-based fallbacks.

The endpoint is configurable via OPENAI_BASE_URL so any OpenAI-compatible
server can be used in place of api.openai.com — a local gateway (OmniRouter,
LiteLLM, Ollama, LM Studio) or a hosted provider (Groq, SambaNova, Together,
OpenRouter, …). When OPENAI_BASE_URL is unset it defaults to api.openai.com.
"""

import json
import logging
from typing import Any

from openai import AsyncOpenAI

from app.core.config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()

DEFAULT_BASE_URL = "https://api.openai.com/v1"
DEFAULT_CHAT_MODEL = "gpt-4o-mini"

_client: AsyncOpenAI | None = None
_client_signature: tuple[str, str] | None = None  # (base_url, api_key) it was built with


def _base_url() -> str:
    return (settings.openai_base_url or "").strip() or DEFAULT_BASE_URL


def _chat_model(model: str | None) -> str:
    return model or (settings.openai_chat_model or "").strip() or DEFAULT_CHAT_MODEL


def _get_client() -> AsyncOpenAI | None:
    global _client, _client_signature
    api_key = (settings.openai_api_key or "").strip()
    base_url = _base_url()
    if not api_key and base_url == DEFAULT_BASE_URL:
        return None
    # Rebuild the client if the endpoint or key changed at runtime (Settings UI).
    signature = (base_url, api_key or "local")
    if _client is None or _client_signature != signature:
        _client = AsyncOpenAI(api_key=api_key or "local", base_url=base_url)
        _client_signature = signature
    return _client


async def chat_json(system: str, user: str, *, model: str | None = None) -> dict[str, Any] | None:
    """Call the chat API and parse a JSON object from the response."""
    client = _get_client()
    if client is None:
        logger.info("llm unavailable (no OPENAI_API_KEY / base URL) — returning None")
        return None
    kwargs: dict[str, Any] = {
        "model": _chat_model(model),
        "temperature": 0.2,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
    }
    try:
        resp = await client.chat.completions.create(
            response_format={"type": "json_object"}, **kwargs
        )
        content = resp.choices[0].message.content
        _record_llm_usage(kwargs["model"], resp)
        return json.loads(content) if content else None
    except Exception:
        # Some OpenAI-compatible local servers ignore or reject response_format.
        logger.warning("chat_json with response_format failed; retrying without it")
        try:
            resp = await client.chat.completions.create(**kwargs)
            content = resp.choices[0].message.content
            _record_llm_usage(kwargs["model"], resp)
            return json.loads(content) if content else None
        except Exception:
            logger.exception("chat_json failed")
            return None


def _record_llm_usage(model: str, resp: Any) -> None:
    try:
        from app.services.usage import record_usage

        usage = getattr(resp, "usage", None)
        tokens = 0
        if usage is not None:
            tokens = int(getattr(usage, "total_tokens", 0) or 0)
        record_usage(f"llm:{model}", tokens=tokens)
    except Exception:  # pragma: no cover - usage bookkeeping must never break a call
        logger.debug("could not record LLM usage", exc_info=True)


async def embed_texts(texts: list[str]) -> list[list[float]] | None:
    """Embed a list of texts. Returns None when embeddings are unavailable."""
    if not texts:
        return None
    client = _get_client()
    if client is None:
        return None
    try:
        resp = await client.embeddings.create(
            model=settings.embedding_model,
            input=texts,
        )
        _record_llm_usage(settings.embedding_model, resp)
        return [item.embedding for item in resp.data]
    except Exception:
        logger.exception("embedding call failed")
        return None
