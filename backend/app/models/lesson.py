import uuid

from sqlalchemy import (
    Boolean, CheckConstraint, DateTime, ForeignKey, Index, Integer,
    String, UniqueConstraint, Uuid, func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class Lesson(Base):
    __tablename__ = "lessons"
    __table_args__ = (
        CheckConstraint("content_source IN ('teacher', 'ai')", name="ck_lessons_content_source"),
        CheckConstraint(
            "access_type IN ('free', 'subscription', 'institution')",
            name="ck_lessons_access_type",
        ),
        CheckConstraint(
            "publication_scope IN ('institution', 'platform')",
            name="ck_lessons_publication_scope",
        ),
        CheckConstraint("estimated_minutes BETWEEN 1 AND 600", name="ck_lessons_estimated_minutes"),
        Index("ix_lessons_institution_status", "institution_id", "updated_at"),
        Index("ix_lessons_subject_topic", "subject", "topic"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    owner_user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    institution_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("institutions.id", ondelete="RESTRICT"), nullable=True, index=True
    )
    curriculum: Mapped[str] = mapped_column(String(150), nullable=False)
    education_level: Mapped[str] = mapped_column(String(100), nullable=False)
    subject: Mapped[str] = mapped_column(String(150), nullable=False)
    topic: Mapped[str] = mapped_column(String(200), nullable=False)
    subtopic: Mapped[str | None] = mapped_column(String(200), nullable=True)
    title: Mapped[str] = mapped_column(String(240), nullable=False)
    slug: Mapped[str] = mapped_column(String(260), nullable=False)
    summary: Mapped[str] = mapped_column(String(2000), nullable=False)
    learning_objectives: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    estimated_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=30)
    content_source: Mapped[str] = mapped_column(String(20), nullable=False, default="teacher")
    access_type: Mapped[str] = mapped_column(String(30), nullable=False, default="free")
    publication_scope: Mapped[str] = mapped_column(String(30), nullable=False, default="institution")
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[object] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[object] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)


class LessonVersion(Base):
    __tablename__ = "lesson_versions"
    __table_args__ = (
        UniqueConstraint("lesson_id", "version_number", name="uq_lesson_versions_number"),
        CheckConstraint(
            "status IN ('draft', 'submitted', 'changes_requested', 'approved', 'published', 'rejected', 'archived')",
            name="ck_lesson_versions_status",
        ),
        CheckConstraint(
            "requested_publication_scope IN ('institution', 'platform')",
            name="ck_lesson_versions_publication_scope",
        ),
        Index("ix_lesson_versions_review_queue", "status", "submitted_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    lesson_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("lessons.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    version_number: Mapped[int] = mapped_column(Integer, nullable=False)
    content: Mapped[dict] = mapped_column(JSONB, nullable=False)
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="draft")
    requested_publication_scope: Mapped[str] = mapped_column(String(30), nullable=False, default="institution")
    created_by_user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    submitted_at: Mapped[object | None] = mapped_column(DateTime(timezone=True), nullable=True)
    reviewed_by_user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), nullable=True)
    reviewed_at: Mapped[object | None] = mapped_column(DateTime(timezone=True), nullable=True)
    published_at: Mapped[object | None] = mapped_column(DateTime(timezone=True), nullable=True)
    review_notes: Mapped[str | None] = mapped_column(String(2000), nullable=True)
    created_at: Mapped[object] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class LessonReviewEvent(Base):
    __tablename__ = "lesson_review_events"
    __table_args__ = (
        CheckConstraint("decision IN ('approved', 'rejected', 'changes_requested')", name="ck_lesson_review_events_decision"),
        CheckConstraint("reviewer_role IN ('institution_admin', 'sage_superadmin')", name="ck_lesson_review_events_reviewer_role"),
        Index("ix_lesson_review_events_version_date", "lesson_version_id", "reviewed_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    lesson_version_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("lesson_versions.id", ondelete="RESTRICT"), nullable=False
    )
    reviewer_user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    reviewer_role: Mapped[str] = mapped_column(String(30), nullable=False)
    decision: Mapped[str] = mapped_column(String(30), nullable=False)
    notes: Mapped[str | None] = mapped_column(String(2000), nullable=True)
    reviewed_at: Mapped[object] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class LessonProgress(Base):
    __tablename__ = "lesson_progress"
    __table_args__ = (
        UniqueConstraint("student_id", "lesson_version_id", name="uq_lesson_progress_student_version"),
        CheckConstraint("status IN ('in_progress', 'completed')", name="ck_lesson_progress_status"),
        Index("ix_lesson_progress_student_activity", "student_id", "last_activity_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    student_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("student_profiles.id", ondelete="CASCADE"), nullable=False
    )
    lesson_version_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("lesson_versions.id", ondelete="RESTRICT"), nullable=False
    )
    current_section_key: Mapped[str | None] = mapped_column(String(120), nullable=True)
    completed_sections: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="in_progress")
    started_at: Mapped[object] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    last_activity_at: Mapped[object] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    completed_at: Mapped[object | None] = mapped_column(DateTime(timezone=True), nullable=True)


class LessonAccessGrant(Base):
    __tablename__ = "lesson_access_grants"
    __table_args__ = (
        CheckConstraint("source IN ('subscription', 'manual_grant')", name="ck_lesson_access_grants_source"),
        Index("ix_lesson_access_grants_user_validity", "user_id", "valid_until"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    lesson_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("lessons.id", ondelete="CASCADE"), nullable=False)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    source: Mapped[str] = mapped_column(String(30), nullable=False)
    valid_from: Mapped[object] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    valid_until: Mapped[object | None] = mapped_column(DateTime(timezone=True), nullable=True)
    granted_by_user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), nullable=True)
