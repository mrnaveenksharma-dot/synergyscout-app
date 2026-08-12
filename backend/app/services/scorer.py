"""Step 5/6 support: candidate scoring and semantic embeddings.

- fit_score: keyword-overlap score (0-100) between the JD search matrix and the
  candidate's normalized text, optionally informed by LLM summary.
- ai_summary: one-sentence LLM summary of the candidate (the "3D" first pane).
- embedding: vector for pgvector similarity search, with a deterministic
  hashing fallback when no embedding API is configured.
"""

import hashlib
import logging
import math

from app.core.config import get_settings
from app.utils.llm import chat_json, embed_texts

logger = logging.getLogger(__name__)
settings = get_settings()

_SUMMARY_PROMPT = """You are a recruiter's copilot. Summarize this candidate in exactly one
sentence (max 30 words), covering who they are, their seniority, and key stack.
Return JSON: {"summary": "..."}"""


def _embedding_from_dimensions(vec: list[float], dim: int) -> list[float]:
    """Pad/truncate to the configured dimension."""
    if len(vec) == dim:
        return vec
    if len(vec) > dim:
        return vec[:dim]
    return vec + [0.0] * (dim - len(vec))


def _fallback_embedding(text: str) -> list[float]:
    """Deterministic hashing-based embedding for offline dev mode."""
    dim = settings.embedding_fallback_dim
    vec = [0.0] * dim
    tokens = text.lower().split()
    for token in tokens:
        h = int(hashlib.md5(token.encode("utf-8")).hexdigest(), 16)
        idx = h % dim
        vec[idx] += 1.0
    norm = math.sqrt(sum(v * v for v in vec)) or 1.0
    vec = [v / norm for v in vec]
    return _embedding_from_dimensions(vec, settings.embedding_dim)


def cosine_similarity(a: list[float], b: list[float]) -> float:
    """Cosine similarity in [-1, 1]; 0 when either vector is empty."""
    if not a or not b:
        return 0.0
    n = min(len(a), len(b))
    if n == 0:
        return 0.0
    dot = sum(a[i] * b[i] for i in range(n))
    na = math.sqrt(sum(x * x for x in a[:n])) or 1.0
    nb = math.sqrt(sum(x * x for x in b[:n])) or 1.0
    return dot / (na * nb)


def compute_fit_score(parsed_skills: dict[str, list[str]], candidate_text: str) -> float:
    """Keyword-overlap fit score (0-100)."""
    if not parsed_skills:
        return 50.0
    all_skills = [s for group in parsed_skills.values() for s in group]
    if not all_skills:
        return 50.0
    lower = candidate_text.lower()
    hits = sum(1 for skill in all_skills if skill.lower() in lower)
    raw = (hits / len(all_skills)) * 100.0
    return round(raw, 1)


def compute_fit_score_semantic(
    parsed_skills: dict[str, list[str]],
    candidate_text: str,
    jd_embedding: list[float],
    candidate_embedding: list[float],
    *,
    semantic: bool,
) -> float:
    """Blend keyword overlap with embedding similarity (0-100).

    ``semantic`` is True only when real (LLM) embeddings were produced; the
    hashing fallback vectors aren't semantic and would only add noise, so they
    are ignored and the pure keyword score is returned.
    """
    base = compute_fit_score(parsed_skills, candidate_text)
    if not semantic or not jd_embedding or not candidate_embedding:
        return base
    cos = cosine_similarity(jd_embedding, candidate_embedding)
    # Cosine sits in [-1, 1] — rescale to 0-100 before blending.
    sim = max(0.0, cos) * 100.0
    blended = 0.55 * base + 0.45 * sim
    return round(blended, 1)


async def generate_summary(raw_bio: str | None, full_name: str) -> str | None:
    """One-sentence AI summary, or a deterministic fallback."""
    if not raw_bio:
        return None
    result = await chat_json(_SUMMARY_PROMPT, f"Candidate: {full_name}\n\n{raw_bio[:6000]}")
    if result and result.get("summary"):
        return str(result["summary"])
    words = raw_bio.split()
    return " ".join(words[:18]) + ("…" if len(words) > 18 else "")


async def build_embedding(text: str) -> list[float]:
    """Return an embedding for pgvector. Falls back to hashing offline."""
    vec, _ = await build_embedding_with_flag(text)
    return vec


async def build_embedding_with_flag(text: str) -> tuple[list[float], bool]:
    """Like :func:`build_embedding`, but also reports whether the vector is
    truly semantic (LLM embedding API) or the deterministic hash fallback.

    ``(vec, True)`` for a real embedding; ``(fallback_vec, False)`` otherwise.
    """
    if settings.openai_api_key:
        try:
            embeddings = await embed_texts([text[:8000]])
            if embeddings and embeddings[0]:
                return (
                    _embedding_from_dimensions(embeddings[0], settings.embedding_dim),
                    True,
                )
        except Exception as exc:
            logger.warning("embedding API failed, using fallback: %s", exc)
    return _fallback_embedding(text), False
