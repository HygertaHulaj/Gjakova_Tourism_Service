"""Rebuild the assistant's search index from published places and approved documents.

    python -m app.scripts.reindex_knowledge

Normally not needed: every content change reindexes the affected place or document. Use it after restoring a
backup, importing data directly into the database, or changing the indexing code.
"""

import asyncio

from app.db.session import get_engine, get_sessionmaker
from app.knowledge.indexer import rebuild_all
from app.services.audit import record_audit


async def _main() -> None:
    try:
        async with get_sessionmaker()() as db:
            counts = await rebuild_all(db)
            record_audit(db, action="knowledge.reindex", entity_type="knowledge_index", details=counts)
            await db.commit()
        print(f"Indexed {counts['places']} places and {counts['documents']} documents: {counts['chunks']} chunks.")
    finally:
        await get_engine().dispose()


def main() -> None:
    asyncio.run(_main())


if __name__ == "__main__":
    main()
