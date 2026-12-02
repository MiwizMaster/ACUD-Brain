"""Perplexity — nghiên cứu/đối chứng. Chat Completions (/chat/completions) cho tổng hợp,
Search API (/search) cho danh sách kết quả. Xác minh endpoint hiện hành khi có key."""
from __future__ import annotations

from typing import Any

from ..contracts import Usage
from .base import GenerateRequest, Provider, ProviderNotConfigured, ProviderPermanentError


class PerplexityProvider(Provider):
    name = "perplexity"

    def capabilities(self) -> dict[str, Any]:
        c = super().capabilities()
        c["research"] = True
        return c

    def _base(self) -> str:
        return self.base_url or "https://api.perplexity.ai"

    def _call(self, req: GenerateRequest) -> tuple[str, Usage]:
        payload = {"model": self.model, "messages": [
            {"role": "system", "content": req.system},
            {"role": "user", "content": req.prompt}], "max_tokens": req.max_output_tokens}
        data = self._post(self._base() + "/chat/completions",
                          headers={"Authorization": f"Bearer {self.api_key}"}, payload=payload)
        try:
            text = data["choices"][0]["message"]["content"]
        except (KeyError, IndexError) as exc:
            raise ProviderPermanentError("perplexity: phản hồi thiếu choices") from exc
        u = data.get("usage", {}) or {}
        it, ot = int(u.get("prompt_tokens", 0)), int(u.get("completion_tokens", 0))
        return text, Usage(input_tokens=it, output_tokens=ot, cost_usd=self.estimate_cost(it, ot), is_estimate=True)

    def research(self, query: str, scope: dict[str, Any]) -> list[dict[str, Any]]:
        if not self.api_key:
            raise ProviderNotConfigured("Chưa có API key cho perplexity")
        data = self._post(self._base() + "/search", headers={"Authorization": f"Bearer {self.api_key}"},
                          payload={"query": query, "max_results": int(scope.get("max_results", 10))})
        out = []
        for r in data.get("results", []):
            out.append({"url": r.get("url", ""), "title": r.get("title", ""), "publisher": "",
                        "date": r.get("date") or r.get("last_updated") or "",
                        "excerpt": (r.get("snippet") or "")[:1000], "confidence": "unverified"})
        return out
