"""Staff account administration (permission users.manage).

Safety rules:
  * administrators cannot deactivate themselves or remove their own admin role (no self lock-out);
  * the last active administrator can never lose the role or be deactivated;
  * deactivation and password resets end every session of that user immediately.
"""

import uuid
from collections.abc import Sequence

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.errors import BusinessRuleError, ConflictError, NotFoundError
from app.core.permissions import ADMIN
from app.models import AuditLog, Role, User
from app.schemas.admin import AuditLogOut, UserAdminOut, UserCreateIn, UserUpdateIn
from app.schemas.common import Page
from app.services.audit import record_audit
from app.services.auth_service import AuthService, find_account, normalize_email, validate_new_password


def user_out(user: User) -> UserAdminOut:
    return UserAdminOut(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        roles=sorted(user.role_codes),
        is_active=user.is_active,
        must_change_password=user.must_change_password,
        last_login_at=user.last_login_at,
        created_at=user.created_at,
    )


class UserAdminService:
    def __init__(self, db: AsyncSession, settings: Settings, actor: User) -> None:
        self.db = db
        self.settings = settings
        self.actor = actor
        self.auth = AuthService(db, settings)

    async def _roles(self, codes: Sequence[str]) -> list[Role]:
        roles = list((await self.db.scalars(select(Role).where(Role.code.in_(codes)))).all())
        if len(roles) != len(set(codes)):
            raise BusinessRuleError("Unknown role.", code="unknown_role")
        return roles

    async def _get(self, user_id: uuid.UUID) -> User:
        user = await self.db.get(User, user_id)
        if user is None or user.account_kind != "staff":
            raise NotFoundError("Staff account not found.", code="user_not_found")
        return user

    async def _active_admin_count(self) -> int:
        query = (
            select(func.count(func.distinct(User.id)))
            .join(User.roles)
            .where(Role.code == ADMIN, User.is_active.is_(True), User.account_kind == "staff")
        )
        return int(await self.db.scalar(query) or 0)

    async def list(self) -> list[UserAdminOut]:
        users = (
            await self.db.scalars(select(User).where(User.account_kind == "staff").order_by(func.lower(User.full_name)))
        ).all()
        return [user_out(u) for u in users]

    async def create(self, data: UserCreateIn) -> UserAdminOut:
        if await find_account(self.db, data.email):
            raise ConflictError("An account with this email already exists.", code="email_taken")
        validate_new_password(data.temporary_password, self.settings, email=data.email)
        user = User(email=normalize_email(data.email), full_name=data.full_name, roles=await self._roles(data.roles))
        self.auth.set_password(user, data.temporary_password, temporary=True)
        self.db.add(user)
        await self.db.flush()
        record_audit(
            self.db,
            action="user.create",
            entity_type="user",
            entity_id=user.id,
            user_id=self.actor.id,
            details={"roles": sorted(data.roles)},
        )
        await self.db.commit()
        await self.db.refresh(user, attribute_names=["created_at"])
        return user_out(user)

    async def update(self, user_id: uuid.UUID, data: UserUpdateIn) -> UserAdminOut:
        user = await self._get(user_id)
        changes: dict[str, object] = {}
        was_active_admin = user.is_active and ADMIN in user.role_codes

        if data.full_name is not None and data.full_name.strip() != user.full_name:
            user.full_name = data.full_name.strip()
            changes["full_name"] = True
        if data.roles is not None and set(data.roles) != user.role_codes:
            if user.id == self.actor.id and ADMIN in user.role_codes and ADMIN not in data.roles:
                raise BusinessRuleError("You cannot remove your own administrator role.", code="self_lockout")
            changes["roles"] = {"from": sorted(user.role_codes), "to": sorted(data.roles)}
            user.roles = await self._roles(list(data.roles))
        if data.is_active is not None and data.is_active != user.is_active:
            if user.id == self.actor.id and not data.is_active:
                raise BusinessRuleError("You cannot deactivate your own account.", code="self_lockout")
            user.is_active = data.is_active
            changes["is_active"] = data.is_active

        if was_active_admin and not (user.is_active and ADMIN in user.role_codes):
            await self.db.flush()
            if await self._active_admin_count() == 0:
                raise BusinessRuleError("At least one active administrator is required.", code="last_admin")

        if changes:
            if changes.get("is_active") is False:
                await self.auth.revoke_sessions(user)
            record_audit(
                self.db, action="user.update", entity_type="user", entity_id=user.id, user_id=self.actor.id,
                details=changes,
            )  # fmt: skip
            await self.db.commit()
        return user_out(user)

    async def reset_password(self, user_id: uuid.UUID, temporary_password: str) -> None:
        user = await self._get(user_id)
        if user.id == self.actor.id:
            raise BusinessRuleError("Use 'change password' for your own account.", code="use_change_password")
        validate_new_password(temporary_password, self.settings, email=user.email)
        self.auth.set_password(user, temporary_password, temporary=True)
        await self.auth.revoke_sessions(user)
        record_audit(
            self.db, action="user.password_reset", entity_type="user", entity_id=user.id, user_id=self.actor.id
        )
        await self.db.commit()


async def list_audit_logs(
    db: AsyncSession,
    *,
    page: int,
    size: int,
    action: str | None = None,
    entity_type: str | None = None,
    entity_id: uuid.UUID | None = None,
    user_id: uuid.UUID | None = None,
) -> Page[AuditLogOut]:
    query = select(AuditLog, User.email).outerjoin(User, User.id == AuditLog.user_id)
    if action:
        query = query.where(AuditLog.action == action)
    if entity_type:
        query = query.where(AuditLog.entity_type == entity_type)
    if entity_id:
        query = query.where(AuditLog.entity_id == entity_id)
    if user_id:
        query = query.where(AuditLog.user_id == user_id)
    total = int(await db.scalar(select(func.count()).select_from(query.order_by(None).subquery())) or 0)
    rows = await db.execute(
        query.order_by(AuditLog.created_at.desc(), AuditLog.id).offset((page - 1) * size).limit(size)
    )
    items = [
        AuditLogOut(
            id=log.id,
            created_at=log.created_at,
            action=log.action,
            entity_type=log.entity_type,
            entity_id=log.entity_id,
            user_id=log.user_id,
            user_email=email,
            details=log.details,
        )
        for log, email in rows
    ]
    return Page[AuditLogOut].build(items, total, page, size)
