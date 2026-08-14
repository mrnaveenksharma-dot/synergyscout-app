import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from pgvector.sqlalchemy import Vector
from sqlalchemy import DateTime, Float, String, Text, func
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
    linkedin_url: Mapped[str | None] = mapped_column(String(500), unique=True)
    github_url: Mapped[str | None] = mapped_column(String(500))
    portfolio_url: Mapped[str | None] = mapped_column(String(500))

    # Raw and Processed Content
    raw_bio: Mapped[str | None] = mapped_column(Text)
    ai_summary: Mapped[str | None] = mapped_column(Text)
    fit_score: Mapped[float] = mapped_column(Float, default=0.0)
    fit_rationale: Mapped[str | None] = mapped_column(Text)

    # Semantic Search Embedding
    embedding = mapped_column(Vector(settings.embedding_dim), nullable=True)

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
