"""Tests for the Talent Pool auto-classification service."""

from app.models import CandidateProfile, SkillCard
from app.services import talent_pool


def _card(name: str, keywords: list[str]) -> SkillCard:
    return SkillCard(name=name, keywords=keywords, color="slate")


def test_classify_ai_ml_candidate():
    cards = [
        _card("AI / Machine Learning", ["machine learning", "pytorch", "llm"]),
        _card("Backend Engineering", ["backend", "api", "postgresql"]),
        _card("Application Security", ["sast", "owasp", "appsec"]),
    ]
    candidate = CandidateProfile(
        full_name="Ada Lovelace",
        headline="Senior Machine Learning Engineer",
        raw_bio="Building RAG pipelines with PyTorch, LangChain and vector databases.",
    )
    matched = talent_pool.classify_candidate(candidate, cards)
    names = [c.name for c in matched]
    assert "AI / Machine Learning" in names
    assert "Backend Engineering" not in names


def test_classify_security_candidate():
    cards = [
        _card("AI / Machine Learning", ["machine learning", "pytorch", "llm"]),
        _card("Backend Engineering", ["backend", "api", "postgresql"]),
        _card("Application Security", ["sast", "owasp", "appsec", "threat modeling"]),
    ]
    candidate = CandidateProfile(
        full_name="Grace Hopper",
        headline="Senior Application Security Engineer",
        raw_bio="SAST, DAST, OWASP Top 10 and threat modeling across AWS.",
    )
    matched = talent_pool.classify_candidate(candidate, cards)
    names = [c.name for c in matched]
    assert "Application Security" in names
    assert "AI / Machine Learning" not in names


def test_single_word_keyword_matches_whole_word_only():
    cards = [_card("Go / Systems", ["go", "systems"])]
    candidate = CandidateProfile(
        full_name="Ken Thompson",
        headline="Backend Engineer",
        raw_bio="Writes google cloud services in Python.",
    )
    matched = talent_pool.classify_candidate(candidate, cards)
    assert matched == []


def test_unknown_location_keeps_profile_in_pool():
    candidate = CandidateProfile(
        full_name="Unknown Person",
        headline=None,
        raw_bio="",
    )
    assert talent_pool.classify_candidate(candidate, []) == []
