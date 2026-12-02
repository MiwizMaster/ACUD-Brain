"""Đăng ký provider theo cấu hình. Không có key => provider báo PROVIDER_NOT_CONFIGURED,
KHÔNG tự chuyển sang mock (trừ khi ánh xạ vai trò được cấu hình rõ là mock)."""
from __future__ import annotations

from typing import Any

from .anthropic_provider import AnthropicProvider
from .base import Provider
from .gemini_provider import GeminiProvider
from .mock import MockProvider
from .openai_provider import OpenAIProvider
from .perplexity_provider import PerplexityProvider

LIVE = {"openai": OpenAIProvider, "anthropic": AnthropicProvider,
        "gemini": GeminiProvider, "perplexity": PerplexityProvider}


class ProviderRegistry:
    def __init__(self, providers: dict[str, Provider]):
        self._p = providers

    def get(self, name: str) -> Provider:
        if name.startswith("mock"):
            persona = name.split(":", 1)[1] if ":" in name else "mock"
            key = f"mock:{persona}"
            if key not in self._p:
                self._p[key] = MockProvider(persona=persona)
            return self._p[key]
        if name not in self._p:
            raise KeyError(f"Provider không tồn tại: {name}")
        return self._p[name]

    def capabilities(self) -> list[dict[str, Any]]:
        return [p.capabilities() for k, p in sorted(self._p.items()) if not k.startswith("mock:")]


def build_registry(settings: dict[str, dict[str, Any]]) -> ProviderRegistry:
    """settings = {"openai": {"api_key":..., "model":..., "price_in":..., "price_out":...}, ...}"""
    providers: dict[str, Provider] = {}
    for name, cls in LIVE.items():
        s = settings.get(name, {})
        providers[name] = cls(api_key=s.get("api_key") or None, model=s.get("model") or None,
                              timeout_s=float(s.get("timeout_s", 120)), base_url=s.get("base_url") or None,
                              price_in_per_mtok=float(s.get("price_in", 0) or 0),
                              price_out_per_mtok=float(s.get("price_out", 0) or 0))
    return ProviderRegistry(providers)
