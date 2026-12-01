"""Import the municipal material of 25 November 2026 (places, visit conditions, photographs, review items).

    python -m app.scripts.import_municipal --as editor@example.org --approver approver@example.org \
        --source-dir /municipal-sources/2026-11-25 [--dry-run]

--as: active staff account with places.edit and media.manage (author of new drafts and their photos).
--approver: active account with places.review, used only to attach photos to already published places (with rights
NOT confirmed, so nothing becomes public). Safe to run again: nothing is duplicated or overwritten.
"""

import argparse
import asyncio
from pathlib import Path

from sqlalchemy import select

from app.core.auth import StaffPrincipal
from app.core.config import get_settings
from app.core.permissions import MEDIA_MANAGE, PLACES_EDIT, PLACES_REVIEW, permissions_for
from app.db.session import get_engine, get_sessionmaker
from app.models import User
from app.municipal.importer import MunicipalImporter, MunicipalReport


async def principal(db, email: str, needed: tuple[str, ...]) -> StaffPrincipal:  # type: ignore[no-untyped-def]
    user = await db.scalar(select(User).where(User.email == email.strip().lower()))
    if user is None or user.account_kind != "staff" or not user.is_active:
        raise SystemExit(f"No active staff account {email}.")
    permissions = permissions_for(set(user.role_codes))
    if not set(needed) <= permissions:
        raise SystemExit(f"{email} needs: {', '.join(needed)}.")
    return StaffPrincipal(user=user, session=None, permissions=permissions)  # type: ignore[arg-type]


async def run(args: argparse.Namespace) -> MunicipalReport:
    async with get_sessionmaker()() as db:
        editor = await principal(db, args.email, (PLACES_EDIT, MEDIA_MANAGE))
        approver = await principal(db, args.approver, (PLACES_REVIEW,)) if args.approver else None
        source = Path(args.source_dir) if args.source_dir else None
        return await MunicipalImporter(db, get_settings(), editor, approver, source, dry_run=args.dry_run).run()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--as", dest="email", required=True)
    parser.add_argument("--approver")
    parser.add_argument("--source-dir", help="Folder with documents/ and photos/ (originals, read-only)")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    async def go() -> MunicipalReport:
        try:
            return await run(args)
        finally:
            await get_engine().dispose()

    report = asyncio.run(go())
    prefix = "[dry run] " if report.dry_run else ""
    for label, items in (
        ("Sources registered", report.sources_created),
        ("Places created as drafts", report.places_created),
        ("Existing places compared (not overwritten)", report.places_existing),
        ("Placeholder hours replaced by official visit conditions", report.hours_applied),
        ("Photos imported (rights NOT confirmed)", report.photos_imported),
        ("Photos already present", report.photos_present),
        ("Photos missing or skipped", report.photos_missing),
        ("Official tours created as drafts", report.tours_created),
        ("Official tours already present (untouched)", report.tours_existing),
        ("Review items created", report.review_items_created),
    ):
        print(f"{prefix}{label}: {len(items)}")
        for item in items:
            print(f"  - {item}")
    for a, b, distance in report.near_duplicates:
        print(f"{prefix}Near-duplicate photos ({distance}/64 bits differ): {a} ~ {b}")


if __name__ == "__main__":
    main()
