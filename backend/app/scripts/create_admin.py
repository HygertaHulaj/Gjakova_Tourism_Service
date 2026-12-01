"""Create the first administrator (or add the admin role to an existing account).

    python -m app.scripts.create_admin --email admin@example.org --name "Full Name"

The password is read from the terminal without echo (asked twice). For automated setups, the environment variable
STACKNOVA_ADMIN_PASSWORD is used instead. It is never printed or logged. The password counts as temporary: the
administrator must change it at first sign-in.

Further accounts are created in the admin dashboard (POST /api/v1/admin/users), not with this script.
"""

import argparse
import asyncio
import getpass
import os
import sys

from sqlalchemy import select

from app.core.config import get_settings
from app.core.errors import BusinessRuleError
from app.core.permissions import ADMIN
from app.db.session import get_engine, get_sessionmaker
from app.models import Role, User
from app.services.audit import record_audit
from app.services.auth_service import AuthService, find_account, normalize_email, validate_new_password

ENV_PASSWORD = "STACKNOVA_ADMIN_PASSWORD"  # noqa: S105 - the variable *name*, not a password


def read_password(email: str) -> str:
    settings = get_settings()
    password = os.environ.get(ENV_PASSWORD)
    if password is None:
        password = getpass.getpass("Temporary password: ")
        if getpass.getpass("Repeat: ") != password:
            raise SystemExit("Passwords do not match.")
    try:
        validate_new_password(password, settings, email=email)
    except BusinessRuleError as exc:
        raise SystemExit("Password rejected: " + " ".join(exc.details or [])) from None
    return password


async def create_admin(email: str, name: str, password: str) -> str:
    settings = get_settings()
    async with get_sessionmaker()() as db:
        auth = AuthService(db, settings)
        role = await db.scalar(select(Role).where(Role.code == ADMIN))
        if role is None:
            raise SystemExit("The admin role is missing. Run `python -m alembic upgrade head` first.")
        user = await find_account(db, email)
        if user is not None and user.account_kind != "staff":
            raise SystemExit("This email is already registered to a business owner account.")
        if user is None:
            user = User(email=normalize_email(email), full_name=name.strip(), roles=[role])
            auth.set_password(user, password, temporary=True)
            db.add(user)
            await db.flush()
            outcome = "created"
        else:
            if ADMIN not in user.role_codes:
                user.roles = [*user.roles, role]
            user.is_active = True
            auth.set_password(user, password, temporary=True)
            await auth.revoke_sessions(user)
            outcome = "updated"
        record_audit(db, action=f"user.bootstrap_admin_{outcome}", entity_type="user", entity_id=user.id)
        await db.commit()
    return outcome


async def _main(email: str, name: str) -> None:
    password = read_password(email)
    try:
        outcome = await create_admin(email, name, password)
    finally:
        await get_engine().dispose()
    print(f"Administrator {outcome}: {normalize_email(email)}. Sign in and change the temporary password.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--email", required=True)
    parser.add_argument("--name", required=True)
    args = parser.parse_args()
    if "@" not in args.email:
        sys.exit("Invalid email address.")
    asyncio.run(_main(args.email, args.name))
