"""Run the known-questions evaluation (FICTIONAL places, app/knowledge/eval_dataset.json) against this database.

    python -m app.scripts.assistant_eval           # retrieval only: no AI request is sent
    python -m app.scripts.assistant_eval --send    # also ask the configured AI provider (uses tokens: ~25 requests)

The fictional data is written inside a transaction that is always rolled back: nothing is kept.
With --send, the questions and the fictional sources go to the configured provider; no real visitor data is sent.
"""

import argparse
import asyncio
import sys

from app.ai.provider import DisabledProvider
from app.ai.service import AIService, build_provider
from app.core.config import get_settings
from app.db.session import get_engine
from app.knowledge.assistant import AssistantService
from app.knowledge.evaluation import evaluate, seed_dataset


async def _main(send: bool) -> int:
    settings = get_settings()
    provider = build_provider(settings) if send else DisabledProvider()
    engine = get_engine()
    try:
        async with engine.connect() as connection:
            transaction = await connection.begin()
            from sqlalchemy.ext.asyncio import AsyncSession

            db = AsyncSession(bind=connection, join_transaction_mode="create_savepoint", expire_on_commit=False)
            try:
                seeded = await seed_dataset(db)
                service = AssistantService(db, AIService(provider, settings, db), include_demo=True)
                results = await evaluate(service, seeded)
            finally:
                await db.close()
                await transaction.rollback()  # the fictional data never stays
    finally:
        await provider.aclose()
        await engine.dispose()

    passed = sum(r.passed for r in results)
    for r in results:
        mark = "PASS" if r.passed else "FAIL"
        extra = f" notice={r.notice}" if r.notice else ""
        print(f"{mark} [{r.lang}] {r.question}  -> mode={r.mode}{extra}")
        if r.answer:
            print(f"       answer: {r.answer}")
    answered = [r for r in results if r.facts_in_answer is not None]
    print(f"\n{passed}/{len(results)} passed.", end=" ")
    if answered:
        print(
            f"AI answers: {len(answered)}, with all expected facts: {sum(bool(r.facts_in_answer) for r in answered)}."
        )
    else:
        print("No AI answers (retrieval only)." if not send else "No AI answers were accepted.")
    return 0 if passed == len(results) else 1


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--send", action="store_true", help="also ask the configured AI provider")
    sys.exit(asyncio.run(_main(parser.parse_args().send)))


if __name__ == "__main__":
    main()
