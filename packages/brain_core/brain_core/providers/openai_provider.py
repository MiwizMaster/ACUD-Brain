"""OpenAI — viết/tổng biên tập. Responses API: POST /v1/responses.
Xác minh lại endpoint/SDK hiện hành khi có key (SPEC §6)."""
from __future__ import annotations

from ..contracts import Usage
from .base import GenerateRequest, Provider, ProviderPermanentError


class OpenAIProvider(Provider):
    name = "openai"

    def _call(self, req: GenerateRequest) -> tuple[str, Usage]:
        url = (self.base_url or "https://api.openai.com") + "/v1/responses"
        payload = {
            "model": self.model,
            "instructions": req.system,
            "input": req.prompt,
            "max_output_tokens": req.max_output_tokens,
        }
        if req.json_schema is not None:
            payload["text"] = {"format": {"type": "json_object"}}
        data = self._post(url, headers={"Authorization": f"Bearer {self.api_key}"}, payload=payload)
        text = data.get("output_text")
        if text is None:
            parts = []
            for item in data.get("output", []):
                for c in item.get("content", []) or []:
                    if c.get("type") in ("output_text", "text"):
                        parts.append(c.get("text", ""))
            text = "".join(parts)
        if not text:
            raise ProviderPermanentError("openai: phản hồi rỗng")
        u = data.get("usage", {}) or {}
        it, ot = int(u.get("input_tokens", 0)), int(u.get("output_tokens", 0))
        return text, Usage(input_tokens=it, output_tokens=ot, cost_usd=self.estimate_cost(it, ot), is_estimate=True)
