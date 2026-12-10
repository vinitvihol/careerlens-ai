from datetime import datetime
from typing import TYPE_CHECKING, Any
import uuid

from sqlalchemy import DateTime, String, Text, UniqueConstraint, text
from sqlalchemy.dialects.postgresql import JSONB, UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin

if TYPE_CHECKING:
    from app.models.application import Application


class Job(TimestampMixin, Base):
    """Job opportunity record for matching and application tracking."""

    __tablename__ = "jobs"
    __table_args__ = (
        UniqueConstraint(
            "source_name",
            "external_id",
            name="uq_jobs_source_name_external_id",
        ),
        UniqueConstraint(
            "dedup_key",
            name="uq_jobs_dedup_key",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        PGUUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    title: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        index=True,
    )
    company: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        index=True,
    )
    location: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
        index=True,
    )
    description: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )
    required_skills: Mapped[list[str]] = mapped_column(
        JSONB,
        nullable=False,
        default=list,
        server_default=text("'[]'::jsonb"),
    )
    source_url: Mapped[str | None] = mapped_column(
        String(1024),
        nullable=True,
        index=True,
    )
    source_name: Mapped[str | None] = mapped_column(
        String(120),
        nullable=True,
        index=True,
    )
    external_id: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
    )
    dedup_key: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
    )
    employment_type: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
        index=True,
    )
    experience_level: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
        index=True,
    )
    posted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        index=True,
    )
    job_metadata: Mapped[dict[str, Any]] = mapped_column(
        JSONB,
        nullable=False,
        default=dict,
        server_default=text("'{}'::jsonb"),
    )

    applications: Mapped[list["Application"]] = relationship(
        back_populates="job",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
