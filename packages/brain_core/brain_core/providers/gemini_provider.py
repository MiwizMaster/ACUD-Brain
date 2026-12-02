"""Google Gemini — tìm nguồn chính thức, đề xuất hình/bảng. REST generateContent.
Research dùng công cụ google_search (grounding)."""
from __future__ import annotations

from typing import Any

from ..contracts import Usage
from .base import GenerateRequest, Provider, ProviderPermanentError, extract_json


class GeminiProvider(Provider):
    name = "gemini"

    def capabilities(self) -> dict[str, Any]:
        c = super().capabilities()
        c["research"] = True
        return c

    def _url(self) -> str:
        base = self.base_url or "https://generativelanguage.googleapis.com"
        return f"{base}/v1beta/models/{self.model}:generateContent"

    def _headers(self) -> dict:
        return {"x-goog-api-key": self.api_key or ""}

    def _call(self, req: GenerateRequest, tools: list | None = None) -> tuple[str, Usage]:
        payload: dict[str, Any] = {
            "systemInstruction": {"parts": [{"text": req.system}]},
            "contents": [{"role": "user", "parts": [{"text": req.prompt}]}],
            "generationConfig": {"maxOutputTokens": req.max_output_tokens},
        }
        if tools:
            payload["tools"] = tools
        elif req.json_schema is not None:
            payload["generationConfig"]["responseMimeType"] = "application/json"
        data = self._post(self._url(), headers=self._headers(), payload=payload)
        cands = data.get("candidates") or []
        if not cands:
            raise ProviderPermanentError("gemini: không có candidate")
        text = "".join(p.get("text", "") for p in cands[0].get("content", {}).get("parts", []))
        u = data.get("usageMetadata", {}) or {}
        it, ot = int(u.get("promptTokenCount", 0)), int(u.get("candidatesTokenCount", 0))
        self._last_grounding = cands[0].get("groundingMetadata", {})
        return text, Usage(input_tokens=it, output_tokens=ot, cost_usd=self.estimate_cost(it, ot), is_estimate=True)

    def research(self, query: str, scope: dict[str, Any]) -> list[dict[str, Any]]:
        from ..contracts import TaskEnvelope  # noqa: F401
        ok, why = self.configured()
        if not ok:
            from .base import ProviderNotConfigured
            raise ProviderNotConfigured(why)
        req = GenerateRequest(envelope=scope["envelope"], system=scope.get("system", ""), prompt=query)
        text, _ = self._call(req, tools=[{"google_search": {}}])
        out = []
        for chunk in (self._last_grounding or {}).get("groundingChunks", []):
            web = chunk.get("web") or {}
            if web.get("uri"):
                out.append({"url": web["uri"], "title": web.get("title", ""), "publisher": "",
                            "date": "", "excerpt": "", "confidence": "unverified"})
        try:
            data = extract_json(text)
            out.extend(data.get("candidates", []))
        except ProviderPermanentError:
            pass
        return out
