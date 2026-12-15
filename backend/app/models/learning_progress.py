import uuid

from sqlalchemy import (
    String, Float, Text, ForeignKey,
    DateTime, func, Uuid, UniqueConstraint
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class LearningProgress(Base):
    __tablename__ = "learning_progress"

    __table_args__ = (
        UniqueConstraint(
            "student_id",
            "subject",
            "topic",
            name="uq_student_subject_topic"
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid, primary_key=True, default=uuid.uuid4
    )

    student_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("student_profiles.id"),
        nullable=False,
        index=True
    )

    subject: Mapped[str] = mapped_column(
        String(150), nullable=False
    )

    topic: Mapped[str] = mapped_column(
        String(250), nullable=False
    )

    status: Mapped[str] = mapped_column(
        String(30), default="not_started"
    )

    mastery_level: Mapped[float] = mapped_column(
        Float, default=0.0
    )

    attempts: Mapped[int] = mapped_column(
        default=0
    )

    average_score: Mapped[float] = mapped_column(
        Float, default=0.0
    )

    strengths: Mapped[list] = mapped_column(
        JSONB, default=list
    )

    improvement_areas: Mapped[list] = mapped_column(
        JSONB, default=list
    )

    learning_notes: Mapped[str | None] = mapped_column(
        Text, nullable=True
    )

    milestones: Mapped[list] = mapped_column(
        JSONB, default=list
    )

    last_activity_at: Mapped[object | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    created_at: Mapped[object] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now()
    )

    updated_at: Mapped[object] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now()
    )\n