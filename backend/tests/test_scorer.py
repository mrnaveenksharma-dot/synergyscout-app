"""Tests for fit scoring and embeddings (Group D).

Covers the D-group ranking fixes:
- D1 alias-aware, word-boundary skill matching (no "Go" in "Django")
- D2 group-normalised score comparable across jobs
- D3/D5 structured candidate text instead of raw page chrome
- D4 seniority mismatch penalty
"""

from app.services.scorer import (
    build_candidate_text,
    compute_fit_score,
    compute_fit_score_semantic,
    cosine_similarity,
    seniority_penalty,
    skill_present,
)


def _skills() -> dict[str, list[str]]:
    return {
        "backend": ["python", "fastapi", "postgresql"],
        "cloud": ["aws", "docker"],
    }


# --- D1: skill matching -----------------------------------------------------


def test_skill_present_word_boundary_no_substring_hits():
    # "Go" must not match "Django"/"Google"/"algorithm".
    assert not skill_present("go", "expert in django and google algorithms")
    assert skill_present("go", "i write go and rust services")


def test_skill_present_alias_map():
    # "Go" and "Golang" are one skill; "postgres" and "PostgreSQL" are one skill.
    assert skill_present("go", "5 years of golang")
    assert skill_present("golang", "ships go microservices")
    assert skill_present("postgresql", "tuned postgres for years")
    assert skill_present("k8s", "runs kubernetes in prod")


def test_skill_present_multiword_phrase():
    assert skill_present("machine learning", "does machine learning research")
    assert not skill_present("machine learning", "learning to operate machines")


# --- D2: comparable scale ---------------------------------------------------


def test_keyword_score_full_match():
    score = compute_fit_score(
        _skills(),
        "Python developer: I build FastAPI backends on AWS with PostgreSQL and Docker.",
    )
    assert score == 100.0


def test_keyword_score_group_normalised():
    # One full group (backend: all 3), one empty group (cloud: 0) -> mean of
    # 100% and 0% = 50, regardless of how many skills sit in each group.
    score = compute_fit_score(
        _skills(), "Python developer using FastAPI and PostgreSQL."
    )
    assert score == 50.0


def test_keyword_score_empty_skills_defaults():
    assert compute_fit_score({}, "anything") == 50.0


def test_score_is_comparable_across_differently_sized_jds():
    # A JD with many extracted skills should not automatically depress everyone:
    # a candidate covering every group scores 100 whether the groups are large
    # or small. Old count-based scoring made the 30-skill JD score far lower.
    small = {"a": ["python"], "b": ["aws"]}
    large = {
        "a": ["python", "django", "fastapi", "flask", "pydantic"],
        "b": ["aws", "gcp", "azure", "docker", "kubernetes"],
    }
    text = "python django fastapi flask pydantic aws gcp azure docker kubernetes"
    assert compute_fit_score(small, text) == compute_fit_score(large, text) == 100.0


# --- D4: seniority penalty --------------------------------------------------


def test_seniority_penalty_demotes_junior_for_senior_role():
    p = seniority_penalty(
        "Software engineering intern, recent graduate",
        required_seniority="Senior",
        required_years=8,
    )
    assert p < 1.0


def test_seniority_penalty_neutral_when_role_is_not_senior():
    assert seniority_penalty(
        "intern", required_seniority="Junior", required_years=1
    ) == 1.0


def test_seniority_penalty_neutral_for_matching_senior():
    assert seniority_penalty(
        "Principal engineer, 12 years", required_seniority="Senior", required_years=8
    ) == 1.0


def test_semantic_score_applies_seniority_penalty():
    skills = _skills()
    text = "Intern building FastAPI on AWS with PostgreSQL and Docker."
    full = compute_fit_score_semantic(
        skills, text, [], [], semantic=False,
        required_seniority="Senior", required_years=8,
    )
    unpenalised = compute_fit_score_semantic(skills, text, [], [], semantic=False)
    assert full < unpenalised


# --- D3 / D5: structured candidate text -------------------------------------


def test_build_candidate_text_prefers_structured_profile():
    obj = {
        "full_name": "Jane Doe",
        "headline": "ML Engineer",
        "current_company": "Acme",
        "raw_bio": "PEOPLE ALSO VIEWED: Bob — Rust expert. RECOMMENDED JOBS ...",
        "linkedin_profile": {
            "about": "Builds recommendation systems.",
            "skills": ["PyTorch", "NLP"],
            "experience": [
                {"role": "ML Engineer", "company": "Acme", "description": "LLM work"}
            ],
        },
    }
    text = build_candidate_text(obj)
    assert "PyTorch" in text and "LLM work" in text
    # The page chrome from raw_bio must not leak in when structure exists.
    assert "PEOPLE ALSO VIEWED" not in text


def test_build_candidate_text_falls_back_to_raw_bio():
    obj = {
        "full_name": "Bob",
        "headline": "Backend dev",
        "current_company": "",
        "raw_bio": "Ten years of Go and Kubernetes.",
        "linkedin_profile": {},
    }
    text = build_candidate_text(obj)
    assert "Go and Kubernetes" in text


# --- existing semantic-blend behaviour --------------------------------------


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
    score_close = compute_fit_score_semantic(skills, text, jd, close, semantic=True)
    score_far = compute_fit_score_semantic(skills, text, jd, far, semantic=True)
    assert score_close > score_far
