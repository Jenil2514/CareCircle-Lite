from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class AssistantAskRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=1000)
    circle_id: int | None = None
    recipient_id: int | None = None
    utc_offset_minutes: int = Field(
        default=0,
        description="Client UTC offset in minutes (e.g. +330 for IST, -300 for EST)",
    )


class AIAssistantLogOut(BaseModel):
    model_config = ConfigDict(from_attributes=True, protected_namespaces=())

    id: int
    circle_id: int | None = None
    recipient_id: int | None = None
    scope: str = "home"
    question: str
    context_sent: str
    answer: str
    latency_ms: int
    model_used: str
    created_at: datetime
