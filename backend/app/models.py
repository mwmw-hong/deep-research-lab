from typing import Any, Literal
from pydantic import BaseModel, Field


BudgetName = Literal["light", "medium", "deep"]
JobState = Literal["queued", "running", "completed", "failed"]


class ClarifyRequest(BaseModel):
    research_request: str = Field(min_length=8)
    number_of_questions: int = Field(default=3, ge=1, le=5)


class ClarifyResponse(BaseModel):
    clarifying_questions: list[str]


class ClarificationAnswer(BaseModel):
    clarifying_question: str
    user_guidance: str


class ResearchRunRequest(BaseModel):
    research_request: str = Field(min_length=8)
    budget: BudgetName = "medium"
    clarifying_questions_and_answers: list[ClarificationAnswer] = Field(default_factory=list)


class ResearchEvent(BaseModel):
    id: int
    stage: str
    status: Literal["pending", "running", "completed", "failed", "skipped"]
    message: str
    payload: dict[str, Any] = Field(default_factory=dict)
    timestamp: str


class JobCreatedResponse(BaseModel):
    job_id: str
    status: JobState


class JobStatusResponse(BaseModel):
    job_id: str
    status: JobState
    events: list[ResearchEvent]
    result: dict[str, Any] | None = None
    error: str | None = None
