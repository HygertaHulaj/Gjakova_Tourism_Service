"""Test doubles for the AI layer: a scripted provider (no network)."""

import json

from app.ai.provider import AIProviderError, LLMRequest, LLMResult

GOOD = json.dumps({"sq": "Çarshia e vjetër është afër qendrës.", "en": "The old bazaar is near the centre."})


class FakeProvider:
    """Plays back scripted results (LLMResult) or failures (AIProviderError), in order."""

    name = "fake"
    model = "fake-model"

    def __init__(self, *script: LLMResult | AIProviderError) -> None:
        self.script = list(script)
        self.calls: list[LLMRequest] = []

    async def complete(self, request: LLMRequest) -> LLMResult:
        self.calls.append(request)
        step = self.script.pop(0)
        if isinstance(step, AIProviderError):
            raise step
        return step

    async def aclose(self) -> None:
        return None


def ok(text: str = GOOD, tokens: tuple[int, int] = (40, 12)) -> LLMResult:
    return LLMResult(text=text, input_tokens=tokens[0], output_tokens=tokens[1], finish_reason="stop")
