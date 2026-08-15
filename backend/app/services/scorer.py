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
import re
from typing import Any

from app.core.config import get_settings
from app.utils.llm import chat_json, embed_texts

logger = logging.getLogger(__name__)
settings = get_settings()


# ---------------------------------------------------------------------------
# Skill matching (D1): word-boundary matches through an alias map
# ---------------------------------------------------------------------------

# Surface forms that mean the same skill. Keyed by the alias, valued by the
# canonical skill; matching accepts *any* form that shares a canonical, so a JD
# asking for "Go" matches a profile saying "Golang", and one asking for
# "PostgreSQL" matches "postgres". Without this, bare substring matching made
# "Go" hit "Django"/"Google"/"algorithm" and "R" hit every profile ever written
# — scores were inflated by an amount that varied per candidate, which scrambles
# the ranking worse than a uniform error would.
SKILL_ALIASES: dict[str, str] = {
    "golang": "go",
    "js": "javascript",
    "node": "javascript",
    "nodejs": "javascript",
    "node.js": "javascript",
    "ts": "typescript",
    "k8s": "kubernetes",
    "postgres": "postgresql",
    "psql": "postgresql",
    "pg": "postgresql",
    "ml": "machine learning",
    "ai": "artificial intelligence",
    "genai": "generative ai",
    "gpt": "large language models",
    "llm": "large language models",
    "llms": "large language models",
    "rag": "retrieval augmented generation",
    "cv": "computer vision",
    "nlp": "natural language processing",
    "tf": "tensorflow",
    "gcp": "google cloud",
    "k8": "kubernetes",
    "ci/cd": "cicd",
    "rest": "rest api",
}


def _canonical_skill(term: str) -> str:
    return SKILL_ALIASES.get(term.lower().strip(), term.lower().strip())


def _skill_surface_forms(term: str) -> list[str]:
    """All the ways this skill can legitimately appear in candidate text.

    The term itself, its canonical form, and every other alias that shares that
    canonical form — so "Go", "Golang" and "go" all match one another.
    """
    canon = _canonical_skill(term)
    forms = {term.lower().strip(), canon}
    forms.update(alias for alias, target in SKILL_ALIASES.items() if target == canon)
    return [f for f in forms if f]


def skill_present(term: str, text_lower: str) -> bool:
    """True when ``term`` (or a known alias) appears in ``text_lower``.

    Single-word forms match only on word boundaries so "go" cannot hit "google";
    multi-word forms ("machine learning") match as a phrase.
    """
    for form in _skill_surface_forms(term):
        if " " in form or "/" in form:
            if form in text_lower:
                return True
        elif re.search(rf"(?<![a-z0-9]){re.escape(form)}(?![a-z0-9])", text_lower):
            return True
    return False


# ---------------------------------------------------------------------------
# Seniority / experience (D4)
# ---------------------------------------------------------------------------

_SENIORITY_RANK: dict[str, int] = {
    "junior": 1,
    "mid": 2,
    "senior": 3,
    "lead": 4,
    "staff": 4,
    "principal": 5,
    "head of": 5,
    "director": 6,
    "vp": 7,
    "cto": 8,
}

_JUNIOR_MARKERS = ("intern", "junior", "graduate", "fresher", "trainee", "student")


def skills_fingerprint(text: str) -> str:
    """A stable hash of the text an embedding was built from.

    Stored next to a cached embedding (the JD skill matrix on the job row) so a
    later run can tell "this is the same text I embedded last time, reuse the
    vector" from "the skills were edited, rebuild it". SHA-256 of the trimmed
    text; the exact algorithm does not matter, only that identical text always
    maps to the same string and different text almost never collides.
    """
    return hashlib.sha256((text or "").strip().encode("utf-8")).hexdigest()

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
    """Keyword-overlap fit score (0-100), alias-aware and group-normalised.

    Two problems the old ``hits / len(all_skills)`` version had:

    * **Substring matching (D1).** ``skill.lower() in text`` let "Go" match
      "Django"/"Google" and "R" match every profile. Now every skill matches
      through :func:`skill_present` — word boundaries for single words, phrase
      match for multi-word skills, and an alias map so "Golang"/"Go" and
      "postgres"/"PostgreSQL" are the same skill.
    * **Non-comparable scale (D2).** Dividing by the raw skill count meant a JD
      with 30 extracted skills made everyone look weak and one with 4 made
      everyone look strong, so "everyone above 70" meant something different per
      job. The score is now the mean of each group's coverage, so it measures
      breadth of coverage across the role's skill categories rather than a count,
      and 70 means the same thing across jobs.
    """
    if not parsed_skills:
        return 50.0
    groups = [terms for terms in parsed_skills.values() if terms]
    if not groups:
        return 50.0
    lower = candidate_text.lower()
    coverages: list[float] = []
    for terms in groups:
        matched = sum(1 for skill in terms if skill_present(skill, lower))
        coverages.append(matched / len(terms))
    raw = (sum(coverages) / len(coverages)) * 100.0
    return round(raw, 1)


def seniority_penalty(
    candidate_text: str,
    *,
    required_seniority: str | None,
    required_years: int | None,
) -> float:
    """A multiplier in (0, 1] that demotes a clear seniority mismatch (D4).

    ``seniority`` and ``years_experience`` were parsed from the JD and then never
    used — a two-year engineer whose profile dodged the negative keywords ranked
    purely on skill words. This is the modest, high-signal half of the fix: when
    the role wants senior-and-above (or several years) and the candidate's own
    profile text carries junior markers ("intern", "fresher", "graduate"), the
    score is scaled down rather than left untouched. Precise tenure from the
    experience dates is deliberately not attempted here — the period strings are
    too noisy to divide a score by without introducing its own errors.
    """
    wants_senior = False
    if required_seniority and _SENIORITY_RANK.get(required_seniority.lower(), 0) >= 3:
        wants_senior = True
    if required_years and required_years >= 4:
        wants_senior = True
    if not wants_senior:
        return 1.0
    lower = candidate_text.lower()
    for marker in _JUNIOR_MARKERS:
        if re.search(rf"(?<![a-z0-9]){re.escape(marker)}(?![a-z0-9])", lower):
            return 0.7
    return 1.0


def build_candidate_text(candidate_obj: dict[str, Any]) -> str:
    """Clean, structured text for scoring/embedding — not raw page chrome (D3/D5).

    ``raw_bio`` is the unmodified profile-page markdown: it carries LinkedIn's
    "People also viewed" sidebar and recommended-job blocks, so a skill in a
    *stranger's* headline counted as a hit for this candidate, and the first
    6-8k characters the summary/embedding saw were often page header rather than
    the Skills and Experience that decide fit. When the structured LinkedIn parse
    is available we build the text from it — name, headline, skills, and each
    role's title/company/description — which is the signal without the chrome.
    Falls back to ``raw_bio`` when there is no structured profile (GitHub-only or
    open-web candidates).
    """
    li = candidate_obj.get("linkedin_profile") or {}
    parts: list[str] = [
        candidate_obj.get("full_name") or "",
        candidate_obj.get("headline") or li.get("headline") or "",
        candidate_obj.get("current_company") or "",
    ]
    if isinstance(li, dict) and (li.get("skills") or li.get("experience")):
        if li.get("about"):
            parts.append(str(li["about"]))
        skills = li.get("skills") or []
        if skills:
            parts.append(" ".join(str(s) for s in skills))
        for role in li.get("experience") or []:
            if not isinstance(role, dict):
                continue
            parts.append(
                " ".join(
                    str(role.get(k) or "")
                    for k in ("role", "company", "description")
                )
            )
        text = " ".join(p for p in parts if p).strip()
        if text:
            return text
    # No structured profile — the raw bio is all there is.
    return " ".join(p for p in [*parts, candidate_obj.get("raw_bio") or ""] if p).strip()


def compute_fit_score_semantic(
    parsed_skills: dict[str, list[str]],
    candidate_text: str,
    jd_embedding: list[float],
    candidate_embedding: list[float],
    *,
    semantic: bool,
    required_seniority: str | None = None,
    required_years: int | None = None,
) -> float:
    """Blend keyword overlap with embedding similarity (0-100).

    ``semantic`` is True only when real (LLM) embeddings were produced; the
    hashing fallback vectors aren't semantic and would only add noise, so they
    are ignored and the pure keyword score is returned. A seniority mismatch
    (D4) scales the final score down whether or not embeddings were available.
    """
    base = compute_fit_score(parsed_skills, candidate_text)
    if semantic and jd_embedding and candidate_embedding:
        cos = cosine_similarity(jd_embedding, candidate_embedding)
        # Cosine sits in [-1, 1] — rescale to 0-100 before blending.
        sim = max(0.0, cos) * 100.0
        base = 0.55 * base + 0.45 * sim
    penalty = seniority_penalty(
        candidate_text,
        required_seniority=required_seniority,
        required_years=required_years,
    )
    return round(base * penalty, 1)


async def generate_summary(raw_bio: str | None, full_name: str) -> str | None:
    """One-sentence AI summary, or a deterministic fallback.

    ``raw_bio`` here is whatever text the caller judged best — the pipeline now
    passes the structured profile text (D5) rather than a prefix of raw page
    markdown, so the model sees skills and roles instead of page header.
    """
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
    results = await build_embeddings_with_flag([text])
    return results[0]


async def build_embeddings_with_flag(texts: list[str]) -> list[tuple[list[float], bool]]:
    """Embed many texts in one call, each tagged semantic-or-fallback.

    The single-text path made one HTTP round trip per candidate — sixty
    candidates in a run meant sixty separate embedding requests, each with its own
    latency and rate-limit exposure, all of which the embedding API is happy to
    take as one batched request. This sends them together and falls back to the
    deterministic hash vector per-text if the API is unavailable or returns a
    short/empty result, so a partial response degrades one candidate rather than
    the whole batch.

    The order of the returned list matches ``texts``.
    """
    if not texts:
        return []
    truncated = [t[:8000] for t in texts]
    if settings.openai_api_key:
        try:
            embeddings = await embed_texts(truncated)
            if embeddings and len(embeddings) == len(truncated):
                out: list[tuple[list[float], bool]] = []
                for original, vec in zip(texts, embeddings):
                    if vec:
                        out.append(
                            (_embedding_from_dimensions(vec, settings.embedding_dim), True)
                        )
                    else:
                        out.append((_fallback_embedding(original), False))
                return out
        except Exception as exc:
            logger.warning("embedding API failed, using fallback: %s", exc)
    return [(_fallback_embedding(t), False) for t in texts]
