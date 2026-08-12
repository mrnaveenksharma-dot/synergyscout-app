from pydantic import BaseModel, Field


class SemanticSearchQuery(BaseModel):
    query: str = Field(..., min_length=1, max_length=500)
    limit: int = Field(20, ge=1, le=100)
    min_fit_score: float = Field(0.0, ge=0.0, le=100.0)


class SourcingStatus(BaseModel):
    job_id: str
    status: str
    progress: int
    candidates_found: int
    error_message: str | None = None
