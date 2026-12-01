"""Municipal staff and business owner accounts. Visitors never have accounts.

Permissions are defined in code (app/core/permissions.py, Phase 4) and mapped to roles there; the database
only records which roles a user holds. A user may hold several roles (e.g. editor and approver).
"""

from datetime import datetime
from typing import Literal

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Column,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    String,
    Table,
    UniqueConstraint,
    Uuid,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin

AccountKind = Literal["staff", "owner"]

user_roles = Table(
    "user_roles",
    Base.metadata,
    Column("user_id", Uuid(), primary_key=True),
    Column("role_id", ForeignKey("roles.id", ondelete="CASCADE"), primary_key=True, index=True),
    Column("account_kind", String(10), nullable=False, server_default="staff"),
    CheckConstraint("account_kind = 'staff'", name="staff_only"),
    ForeignKeyConstraint(["user_id", "account_kind"], ["users.id", "users.account_kind"], ondelete="CASCADE"),
)


class Role(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "roles"

    code: Mapped[str] = mapped_column(String(50), unique=True, nullable=False)  # admin | editor | approver
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    description: Mapped[str | None] = mapped_column(String(500))


class User(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint("account_kind IN ('staff', 'owner')", name="account_kind"),
        UniqueConstraint("id", "account_kind"),
    )

    email: Mapped[str] = mapped_column(String(254), nullable=False)
    account_kind: Mapped[AccountKind] = mapped_column(
        String(10), nullable=False, default="staff", server_default="staff"
    )
    email_verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    phone: Mapped[str | None] = mapped_column(String(40))
    full_name: Mapped[str] = mapped_column(String(200), nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, server_default="true")
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Set when an administrator chooses the password (new account, reset): the user must change it first.
    must_change_password: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, server_default="true")
    password_changed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    roles: Mapped[list[Role]] = relationship(secondary=user_roles, lazy="selectin")

    @property
    def role_codes(self) -> set[str]:
        return {role.code for role in self.roles}


# Case-insensitive uniqueness: "Ana@x.org" and "ana@x.org" are the same account.
Index("uq_users_email_lower", func.lower(User.email), unique=True)
