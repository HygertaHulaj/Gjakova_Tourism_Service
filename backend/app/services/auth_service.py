"""Staff authentication: login, session validation, logout, password changes (ADR-28)."""

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy import delete, func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.errors import BusinessRuleError, UnauthorizedError
from app.core.security import BCRYPT_MAX_BYTES, hash_password, new_token, token_hash, verify_password
from app.models import StaffSession, User
from app.models.user import AccountKind
from app.services.audit import record_audit

INVALID_CREDENTIALS = "Invalid email or password."
# last_seen_at is written at most this often, so ordinary requests don't all cause a database write.
TOUCH_INTERVAL = timedelta(seconds=60)
# Ended sessions are kept this long (for support questions), then deleted.
SESSION_RETENTION = timedelta(days=7)


def utcnow() -> datetime:
    return datetime.now(UTC)


def normalize_email(email: str) -> str:
    return email.strip().lower()


def validate_new_password(password: str, settings: Settings, *, email: str | None = None) -> None:
    problems: list[str] = []
    if len(password) < settings.password_min_length:
        problems.append(f"Use at least {settings.password_min_length} characters.")
    if len(password.encode("utf-8")) > BCRYPT_MAX_BYTES:
        problems.append(f"Use at most {BCRYPT_MAX_BYTES} bytes.")
    if password.strip() != password:
        problems.append("Do not start or end with spaces.")
    if email and normalize_email(email).split("@")[0] in password.lower():
        problems.append("Do not include your email address.")
    if len(set(password)) < 4:
        problems.append("Use more varied characters.")
    if problems:
        raise BusinessRuleError("The password does not meet the requirements.", code="weak_password", details=problems)


async def find_account(db: AsyncSession, email: str, *, kind: AccountKind | None = None) -> User | None:
    query = select(User).where(func.lower(User.email) == normalize_email(email))
    if kind is not None:
        query = query.where(User.account_kind == kind)
    return await db.scalar(query)


@dataclass(frozen=True)
class NewSession:
    session: StaffSession
    token: str  # goes into the httpOnly cookie, never stored
    csrf_token: str  # returned to the frontend, never stored


class AuthService:
    def __init__(self, db: AsyncSession, settings: Settings) -> None:
        self.db = db
        self.settings = settings

    async def find_user(self, email: str) -> User | None:
        return await find_account(self.db, email, kind="staff")

    async def login(self, email: str, password: str, *, user_agent: str | None) -> NewSession:
        user = await self.find_user(email)
        # Always run bcrypt (a dummy hash for unknown emails) so timing does not reveal which accounts exist.
        password_ok = verify_password(password, user.password_hash if user else None)
        if user is None or not password_ok or not user.is_active:
            reason = "unknown_email" if user is None else ("inactive" if not user.is_active else "wrong_password")
            record_audit(
                self.db,
                action="auth.login_failed",
                entity_type="user",
                entity_id=user.id if user else None,
                user_id=user.id if user else None,
                details={"reason": reason},
            )
            await self.db.commit()
            raise UnauthorizedError(INVALID_CREDENTIALS, code="invalid_credentials")

        now = utcnow()
        new = self._new_session(user, now, user_agent)
        user.last_login_at = now
        record_audit(self.db, action="auth.login", entity_type="user", entity_id=user.id, user_id=user.id)
        await self._purge_ended_sessions(now)
        await self.db.commit()
        return new

    def _new_session(self, user: User, now: datetime, user_agent: str | None) -> NewSession:
        token, csrf = new_token(), new_token()
        session = StaffSession(
            user=user,
            token_hash=token_hash(token),
            csrf_hash=token_hash(csrf),
            created_at=now,
            last_seen_at=now,
            expires_at=now + timedelta(hours=self.settings.session_absolute_hours),
            user_agent=(user_agent or "")[:200] or None,
        )
        self.db.add(session)
        return NewSession(session, token, csrf)

    def idle_deadline(self, session: StaffSession) -> datetime:
        return session.last_seen_at + timedelta(minutes=self.settings.session_idle_minutes)

    def effective_expiry(self, session: StaffSession) -> datetime:
        """When the session ends if the user stays active: the earlier of the idle and absolute limits."""
        return min(session.expires_at, utcnow() + timedelta(minutes=self.settings.session_idle_minutes))

    async def authenticate(self, token: str) -> StaffSession | None:
        """The live session for a cookie token, or None (unknown, revoked, expired, idle, or user inactive)."""
        session = await self.db.scalar(select(StaffSession).where(StaffSession.token_hash == token_hash(token)))
        now = utcnow()
        if (
            session is None
            or session.revoked_at is not None
            or session.expires_at <= now
            or self.idle_deadline(session) <= now
            or session.user.account_kind != "staff"
            or not session.user.is_active
        ):
            return None
        if now - session.last_seen_at >= TOUCH_INTERVAL:
            session.last_seen_at = now
            await self.db.commit()
        return session

    async def logout(self, session: StaffSession) -> None:
        session.revoked_at = utcnow()
        record_audit(
            self.db, action="auth.logout", entity_type="user", entity_id=session.user_id, user_id=session.user_id
        )
        await self.db.commit()

    async def change_password(self, session: StaffSession, current: str, new: str) -> None:
        user = session.user
        if not verify_password(current, user.password_hash):
            raise BusinessRuleError("The current password is not correct.", code="wrong_current_password")
        if current == new:
            raise BusinessRuleError("Choose a password different from the current one.", code="password_unchanged")
        validate_new_password(new, self.settings, email=user.email)
        self.set_password(user, new, temporary=False)
        await self.revoke_sessions(user, keep=session)
        record_audit(self.db, action="auth.password_change", entity_type="user", entity_id=user.id, user_id=user.id)
        await self.db.commit()

    def set_password(self, user: User, password: str, *, temporary: bool) -> None:
        user.password_hash = hash_password(password, rounds=self.settings.bcrypt_rounds)
        user.must_change_password = temporary
        user.password_changed_at = utcnow()

    async def revoke_sessions(self, user: User, *, keep: StaffSession | None = None) -> None:
        query = update(StaffSession).where(StaffSession.user_id == user.id, StaffSession.revoked_at.is_(None))
        if keep is not None:
            query = query.where(StaffSession.id != keep.id)
        await self.db.execute(query.values(revoked_at=utcnow()))

    async def _purge_ended_sessions(self, now: datetime) -> None:
        cutoff = now - SESSION_RETENTION
        await self.db.execute(
            delete(StaffSession).where(or_(StaffSession.expires_at < cutoff, StaffSession.revoked_at < cutoff))
        )
