"""Bounded NVIDIA NIM chat completions; one dispatch, no tools, retries or redirects."""

import hashlib
import json
import time
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import httpx

from smartregression.adapters.llm.structured import StructuredResponse
from smartregression.ai_config import NVIDIA_MODEL
from smartregression.contracts.workflow import ProviderUsage

ENDPOINT = "https://integrate.api.nvidia.com/v1/chat/completions"
TOKENIZER_SHA256 = "623c34567aebb18582765289fbe23d901c62704d6518d71866e0e58db892b5b7"


@lru_cache(maxsize=2)
def _tokenizer(path, modified):
    from tokenizers import Tokenizer

    source = Path(path)
    if any(p.is_symlink() or p.is_junction() for p in (source, *source.parents)):
        raise ValueError("invalid_nvidia_tokenizer")
    if source.stat().st_size > 25000000:
        raise ValueError("invalid_nvidia_tokenizer")
    raw = source.read_bytes()
    if hashlib.sha256(raw).hexdigest() != TOKENIZER_SHA256:
        raise ValueError("invalid_nvidia_tokenizer")
    return Tokenizer.from_str(raw.decode("utf-8"))


class NvidiaFailure(Exception):
    def __init__(self, code, *, status=None):
        self.public_code, self.code = code, status
        super().__init__(code)


@dataclass(frozen=True)
class NvidiaSettings:
    model: str = NVIDIA_MODEL

    def __post_init__(self):
        if self.model != NVIDIA_MODEL:
            raise ValueError("invalid_nvidia_model")


class NvidiaProvider:
    name = "nvidia"

    def __init__(self, api_key, *, settings=None, transport=None, tokenizer_path=None):
        if not api_key or api_key != api_key.strip() or any(ord(c) < 33 for c in api_key):
            raise ValueError("invalid_nvidia_api_key")
        self._api_key = api_key
        self.settings = settings or NvidiaSettings()
        self.transport = transport
        self.tokenizer_path = Path(tokenizer_path) if tokenizer_path else None

    def _body(self, body):
        if body.get("model") != "models/" + self.settings.model or "tools" in body:
            raise ValueError("provider_configuration")
        config = body["generationConfig"]
        limit = config["maxOutputTokens"]
        if type(limit) is not int or not 0 < limit <= 4096:
            raise ValueError("provider_budget")
        system = "\n".join(p["text"] for p in body["systemInstruction"]["parts"])
        messages = [{"role": "system", "content": system}]
        for item in body["contents"]:
            if item["role"] != "user":
                raise ValueError("provider_configuration")
            messages.append(
                {"role": "user", "content": "\n".join(p["text"] for p in item["parts"])}
            )
        schema = config["responseJsonSchema"]
        return {
            "model": self.settings.model,
            "messages": messages,
            "temperature": 0,
            "max_tokens": limit,
            "stream": False,
            "chat_template_kwargs": {"enable_thinking": False},
            "response_format": {
                "type": "json_schema",
                "json_schema": {"name": "repository_response", "strict": True, "schema": schema},
            },
        }

    def count_structured(self, body):
        # NIM has no Gemini countTokens endpoint. Use the pinned local tokenizer,
        # include schema tokens and framing margin. This is a preflight estimate,
        # never actual usage. Without a tokenizer, fail closed with a byte bound.
        wire = self._body(body)
        if self.tokenizer_path:
            tokenizer = _tokenizer(str(self.tokenizer_path), self.tokenizer_path.stat().st_mtime_ns)
            values = [m["content"] for m in wire["messages"]] + [
                json.dumps(wire["response_format"], ensure_ascii=False)
            ]
            return sum(len(tokenizer.encode(v).ids) for v in values) + 512
        return len(json.dumps(wire, ensure_ascii=False).encode("utf-8")) + 256

    async def generate_structured(self, body):
        wire = self._body(body)
        input_limit = 6144 if wire["max_tokens"] == 4096 else 8192
        if self.count_structured(body) > input_limit:
            raise ValueError("provider_budget")
        started = time.monotonic()
        try:
            async with httpx.AsyncClient(
                trust_env=False, follow_redirects=False, timeout=60, transport=self.transport
            ) as client:
                async with client.stream(
                    "POST",
                    ENDPOINT,
                    headers={
                        "Authorization": "Bearer " + self._api_key,
                        "Accept": "application/json",
                    },
                    json=wire,
                ) as response:
                    if response.status_code != 200:
                        status = response.status_code
                        code = {
                            401: "provider_auth",
                            403: "provider_permission",
                            429: "provider_rate_limit",
                            408: "provider_timeout",
                            503: "provider_unavailable",
                        }.get(
                            status,
                            "provider_transport" if status >= 500 else "provider_configuration",
                        )
                        raise NvidiaFailure(code, status=status)
                    raw = bytearray()
                    async for chunk in response.aiter_bytes(65536):
                        raw.extend(chunk)
                        if len(raw) > 131072:
                            raise NvidiaFailure("provider_invalid_output")
            value = json.loads(raw)
            choices = value.get("choices", [])
            if len(choices) != 1 or value.get("model") != self.settings.model:
                raise NvidiaFailure("provider_invalid_output")
            item = choices[0]
            message = item["message"]
            if message.get("tool_calls") or message.get("function_call"):
                raise NvidiaFailure("provider_invalid_output")
            if item.get("finish_reason") != "stop":
                raise NvidiaFailure(
                    "provider_truncated"
                    if item.get("finish_reason") == "length"
                    else "provider_refusal"
                )
            text = message.get("content")
            if not isinstance(text, str) or not text or len(text.encode()) > 65536:
                raise NvidiaFailure("provider_invalid_output")
            observed = value.get("usage")
            usage = None
            if observed is not None:

                def token(name):
                    number = observed.get(name)
                    if number is not None and (type(number) is not int or number < 0):
                        raise NvidiaFailure("provider_invalid_output")
                    return number

                inputs, outputs, total = (
                    token(k) for k in ("prompt_tokens", "completion_tokens", "total_tokens")
                )
                if (inputs is not None and inputs > input_limit) or (
                    outputs is not None and outputs > wire["max_tokens"]
                ):
                    raise NvidiaFailure("provider_budget")
                details = observed.get("completion_tokens_details") or {}
                thinking = details.get("reasoning_tokens")
                if thinking is not None and (
                    type(thinking) is not int
                    or thinking < 0
                    or (outputs is not None and thinking > outputs)
                ):
                    raise NvidiaFailure("provider_invalid_output")
                usage = ProviderUsage(
                    input_tokens=inputs,
                    output_tokens=outputs - thinking
                    if outputs is not None and thinking is not None
                    else outputs,
                    thinking_tokens=thinking,
                    total_tokens=total,
                    duration_seconds=time.monotonic() - started,
                    cost_usd=None,
                )
            return StructuredResponse(text, value["model"], usage, "stop")
        except NvidiaFailure:
            raise
        except httpx.TimeoutException:
            raise NvidiaFailure("provider_timeout") from None
        except httpx.HTTPError:
            raise NvidiaFailure("provider_transport") from None
        except KeyError, TypeError, ValueError, AttributeError:
            raise NvidiaFailure("provider_invalid_output") from None
