"""SkillCard: a categorized "card" in the Talent Pool.

Every candidate profile that enters the pool is automatically classified into
matching skill cards (e.g. "AI / Machine Learning", "Application Security").
A profile can belong to many cards; a card holds many profiles.
"""

import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import Column, DateTime, ForeignKey, String, Table, Text, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base

if TYPE_CHECKING:
    # For the relationship annotation only — SQLAlchemy resolves the name from
    # its own registry at runtime, and a real import would be circular.
    from app.models.candidate_profile import CandidateProfile

# Many-to-many link between candidates and skill cards.
candidate_cards = Table(
    "candidate_cards",
    Base.metadata,
    Column(
        "candidate_id",
        ForeignKey("candidate_profiles.id", ondelete="CASCADE"),
        primary_key=True,
    ),
    Column(
        "skill_card_id",
        ForeignKey("skill_cards.id", ondelete="CASCADE"),
        primary_key=True,
    ),
)


class SkillCard(Base):
    __tablename__ = "skill_cards"

    id: Mapped[str] = mapped_column(
        String, primary_key=True, default=lambda: str(uuid.uuid4())
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    # Keywords that trigger auto-classification (lowercased).
    keywords: Mapped[list] = mapped_column(JSONB, default=list)
    # UI accent: any tailwind color name (brand, blue, emerald, amber, purple…)
    color: Mapped[str | None] = mapped_column(String(40))
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    candidates: Mapped[list["CandidateProfile"]] = relationship(
        secondary=candidate_cards,
        back_populates="skill_cards",
    )
