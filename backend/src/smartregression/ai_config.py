"""Explicit backend provider selection; never reads secrets on import."""

from dataclasses import dataclass, field
from pathlib import Path

NVIDIA_MODEL = "nvidia/nemotron-3.5-lightning-30b-a3b"


@dataclass(frozen=True)
class AiSettings:
    provider: str = "nvidia"
    model: str = NVIDIA_MODEL

    @classmethod
    def load(cls, env):
        provider = env.get("SMARTREGRESSION_AI_PROVIDER", "nvidia")
        if provider not in {"nvidia", "gemini"}:
            raise ValueError("invalid_ai_provider")
        default = NVIDIA_MODEL if provider == "nvidia" else "gemini-3.8-flash"
        model = env.get("SMARTREGRESSION_AI_MODEL", default)
        allowed = (
            {NVIDIA_MODEL}
            if provider == "nvidia"
            else {"gemini-3.8-flash", "gemini-3.5-flash-lite"}
        )
        if model not in allowed:
            raise ValueError("invalid_ai_model")
        return cls(provider, model)

    @property
    def label(self):
        return "NVIDIA Nemotron" if self.provider == "nvidia" else "Google Gemini"

    @property
    def identity(self):
        return self.provider + ":" + self.model


@dataclass(frozen=True)
class NvidiaCredential:
    api_key: str = field(repr=False)

    @classmethod
    def load(cls, env):
        from smartregression.gemini_config import credential_environment

        path = env.get("SMARTREGRESSION_NVIDIA_ENV_FILE")
        values = credential_environment(Path(path) if path else None, keys=("NVIDIA_API_KEY",))
        key = values.get("NVIDIA_API_KEY", "")
        if not key:
            raise ValueError("missing_nvidia_api_key")
        if (
            not key.startswith("nvapi-")
            or key != key.strip()
            or len(key) > 2000
            or any(ord(c) < 33 or ord(c) > 126 for c in key)
        ):
            raise ValueError("invalid_nvidia_api_key")
        return cls(key)
