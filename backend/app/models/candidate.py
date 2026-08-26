import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from pgvector.sqlalchemy import Vector
from sqlalchemy import Boolean, DateTime, Float, String, Text, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.config import get_settings
from app.models.base import Base

if TYPE_CHECKING:
    from app.models.contact import ContactInfo
    from app.models.job_candidate import JobCandidate
    from app.models.skill_card import SkillCard

settings = get_settings()


class CandidateProfile(Base):
    __tablename__ = "candidate_profiles"

    id: Mapped[str] = mapped_column(
        String, primary_key=True, default=lambda: str(uuid.uuid4())
    )
    full_name: Mapped[str] = mapped_column(String(255), nullable=False)
    headline: Mapped[str | None] = mapped_column(String(500))
    current_company: Mapped[str | None] = mapped_column(String(255))
    location: Mapped[str | None] = mapped_column(String(255))
    # Indexed but deliberately not unique any more; `dedupe_key` below is the
    # identity constraint. Uniqueness on the raw string was never real — a trailing
    # slash or a `?originalSubdomain=in` produced a second "unique" row for the same
    # person — and once migration 0007 canonicalises the stored values, those
    # historical near-duplicates collapse onto one string and would violate it.
    linkedin_url: Mapped[str | None] = mapped_column(String(500), index=True)
    github_url: Mapped[str | None] = mapped_column(String(500))
    portfolio_url: Mapped[str | None] = mapped_column(String(500))

    # The strongest unique identity we have for this person — "li:<slug>",
    # "gh:<username>" or "em:<address>". See app/core/urls.py. Nullable because a
    # candidate can arrive with none of those, and in that case the row must stay
    # distinct rather than merge with a same-named stranger.
    dedupe_key: Mapped[str | None] = mapped_column(String(255), unique=True, index=True)

    # Raw and Processed Content
    raw_bio: Mapped[str | None] = mapped_column(Text)
    ai_summary: Mapped[str | None] = mapped_column(Text)
    fit_score: Mapped[float] = mapped_column(Float, default=0.0)
    fit_rationale: Mapped[str | None] = mapped_column(Text)
    # A recruiter-ready briefing, JSON-shaped so the drawer can render sections
    # (overview, strengths, skills to verify, suggested screening questions)
    # without parsing prose. Generated JD-aware at profiling time; nullable for
    # candidates profiled before it existed or when no LLM is configured.
    ai_briefing: Mapped[dict | None] = mapped_column(JSONB)

    # Semantic Search Embedding
    embedding = mapped_column(Vector(settings.embedding_dim), nullable=True)
    # True when `embedding` came from the real embedding API, False when it is the
    # deterministic MD5-hash fallback (`scorer._fallback_embedding`) written when
    # no key was configured at profiling time. Both used to land in the same
    # column with no way to tell them apart, so a vector search returned hash
    # vectors as if they were neighbours — noise that reads as a match. Vector
    # queries filter on this; a later run with a key set backfills the real vector.
    embedding_is_semantic: Mapped[bool] = mapped_column(Boolean, default=False)

    # Rich source metadata (JSONB)
    raw_data: Mapped[dict | None] = mapped_column(JSONB, default=dict)

    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    # Reserved for multi-user; see migration 0006.
    owner_id: Mapped[str | None] = mapped_column(String(64), index=True)

    # Relationships
    contacts: Mapped[list["ContactInfo"]] = relationship(
        back_populates="candidate", cascade="all, delete-orphan"
    )
    jobs: Mapped[list["JobCandidate"]] = relationship(
        back_populates="candidate", cascade="all, delete-orphan"
    )
    skill_cards: Mapped[list["SkillCard"]] = relationship(
        secondary="candidate_cards", back_populates="candidates"
    )
