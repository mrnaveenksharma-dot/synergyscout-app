"""Tests for semantic fit scoring in scorer.py."""

from app.services.scorer import (
    compute_fit_score,
    compute_fit_score_semantic,
    cosine_similarity,
)


def _skills() -> dict[str, list[str]]:
    return {
        "backend": ["python", "fastapi", "postgresql"],
        "cloud": ["aws", "docker"],
    }


def test_keyword_score_full_match():
    score = compute_fit_score(
        _skills(), "I build FastAPI backends on AWS with PostgreSQL and Docker."
    )
    assert score == 80.0


def test_keyword_score_partial():
    score = compute_fit_score(_skills(), "I write Java microservices.")
    assert score < 100.0


def test_keyword_score_empty_skills_defaults():
    assert compute_fit_score({}, "anything") == 50.0


def test_cosine_similarity_identical():
    assert cosine_similarity([1.0, 0.0, 0.0], [1.0, 0.0, 0.0]) == 1.0


def test_cosine_similarity_orthogonal():
    assert abs(cosine_similarity([1.0, 0.0], [0.0, 1.0])) < 1e-9


def test_semantic_fallback_ignores_fallback_embeddings():
    score = compute_fit_score_semantic(
        _skills(),
        "I write Java microservices.",
        [0.5, 0.5],
        [0.1, 0.9],
        semantic=False,
    )
    assert score == compute_fit_score(_skills(), "I write Java microservices.")


def test_semantic_blend_ranks_closer_embedding_higher():
    skills = _skills()
    text = "I build FastAPI backends on AWS with PostgreSQL and Docker."
    jd = [1.0, 1.0, 1.0, 1.0]
    close = [0.9, 0.8, 0.9, 0.7]
    far = [-0.5, 0.2, -0.3, 0.1]
    score_close = compute_fit_score_semantic(
        skills, text, jd, close, semantic=True
    )
    score_far = compute_fit_score_semantic(skills, text, jd, far, semantic=True)
    assert score_close > score_far
