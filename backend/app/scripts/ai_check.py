"""Check the AI provider configuration from a terminal (same test as POST /api/v1/admin/ai/check).

    python -m app.scripts.ai_check            # show the configuration (no request is sent)
    python -m app.scripts.ai_check --send     # also send one short fixed test request (a few hundred tokens)

Prints the settings without the key, today's usage, and for --send the test sentence in Albanian and English
so someone who speaks Albanian can judge the quality at a glance.
"""

import argparse
import asyncio
import sys

from app.ai.prompts import CONNECTION_CHECK, CONNECTION_CHECK_DATA
from app.ai.provider import AIUnavailableError
from app.ai.service import AIService, build_provider
from app.core.config import get_settings
from app.db.session import get_engine, get_sessionmaker


async def _main(send: bool) -> int:
    settings = get_settings()
    provider = build_provider(settings)
    try:
        async with get_sessionmaker()() as db:
            ai = AIService(provider, settings, db)
            print(f"Provider: {settings.ai_provider}")
            if not ai.enabled:
                print("AI is switched off (AI_PROVIDER=disabled). Every feature uses its non-AI behaviour.")
                return 0
            print(f"Model:    {settings.ai_model}")
            print(f"Server:   {'local network' if settings.ai_host_is_local else 'external provider'}")
            print(f"API key:  {'configured' if settings.ai_api_key else 'not set'}")
            usage = await ai.usage_today()
            print(f"Today:    {usage.requests} requests, {usage.tokens} of {usage.token_limit} tokens", end="")
            print(f", estimated cost {usage.estimated_cost:.4f}" if usage.estimated_cost is not None else "")
            if not send:
                print("Run with --send to send a test request.")
                return 0
            try:
                result = await ai.generate(CONNECTION_CHECK, CONNECTION_CHECK_DATA)
            except AIUnavailableError as error:
                reason = error.details.get("reason") if isinstance(error.details, dict) else error.code
                print(f"FAILED: {reason}", file=sys.stderr)
                return 1
            print(f"OK in {result.latency_ms} ms, {result.input_tokens}+{result.output_tokens} tokens")
            print(f"  sq: {result.output.sq}")
            print(f"  en: {result.output.en}")
            return 0
    finally:
        await provider.aclose()
        await get_engine().dispose()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--send", action="store_true", help="send one short test request to the provider")
    sys.exit(asyncio.run(_main(parser.parse_args().send)))


if __name__ == "__main__":
    main()
