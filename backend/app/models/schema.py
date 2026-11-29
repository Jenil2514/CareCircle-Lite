from datetime import datetime, timezone

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class CareCircle(Base):
    """A family care circle isolating one family's care recipients and members."""

    __tablename__ = "care_circles"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )


class CareCircleMembership(Base):
    """Associates a family member with a care circle."""

    __tablename__ = "care_circle_memberships"
    __table_args__ = (
        UniqueConstraint("circle_id", "member_id", name="uq_circle_member"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    circle_id: Mapped[int] = mapped_column(
        ForeignKey("care_circles.id", ondelete="CASCADE"), nullable=False, index=True
    )
    member_id: Mapped[int] = mapped_column(
        ForeignKey("family_members.id", ondelete="CASCADE"), nullable=False, index=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )


class CareRecipient(Base):
    """The aging parent or loved one receiving care."""

    __tablename__ = "care_recipients"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    circle_id: Mapped[int | None] = mapped_column(
        ForeignKey("care_circles.id", ondelete="CASCADE"), nullable=True, index=True
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    relationship_label: Mapped[str] = mapped_column(
        String(60), nullable=False, default="Mum"
    )
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )

    tasks: Mapped[list["CareTask"]] = relationship(
        "CareTask", back_populates="recipient", cascade="all, delete-orphan"
    )


class FamilyMember(Base):
    """A family member or caregiver participating in care coordination."""

    __tablename__ = "family_members"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    role: Mapped[str] = mapped_column(String(80), nullable=False, default="Caregiver")
    avatar_color: Mapped[str] = mapped_column(
        String(32), nullable=False, default="#2563EB"
    )
    password_hash: Mapped[str | None] = mapped_column(String(255), nullable=True)
    is_demo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )

    completed_tasks: Mapped[list["CareTask"]] = relationship(
        "CareTask", back_populates="completed_by"
    )

    @property
    def relation(self) -> str:
        """Alias exposing the member's relation to the care recipient."""
        return self.role


class CareTask(Base):
    """A scheduled care task (medicine, appointment, check-in call, meal, etc.)."""

    __tablename__ = "care_tasks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    recipient_id: Mapped[int] = mapped_column(
        ForeignKey("care_recipients.id", ondelete="CASCADE"), nullable=False, index=True
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    category: Mapped[str] = mapped_column(
        String(40), nullable=False, default="medicine"
    )
    due_time: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, index=True
    )
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="pending", index=True
    )
    completed_by_id: Mapped[int | None] = mapped_column(
        ForeignKey("family_members.id", ondelete="SET NULL"), nullable=True
    )
    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )

    recipient: Mapped[CareRecipient] = relationship(
        "CareRecipient", back_populates="tasks"
    )
    completed_by: Mapped[FamilyMember | None] = relationship(
        "FamilyMember", back_populates="completed_tasks"
    )


class AIAssistantLog(Base):
    """Audit log of every AI assistant query, context sent, response, and latency."""

    __tablename__ = "ai_assistant_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    circle_id: Mapped[int | None] = mapped_column(
        ForeignKey("care_circles.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    recipient_id: Mapped[int | None] = mapped_column(
        ForeignKey("care_recipients.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    scope: Mapped[str] = mapped_column(
        String(20), nullable=False, default="home"
    )
    question: Mapped[str] = mapped_column(Text, nullable=False)
    context_sent: Mapped[str] = mapped_column(Text, nullable=False)
    answer: Mapped[str] = mapped_column(Text, nullable=False)
    latency_ms: Mapped[int] = mapped_column(Integer, nullable=False)
    model_used: Mapped[str] = mapped_column(
        String(80), nullable=False, default="context-synthesizer"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False, index=True
    )


class InviteLink(Base):
    """Shareable invite token for bringing a family member into the care circle."""

    __tablename__ = "invite_links"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    token: Mapped[str] = mapped_column(
        String(64), unique=True, nullable=False, index=True
    )
    circle_id: Mapped[int | None] = mapped_column(
        ForeignKey("care_circles.id", ondelete="CASCADE"), nullable=True, index=True
    )
    created_by_id: Mapped[int | None] = mapped_column(
        ForeignKey("family_members.id", ondelete="SET NULL"), nullable=True
    )
    recipient_id: Mapped[int | None] = mapped_column(
        ForeignKey("care_recipients.id", ondelete="SET NULL"), nullable=True
    )
    suggested_relation: Mapped[str | None] = mapped_column(
        String(80), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
    expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )

    created_by: Mapped[FamilyMember | None] = relationship("FamilyMember")
    recipient: Mapped[CareRecipient | None] = relationship("CareRecipient")


class MemberRecipientRelation(Base):
    """Per-profile relation between a family caregiver and a care recipient."""

    __tablename__ = "member_recipient_relations"
    __table_args__ = (
        UniqueConstraint("member_id", "recipient_id", name="uq_member_recipient"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    member_id: Mapped[int] = mapped_column(
        ForeignKey("family_members.id", ondelete="CASCADE"), nullable=False, index=True
    )
    recipient_id: Mapped[int] = mapped_column(
        ForeignKey("care_recipients.id", ondelete="CASCADE"), nullable=False, index=True
    )
    relation: Mapped[str] = mapped_column(String(80), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
