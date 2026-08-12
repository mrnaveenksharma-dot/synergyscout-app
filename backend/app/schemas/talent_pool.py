from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.schemas.candidate import CandidateRead


class SkillCardRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    description: str | None = None
    keywords: list[str] = []
    color: str | None = None
    created_at: datetime
    candidate_count: int = 0


class SkillCardCreate(BaseModel):
    name: str
    description: str | None = None
    keywords: list[str] = []
    color: str | None = None


class SkillCardUpdate(BaseModel):
    name: str | None = None
    description: str | None = None
    keywords: list[str] | None = None
    color: str | None = None


class SkillCardList(BaseModel):
    items: list[SkillCardRead]
    total: int


class ReclassifyResponse(BaseModel):
    profiles_processed: int


class SkillCardCandidateList(BaseModel):
    card_id: str
    card_name: str
    items: list[CandidateRead]
    total: int
