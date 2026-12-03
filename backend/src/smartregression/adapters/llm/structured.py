"""Shared structured response boundary, independent of provider wire formats."""

from dataclasses import dataclass

from google.genai import types

from smartregression.contracts.workflow import ProviderUsage


@dataclass(frozen=True)
class StructuredResponse:
    text: str
    model: str | None
    usage: ProviderUsage | None
    finish_reason: str


class StructuredSession:
    """Keep SDK-specific handling here; validators and ledgers remain in consumers."""

    def __init__(self, provider, options):
        self.provider, self.options = provider, options
        self.native = hasattr(provider, "generate_structured")
        self.client = None if self.native else provider.client_factory(options)

    async def count(self, body):
        if self.native:
            return self.provider.count_structured(body)
        value = await self.client.aio.models.count_tokens(
            model=self.provider.settings.model,
            contents=None,
            config=types.CountTokensConfig(
                http_options=types.HttpOptions(extra_body={"generateContentRequest": body})
            ),
        )
        return value.total_tokens

    async def generate(self, body):
        if self.native:
            return await self.provider.generate_structured(body)
        response = await self.client.aio.models.generate_content(
            model=self.provider.settings.model,
            contents=None,
            config=types.GenerateContentConfig(
                automatic_continuation=False,
                automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
                http_options=types.HttpOptions(
                    extra_body={k: v for k, v in body.items() if k != "model"}
                ),
            ),
        )
        candidates = response.candidates or []
        valid = len(candidates) == 1 and str(candidates[0].finish_reason) in {
            "STOP",
            "FinishReason.STOP",
        }
        candidate = candidates[0] if candidates else None
        content = getattr(candidate, "content", None)
        parts = getattr(content, "parts", []) or []
        if any(
            getattr(p, "function_call", None) or getattr(p, "executable_code", None) for p in parts
        ):
            valid = False
        usage = response.usage_metadata
        return StructuredResponse(
            response.text or "" if valid else "",
            response.model_version,
            ProviderUsage(
                input_tokens=usage.prompt_token_count,
                output_tokens=usage.candidates_token_count,
                thinking_tokens=usage.thoughts_token_count,
                total_tokens=usage.total_token_count,
            )
            if usage
            else None,
            "stop" if valid else "invalid",
        )

    async def close(self):
        if not self.native:
            await self.provider._close(self.client, self.options)
