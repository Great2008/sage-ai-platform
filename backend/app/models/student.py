import uuid

from sqlalchemy import (
    String, Text, ForeignKey,
    DateTime, func, Uuid
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class StudentProfile(Base):
    __tablename__ = "student_profiles"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid, primary_key=True, default=uuid.uuid4
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id"),
        unique=True,
        nullable=False,
        index=True
    )

    education_level: Mapped[str] = mapped_column(
        String(50), nullable=False
    )

    academic_stage: Mapped[str] = mapped_column(
        String(100), nullable=False
    )

    country: Mapped[str] = mapped_column(
        String(100), default="Nigeria"
    )

    curriculum: Mapped[str] = mapped_column(
        String(150), default="Nigerian Curriculum"
    )

    subjects: Mapped[list] = mapped_column(
        JSONB, default=list
    )

    learning_goals: Mapped[str | None] = mapped_column(
        Text, nullable=True
    )

    learning_style: Mapped[str | None] = mapped_column(
        String(100), nullable=True
    )

    additional_information: Mapped[dict] = mapped_column(
        JSONB, default=dict
    )

    created_at: Mapped[object] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now()
    )

    updated_at: Mapped[object] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now()
    )

    user = relationship("User")
