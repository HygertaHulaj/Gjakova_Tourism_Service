"""Import verified walking times between places into the travel-time matrix (ADR-11, ADR-39).

    python -m app.scripts.import_travel_times walking-times.csv --source "osrm-2026-11" [--symmetric] [--dry-run]

CSV columns (header required): from_slug,to_slug,minutes,meters

Produce the CSV offline, e.g. by asking a self-hosted OSRM or OpenRouteService for foot routes between every pair
of published places, then have a staff member check it on the ground. The planner uses these rows instead of its
straight-line estimates and marks those legs as verified. Never put estimates in this file.
"""

import argparse
import asyncio
import csv
import sys
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert

from app.db.session import get_engine, get_sessionmaker
from app.models import Place, PlaceTravelTime
from app.models.enums import TravelMode
from app.services.audit import record_audit


def read_rows(path: Path) -> list[tuple[str, str, int, int]]:
    rows: list[tuple[str, str, int, int]] = []
    with path.open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        missing = {"from_slug", "to_slug", "minutes", "meters"} - set(reader.fieldnames or [])
        if missing:
            raise SystemExit(f"Missing CSV columns: {', '.join(sorted(missing))}")
        for line, record in enumerate(reader, start=2):
            try:
                minutes, meters = float(record["minutes"]), int(record["meters"])
            except (TypeError, ValueError):
                raise SystemExit(f"Line {line}: minutes and meters must be numbers.") from None
            if minutes <= 0 or meters < 0 or minutes > 600:
                raise SystemExit(f"Line {line}: implausible values ({minutes} min, {meters} m).")
            if record["from_slug"] == record["to_slug"]:
                raise SystemExit(f"Line {line}: a place cannot be its own destination.")
            rows.append((record["from_slug"].strip(), record["to_slug"].strip(), round(minutes * 60), meters))
    return rows


async def import_rows(rows: list[tuple[str, str, int, int]], *, source: str, symmetric: bool, dry_run: bool) -> int:
    async with get_sessionmaker()() as db:
        slugs = {s for r in rows for s in r[:2]}
        ids = {slug: pid for slug, pid in await db.execute(select(Place.slug, Place.id).where(Place.slug.in_(slugs)))}
        unknown = slugs - set(ids)
        if unknown:
            raise SystemExit(f"Unknown place slugs: {', '.join(sorted(unknown))}")
        pairs = [(ids[a], ids[b], sec, m) for a, b, sec, m in rows]
        if symmetric:
            pairs += [(b, a, sec, m) for a, b, sec, m in pairs if (b, a) not in {(x, y) for x, y, _, _ in pairs}]
        now = datetime.now(UTC)
        for from_id, to_id, seconds, meters in pairs:
            statement = insert(PlaceTravelTime).values(
                from_place_id=from_id, to_place_id=to_id, mode=TravelMode.WALKING,
                duration_seconds=seconds, distance_meters=meters, source=source[:100], computed_at=now,
            )  # fmt: skip
            await db.execute(
                statement.on_conflict_do_update(
                    index_elements=["from_place_id", "to_place_id", "mode"],
                    set_={
                        "duration_seconds": seconds,
                        "distance_meters": meters,
                        "source": source[:100],
                        "computed_at": now,
                    },
                )
            )
        record_audit(db, action="travel_times.import", entity_type="travel_times",
                     details={"rows": len(pairs), "source": source[:100]})  # fmt: skip
        if dry_run:
            await db.rollback()
        else:
            await db.commit()
    return len(pairs)


async def _main(args: argparse.Namespace) -> None:
    try:
        count = await import_rows(
            read_rows(args.csv), source=args.source, symmetric=args.symmetric, dry_run=args.dry_run
        )
    finally:
        await get_engine().dispose()
    print(f"{'Checked' if args.dry_run else 'Imported'} {count} walking times (source: {args.source}).")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("csv", type=Path)
    parser.add_argument("--source", required=True, help="Where the times come from, e.g. osrm-2026-11 or survey")
    parser.add_argument("--symmetric", action="store_true", help="Also use each time for the reverse direction")
    parser.add_argument("--dry-run", action="store_true", help="Validate everything, write nothing")
    if len(sys.argv) == 1:
        parser.print_help()
        sys.exit(1)
    asyncio.run(_main(parser.parse_args()))
