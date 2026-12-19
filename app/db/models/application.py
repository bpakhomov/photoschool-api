from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    Date,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Integer,
    SmallInteger,
    String,
    Text,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import AccessSource, ApplicationStatus, AuditMixin, Base
from app.db.models.age_group import AgeGroup
from app.db.models.branch import Branch
from app.db.models.user import User


def format_group_code(
    branch_code: str,
    age_group_code: str,
    target_date: date | datetime,
) -> str:
    return f"{branch_code}.{age_group_code}.{target_date.year % 100:02d}"


class Application(AuditMixin, Base):
    __tablename__ = "applications"
    __table_args__ = (
        CheckConstraint("child_age >= 1 AND child_age <= 99", name="child_age_range"),
        Index(
            "ix_applications_filters",
            "branch_id",
            "age_group_id",
            "trial_date",
            "status",
        ),
        Index("ix_applications_created_at_desc", text("created_at DESC")),
        Index("ix_applications_user_id", "user_id"),
        Index("ix_applications_created_via", "created_via"),
    )

    id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer, "sqlite"),
        primary_key=True,
        autoincrement=True,
    )
    branch_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("branches.id", ondelete="RESTRICT"),
        nullable=False,
    )
    user_id: Mapped[int | None] = mapped_column(
        BigInteger,
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    status: Mapped[ApplicationStatus] = mapped_column(
        Enum(
            ApplicationStatus,
            name="application_status",
            values_callable=lambda enum_cls: [member.value for member in enum_cls],
        ),
        nullable=False,
        default=ApplicationStatus.CONFIRMED,
        server_default=ApplicationStatus.CONFIRMED.value,
    )
    age_group_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey("age_groups.id", ondelete="RESTRICT"),
        nullable=True,
    )
    child_name: Mapped[str] = mapped_column(String(150), nullable=False)
    child_age: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    parent_name: Mapped[str] = mapped_column(String(150), nullable=False)
    parent_phone: Mapped[str] = mapped_column(String(32), nullable=False)
    trial_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    comment: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        default="",
        server_default=text("''"),
    )
    sheet_exported_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    status_changed_by_id: Mapped[int | None] = mapped_column(
        BigInteger,
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    status_changed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    status_changed_via: Mapped[AccessSource | None] = mapped_column(
        Enum(
            AccessSource,
            name="access_source",
            values_callable=lambda enum_cls: [member.value for member in enum_cls],
        ),
        nullable=True,
    )

    branch: Mapped[Branch] = relationship(lazy="joined")
    age_group_ref: Mapped[AgeGroup | None] = relationship(lazy="joined")
    applicant_user: Mapped[User | None] = relationship(
        foreign_keys=[user_id],
        lazy="joined",
    )
    created_by: Mapped[User | None] = relationship(
        foreign_keys="Application.created_by_id",
        lazy="joined",
    )
