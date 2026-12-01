"""Import the pilot places (draft), the Ethnographic Museum sections and the Ditët e Nëntorit overview as DRAFTS.

    python -m app.scripts.import_heritage --as editor@example.org [--place-slug muzeu-etnografik-gjakove]
                                          [--only museum|festival] [--dry-run]

The account named with --as must be an active staff member with `places.edit`; it becomes the drafts' author, so
a different approver must review and approve them in Admin → Knowledge. Safe to run again: existing documents are
never overwritten or duplicated (see app.heritage.importer). The same import is available to editors in the admin
Knowledge workspace.
"""

import argparse
import asyncio

from app.core.permissions import PLACES_EDIT, permissions_for
from app.db.session import get_engine, get_sessionmaker
from app.heritage.importer import ImportReport, Scope, import_heritage
from app.services.auth_service import find_account


async def run(email: str, place_slug: str | None, scopes: tuple[Scope, ...], dry_run: bool) -> ImportReport:
    async with get_sessionmaker()() as db:
        user = await find_account(db, email)
        if user is None or user.account_kind != "staff" or not user.is_active:
            raise SystemExit("No active staff account with that email.")
        if PLACES_EDIT not in permissions_for(set(user.role_codes)):
            raise SystemExit("The account needs the editor role (places.edit).")
        try:
            return await import_heritage(db, user.id, scopes=scopes, place_slug=place_slug, dry_run=dry_run)
        except LookupError as exc:
            raise SystemExit(str(exc)) from None


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--as", dest="email", required=True, help="Editor account that authors the drafts")
    parser.add_argument("--place-slug", help="Existing museum place to link (never created by the import)")
    parser.add_argument("--only", choices=("places", "museum", "festival"))
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    scopes: tuple[Scope, ...] = (args.only,) if args.only else ("places", "museum", "festival")

    async def _go() -> ImportReport:
        try:
            return await run(args.email, args.place_slug, scopes, args.dry_run)
        finally:
            await get_engine().dispose()

    report = asyncio.run(_go())
    prefix = "[dry run] " if report.dry_run else ""
    if "museum" in scopes:
        if report.place_slug:
            print(f"{prefix}Museum place: {report.place_slug}")
        else:
            print(
                f"{prefix}Museum place not found"
                + (" (several candidates; pass --place-slug)" if report.place_ambiguous else "")
                + ". Sections are imported unlinked; link them in Admin → Knowledge."
            )
    for label, keys in (
        ("Pilot places created as drafts", report.places_created),
        ("Pilot places already present (untouched)", report.places_existing),
        ("Pilot places skipped (category missing)", report.places_skipped),
        ("Created drafts", report.created),
        ("Linked to the museum place", report.linked),
        ("Unchanged", report.unchanged),
        ("Kept (differs from source, review manually)", report.kept_changed),
    ):
        print(f"{prefix}{label}: {len(keys)}")
        for key in keys:
            print(f"  - {key}")


if __name__ == "__main__":
    main()
