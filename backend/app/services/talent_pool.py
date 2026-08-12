"""Talent Pool: auto-classify candidate profiles into skill cards.

Every profile that lands in the pool is matched against the known skill cards
(e.g. "AI / Machine Learning", "Application Security"). Any card whose keywords
appear in the profile's text gets linked — a candidate can live in several
cards at once, which is exactly the "folder of cards" behaviour requested.

Classification runs automatically when a candidate is profiled (see
pipeline._profile_candidates) and can be re-run over the whole pool via
POST /talent-pool/reclassify.
"""

import logging
import re
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import CandidateProfile, SkillCard, candidate_cards

logger = logging.getLogger(__name__)

# Default cards seeded on first access. Keywords are lowercased and matched
# against headline + raw bio + LinkedIn skills + company.
DEFAULT_CARDS: list[dict[str, Any]] = [
    {
        "name": "AI / Machine Learning",
        "description": "LLMs, ML, NLP, computer vision and generative AI work.",
        "keywords": [
            "machine learning", "ml", "ai", "artificial intelligence", "nlp",
            "deep learning", "tensorflow", "pytorch", "llm", "large language model",
            "generative ai", "genai", "gpt", "langchain", "rag", "computer vision",
            "opencv", "yolo", "huggingface", "scikit-learn", "transformers",
            "stablediffusion", "diffusion", "embeddings", "prompt engineering",
            "data science", "pandas", "numpy",
        ],
        "color": "purple",
    },
    {
        "name": "Application Security",
        "description": "AppSec, pentesting, SAST/DAST, threat modeling, DevSecOps.",
        "keywords": [
            "application security", "appsec", "penetration testing", "pentest",
            "ethical hacking", "sast", "dast", "sca", "threat modeling",
            "secure sdlc", "owasp", "snyk", "sonarqube", "burp suite",
            "metasploit", "vulnerability management", "incident response",
            "cissp", "oscp", "ceh", "zero trust", "iam", "oauth", "jwt",
            "encryption", "tls", "devsecops", "cloud security", "security testing",
            "red team", "bug bounty",
        ],
        "color": "red",
    },
    {
        "name": "Backend Engineering",
        "description": "APIs, microservices, databases, distributed systems.",
        "keywords": [
            "backend", "back end", "api", "microservices", "rest", "graphql",
            "postgresql", "postgres", "mysql", "sql", "redis", "kafka",
            "distributed systems", "fastapi", "django", "flask", "spring boot",
            "node.js", "nodejs", "golang", "go", "rust",
        ],
        "color": "blue",
    },
    {
        "name": "Frontend / UI",
        "description": "React, Next.js, TypeScript, design systems and UI work.",
        "keywords": [
            "frontend", "front end", "ui", "ux", "react", "next.js", "nextjs",
            "typescript", "javascript", "tailwind", "css", "html", "figma",
            "design system", "vue", "angular",
        ],
        "color": "emerald",
    },
    {
        "name": "Cloud & Infrastructure",
        "description": "AWS, GCP, Azure, Kubernetes, Terraform and platform work.",
        "keywords": [
            "aws", "gcp", "google cloud", "azure", "docker", "kubernetes", "k8s",
            "terraform", "infrastructure", "cloud", "serverless", "eks", "ecs",
            "s3", "lambda", "iam",
        ],
        "color": "amber",
    },
    {
        "name": "DevOps / SRE",
        "description": "CI/CD, observability, site reliability and platform engineering.",
        "keywords": [
            "ci/cd", "ci cd", "devops", "jenkins", "gitlab", "monitoring",
            "observability", "sre", "site reliability", "github actions",
            "grafana", "prometheus", "datadog",
        ],
        "color": "orange",
    },
    {
        "name": "Mobile",
        "description": "iOS, Android, React Native, Flutter and cross-platform apps.",
        "keywords": [
            "ios", "android", "swift", "kotlin", "react native", "flutter",
            "mobile", "objective-c", "uikit", "jetpack compose",
        ],
        "color": "sky",
    },
    {
        "name": "Data Engineering",
        "description": "Pipelines, warehouses, Spark, Kafka and analytics infra.",
        "keywords": [
            "data engineer", "data engineering", "spark", "airflow", "snowflake",
            "bigquery", "databricks", "etl", "data pipeline", "data warehouse",
            "dbt", "redshift", "hadoop", "clickhouse",
        ],
        "color": "teal",
    },
    {
        "name": "Engineering Leadership",
        "description": "Lead, staff, principal, manager and director roles.",
        "keywords": [
            "lead engineer", "staff engineer", "principal engineer",
            "engineering manager", "head of engineering", "director of engineering",
            "vp engineering", "cto", "team lead", "tech lead", "architect",
        ],
        "color": "slate",
    },
]

# Terms that would match almost any technical profile — excluded so cards stay
# meaningful instead of absorbing everyone.
_NOISE_TERMS = {
    "engineer", "developer", "engineering", "software", "coding", "programming",
    "technologies", "experience", "responsible",
}


def _candidate_text(candidate: CandidateProfile) -> str:
    """Concatenate the searchable text of a candidate, lowercased."""
    parts = [
        candidate.headline or "",
        candidate.raw_bio or "",
        candidate.current_company or "",
    ]
    raw_data = candidate.raw_data or {}
    linkedin = raw_data.get("linkedin_profile")
    if isinstance(linkedin, dict):
        parts.append(" ".join(linkedin.get("skills", []) or []))
    return " ".join(parts).lower()


def _matches_keyword(text: str, keyword: str) -> bool:
    """Word-ish substring match: multi-word keywords match as a phrase, single
    words match only as whole words (so "go" doesn't hit "google")."""
    kw = keyword.lower().strip()
    if " " in kw:
        return kw in text
    return bool(re.search(rf"(?<![a-z0-9]){re.escape(kw)}(?![a-z0-9])", text))


def classify_candidate(candidate: CandidateProfile, cards: list[SkillCard]) -> list[SkillCard]:
    """Return the cards whose keywords match this candidate's text."""
    text = _candidate_text(candidate)
    if not text:
        return []
    matched: list[SkillCard] = []
    for card in cards:
        keywords = [k for k in (card.keywords or []) if k.lower() not in _NOISE_TERMS]
        if any(_matches_keyword(text, k) for k in keywords):
            matched.append(card)
    return matched


async def ensure_default_cards(session: AsyncSession) -> list[SkillCard]:
    """Create the default card set on first access if none exist."""
    rows = (await session.execute(select(SkillCard))).scalars().all()
    if rows:
        return rows
    for spec in DEFAULT_CARDS:
        session.add(
            SkillCard(
                name=spec["name"],
                description=spec["description"],
                keywords=spec["keywords"],
                color=spec["color"],
            )
        )
    await session.commit()
    return (await session.execute(select(SkillCard))).scalars().all()


async def classify_profile(session: AsyncSession, profile: CandidateProfile) -> None:
    """Link a single profile to every matching card (idempotent)."""
    cards = await ensure_default_cards(session)
    matched = classify_candidate(profile, cards)
    if not matched:
        return
    existing_ids = set(
        (
            await session.execute(
                select(candidate_cards.c.skill_card_id).where(
                    candidate_cards.c.candidate_id == profile.id
                )
            )
        )
        .scalars()
        .all()
    )
    for card in matched:
        if card.id not in existing_ids:
            await session.execute(
                candidate_cards.insert().values(
                    candidate_id=profile.id, skill_card_id=card.id
                )
            )
    await session.flush()


async def reclassify_pool(session: AsyncSession) -> int:
    """Re-run classification across every profile in the pool.

    Replaces each profile's card set with a fresh classification, so edits to
    card keywords (or new default cards) propagate to existing profiles.
    Returns the number of profiles processed.
    """
    profiles = (await session.execute(select(CandidateProfile))).scalars().all()
    cards = await ensure_default_cards(session)
    for profile in profiles:
        await session.execute(
            candidate_cards.delete().where(
                candidate_cards.c.candidate_id == profile.id
            )
        )
        matched = classify_candidate(profile, cards)
        for card in matched:
            await session.execute(
                candidate_cards.insert().values(
                    candidate_id=profile.id, skill_card_id=card.id
                )
            )
    await session.flush()
    return len(profiles)
