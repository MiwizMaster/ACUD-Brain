"""Anthropic Claude — tính toán và phản biện độc lập. Dùng SDK chính thức `anthropic`
(cài theo extra `live`). Model ID lấy từ cấu hình, không hardcode."""
from __future__ import annotations

from ..contracts import Usage
from .base import (GenerateRequest, Provider, ProviderPermanentError,
                   ProviderTransientError)


class AnthropicProvider(Provider):
    name = "anthropic"

    def __init__(self, *args, effort: str = "high", **kwargs):
        super().__init__(*args, **kwargs)
        self.effort = effort
        self._sdk = None

    def _sdk_client(self):
        if self._sdk is None:
            try:
                import anthropic
            except ImportError as exc:  # pragma: no cover
                raise ProviderPermanentError("Thiếu gói 'anthropic' (pip install anthropic)") from exc
            kwargs = {"api_key": self.api_key, "timeout": self.timeout_s, "max_retries": 0}
            if self.base_url:
                kwargs["base_url"] = self.base_url
            self._sdk = anthropic.Anthropic(**kwargs)
        return self._sdk

    def _call(self, req: GenerateRequest) -> tuple[str, Usage]:
        import anthropic
        client = self._sdk_client()
        system = req.system
        if req.json_schema is not None:
            system += "\n\nChỉ trả về một object JSON hợp lệ, không thêm văn bản ngoài JSON."
        try:
            with client.messages.stream(
                model=self.model,
                max_tokens=max(req.max_output_tokens, 16000),
                system=system,
                thinking={"type": "adaptive"},
                output_config={"effort": self.effort},
                messages=[{"role": "user", "content": req.prompt}],
            ) as stream:
                msg = stream.get_final_message()
        except anthropic.RateLimitError as exc:
            raise ProviderTransientError("anthropic: 429") from exc
        except anthropic.InternalServerError as exc:
            raise ProviderTransientError("anthropic: 5xx") from exc
        except anthropic.APIConnectionError as exc:
            raise ProviderTransientError("anthropic: lỗi kết nối") from exc
        except anthropic.APIStatusError as exc:
            raise ProviderPermanentError(f"anthropic: HTTP {exc.status_code}") from exc
        if msg.stop_reason == "refusal":
            raise ProviderPermanentError("anthropic: model từ chối yêu cầu (refusal)")
        text = "".join(b.text for b in msg.content if getattr(b, "type", "") == "text")
        it, ot = msg.usage.input_tokens, msg.usage.output_tokens
        return text, Usage(input_tokens=it, output_tokens=ot, cost_usd=self.estimate_cost(it, ot), is_estimate=True)
