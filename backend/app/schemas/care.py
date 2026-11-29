from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

TaskCategory = Literal[
    "medicine", "appointment", "check_in", "meal", "vitals", "other"
]
TaskStatus = Literal["pending", "completed"]


class CareCircleOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    created_at: datetime


class CareRecipientOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    circle_id: int | None = None
    name: str
    relationship_label: str
    notes: str | None = None
    created_at: datetime


class CareRecipientCreate(BaseModel):
    circle_id: int | None = None
    name: str = Field(..., min_length=1, max_length=120)
    relationship_label: str = Field(..., min_length=1, max_length=60)
    notes: str | None = Field(default=None, max_length=1000)


class FamilyMemberOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    role: str
    relation: str
    avatar_color: str
    circle_id: int | None = None
    circles: list[CareCircleOut] = Field(default_factory=list)


class MemberLoginRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    password: str = Field(..., min_length=1, max_length=72)
    relation: str | None = Field(default=None, max_length=80)
    invite_token: str | None = Field(default=None, max_length=120)


class MemberRegisterRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    password: str = Field(..., min_length=6, max_length=72)
    relation: str | None = Field(default=None, max_length=80)
    invite_token: str | None = Field(default=None, max_length=120)


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(..., min_length=1, max_length=72)
    new_password: str = Field(..., min_length=6, max_length=72)


class AuthTokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    member: FamilyMemberOut


class DemoUserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    role: str
    avatar_color: str


class DemoLoginRequest(BaseModel):
    member_id: int
    invite_token: str | None = Field(default=None, max_length=120)


class MemberRelationUpsert(BaseModel):
    recipient_id: int
    relation: str = Field(..., min_length=1, max_length=80)


class MemberRelationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    member_id: int
    recipient_id: int
    relation: str


class CareTaskCreate(BaseModel):
    recipient_id: int = 1
    title: str = Field(..., min_length=1, max_length=200)
    category: TaskCategory = "medicine"
    due_time: datetime
    notes: str | None = Field(default=None, max_length=1000)


class CareTaskUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    category: TaskCategory | None = None
    due_time: datetime | None = None
    notes: str | None = Field(default=None, max_length=1000)


class CareTaskCompleteRequest(BaseModel):
    completed_by_id: int | None = None


class CareTaskOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    recipient_id: int
    title: str
    category: str
    due_time: datetime
    status: str
    completed_by_id: int | None = None
    completed_by: FamilyMemberOut | None = None
    completed_at: datetime | None = None
    notes: str | None = None
    created_at: datetime
    updated_at: datetime


class TaskCompleteResponse(BaseModel):
    task: CareTaskOut
    already_completed: bool = False
    message: str


class TodayCounts(BaseModel):
    overdue: int
    due: int
    done: int
    total: int


class TodayTasksResponse(BaseModel):
    recipient: CareRecipientOut | None = None
    overdue: list[CareTaskOut]
    due: list[CareTaskOut]
    done: list[CareTaskOut]
    counts: TodayCounts
    adherence_percent: int = 100
    generated_at: datetime


class RecipientOverviewOut(BaseModel):
    recipient: CareRecipientOut
    counts: TodayCounts
    adherence_percent: int
    last_completed_task: CareTaskOut | None = None
    next_pending_task: CareTaskOut | None = None


class InviteCreateRequest(BaseModel):
    circle_id: int | None = None
    created_by_id: int | None = None
    recipient_id: int | None = None
    suggested_relation: str | None = Field(default=None, max_length=80)


class InviteOut(BaseModel):
    token: str
    invite_path: str
    circle_id: int | None = None
    circle_name: str | None = None
    created_by_name: str | None = None
    recipient_id: int | None = None
    recipient_name: str | None = None
    suggested_relation: str | None = None
    expires_at: datetime


class InviteValidateOut(BaseModel):
    valid: bool
    token: str
    circle_id: int | None = None
    circle_name: str | None = None
    created_by_name: str | None = None
    recipient: CareRecipientOut | None = None
    suggested_relation: str | None = None
    expires_at: datetime | None = None


class InviteAcceptRequest(BaseModel):
    member_id: int | None = None


class InviteAcceptOut(BaseModel):
    circle: CareCircleOut
    recipient_id: int | None = None


class ActivityDayOut(BaseModel):
    date: str
    label: str
    done: int
    total: int
    status: Literal["complete", "partial", "pending", "empty"]
    is_today: bool = False


class ActivitySummaryOut(BaseModel):
    period: Literal["weekly", "monthly"]
    title: str
    days: list[ActivityDayOut]
    total_done: int
    total_tasks: int
    completed_days: int
