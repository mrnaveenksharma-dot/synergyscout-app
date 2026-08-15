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
    # True when the job says it is running but its heartbeat has gone quiet, i.e.
    # the process driving it died. The UI should offer "Run again" rather than
    # keep waiting. Defaults False so the trigger endpoint, which has just started
    # a live run, does not have to state it.
    stalled: bool = False
