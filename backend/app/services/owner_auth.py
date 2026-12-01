"""Owner credentials, sessions and account tokens."""

from dataclasses import dataclass
from datetime import timedelta
from functools import lru_cache

from sqlalchemy import func, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool

from app.core.config import Settings
from app.core.errors import BusinessRuleError, ConflictError, ForbiddenError, UnauthorizedError
from app.core.security import hash_password, new_token, token_hash, verify_password
from app.models import OwnerAccountToken, OwnerSession, User
from app.models.owner_auth import OwnerTokenPurpose
from app.schemas.owner_auth import OwnerRegistrationIn
from app.services.auth_service import (
    INVALID_CREDENTIALS,
    TOUCH_INTERVAL,
    normalize_email,
    utcnow,
    validate_new_password,
)

TOKEN_LIFETIME = {"verify_email": timedelta(hours=24), "reset_password": timedelta(minutes=30)}


@lru_cache(maxsize=12)
def _dummy_hash(rounds: int) -> str:
    return hash_password(new_token(), rounds=rounds)


@dataclass(frozen=True)
class NewOwnerSession:
    session: OwnerSession
    token: str
    csrf_token: str


class OwnerAuthService:
    def __init__(self, db: AsyncSession, settings: Settings) -> None:
        self.db = db
        self.settings = settings

    def _require_onboarding(self) -> None:
        if not self.settings.business_workflow_enabled:
            raise ForbiddenError("Business onboarding is disabled.", code="business_workflow_disabled")

    async def register(self, data: OwnerRegistrationIn) -> User:
        self._require_onboarding()
        validate_new_password(data.password, self.settings, email=data.email)
        password_hash = await run_in_threadpool(hash_password, data.password, rounds=self.settings.bcrypt_rounds)
        query = (
            insert(User)
            .values(
                account_kind="owner",
                email=data.email,
                full_name=data.full_name,
                password_hash=password_hash,
                must_change_password=False,
                password_changed_at=utcnow(),
            )
            .on_conflict_do_nothing(index_elements=[func.lower(User.email)])
            .returning(User)
        )
        user = await self.db.scalar(query)
        if user is None:
            raise ConflictError("An account with this email already exists.", code="email_taken")
        await self.db.commit()
        return user

    async def _locked_owner(self, email: str) -> User | None:
        return await self.db.scalar(
            select(User)
            .where(User.account_kind == "owner", func.lower(User.email) == normalize_email(email))
            .with_for_update(of=User)
            .execution_options(populate_existing=True)
        )

    async def login(self, email: str, password: str) -> NewOwnerSession:
        user = await self._locked_owner(email)
        password_hash = (
            user.password_hash if user else await run_in_threadpool(_dummy_hash, self.settings.bcrypt_rounds)
        )
        password_ok = await run_in_threadpool(verify_password, password, password_hash)
        if user is None or not password_ok or not user.is_active:
            raise UnauthorizedError(INVALID_CREDENTIALS, code="invalid_credentials")
        now = utcnow()
        token, csrf = new_token(), new_token()
        session = OwnerSession(
            user=user,
            token_hash=token_hash(token),
            csrf_hash=token_hash(csrf),
            created_at=now,
            last_seen_at=now,
            expires_at=now + timedelta(hours=self.settings.session_absolute_hours),
        )
        user.last_login_at = now
        self.db.add(session)
        await self.db.commit()
        return NewOwnerSession(session, token, csrf)

    async def authenticate(self, token: str) -> OwnerSession | None:
        session = await self.db.scalar(
            select(OwnerSession)
            .where(OwnerSession.token_hash == token_hash(token))
            .execution_options(populate_existing=True)
        )
        now = utcnow()
        if (
            session is None
            or session.revoked_at is not None
            or session.expires_at <= now
            or session.last_seen_at + timedelta(minutes=self.settings.session_idle_minutes) <= now
            or not session.user.is_active
        ):
            return None
        if now - session.last_seen_at >= TOUCH_INTERVAL:
            session.last_seen_at = now
            await self.db.commit()
        return session

    async def logout(self, session: OwnerSession) -> None:
        session.revoked_at = utcnow()
        await self.db.commit()

    async def issue_token(self, email: str, purpose: OwnerTokenPurpose) -> str | None:
        if purpose == "verify_email":
            self._require_onboarding()
        user = await self._locked_owner(email)
        if user is None or not user.is_active or (purpose == "verify_email" and user.email_verified_at is not None):
            await self.db.commit()
            return None
        now = utcnow()
        await self.db.execute(
            update(OwnerAccountToken)
            .where(
                OwnerAccountToken.user_id == user.id,
                OwnerAccountToken.purpose == purpose,
                OwnerAccountToken.consumed_at.is_(None),
            )
            .values(consumed_at=now)
        )
        secret = new_token()
        self.db.add(
            OwnerAccountToken(
                user_id=user.id,
                purpose=purpose,
                token_hash=token_hash(secret),
                created_at=now,
                expires_at=now + TOKEN_LIFETIME[purpose],
            )
        )
        await self.db.commit()
        return secret

    async def _lock_token(self, secret: str, purpose: OwnerTokenPurpose) -> tuple[User, OwnerAccountToken]:
        token_query = select(OwnerAccountToken).where(
            OwnerAccountToken.token_hash == token_hash(secret), OwnerAccountToken.purpose == purpose
        )
        owner_id = await self.db.scalar(token_query.with_only_columns(OwnerAccountToken.user_id))
        if owner_id is not None:
            # Use the same lock order as issuance and login, so a password reset cannot miss parallel sessions.
            user = await self.db.scalar(
                select(User)
                .where(User.id == owner_id, User.account_kind == "owner")
                .with_for_update(of=User)
                .execution_options(populate_existing=True)
            )
            token = await self.db.scalar(token_query.with_for_update().execution_options(populate_existing=True))
            if (
                user is not None
                and user.is_active
                and token
                and token.consumed_at is None
                and token.expires_at > utcnow()
            ):
                return user, token
        raise BusinessRuleError("This link is invalid or has expired.", code="invalid_owner_token")

    async def verify_email(self, secret: str) -> None:
        self._require_onboarding()
        user, token = await self._lock_token(secret, "verify_email")
        now = utcnow()
        user.email_verified_at = now
        token.consumed_at = now
        await self.db.commit()

    async def reset_password(self, secret: str, password: str) -> None:
        user, token = await self._lock_token(secret, "reset_password")
        validate_new_password(password, self.settings, email=user.email)
        now = utcnow()
        user.password_hash = await run_in_threadpool(hash_password, password, rounds=self.settings.bcrypt_rounds)
        user.password_changed_at = now
        token.consumed_at = now
        await self.db.execute(
            update(OwnerSession)
            .where(OwnerSession.user_id == user.id, OwnerSession.revoked_at.is_(None))
            .values(revoked_at=now)
        )
        await self.db.commit()
