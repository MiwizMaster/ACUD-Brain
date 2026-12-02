"""Provider adapter chung (SPEC §6): generate(task, context, schema), research(query, scope),
capabilities(), usage(). Timeout, retry có backoff cho lỗi tạm thời, circuit breaker.
Không tự chuyển provider khi lỗi — việc đó do policy ở tầng workflow quyết định.
"""
from __future__ import annotations

import json
import random
import re
import threading
import time
from dataclasses import dataclass, field
from typing import Any, Callable

from ..contracts import TaskEnvelope, TaskOutput, Usage
from ..hashing import sha256_text


class ProviderError(Exception):
    code = "PROVIDER_ERROR"


class ProviderNotConfigured(ProviderError):
    code = "PROVIDER_NOT_CONFIGURED"


class ProviderTransientError(ProviderError):
    code = "PROVIDER_TRANSIENT"


class ProviderPermanentError(ProviderError):
    code = "PROVIDER_PERMANENT"


class CircuitOpenError(ProviderError):
    code = "CIRCUIT_OPEN"


@dataclass
class GenerateRequest:
    envelope: TaskEnvelope
    system: str
    prompt: str
    context: dict[str, Any] = field(default_factory=dict)
    json_schema: dict[str, Any] | None = None
    max_output_tokens: int = 8000


@dataclass
class CircuitBreaker:
    threshold: int = 5
    cooldown_s: float = 60.0
    failures: int = 0
    opened_at: float | None = None
    _lock: threading.Lock = field(default_factory=threading.Lock, repr=False)

    def check(self) -> None:
        with self._lock:
            if self.opened_at is None:
                return
            if time.monotonic() - self.opened_at >= self.cooldown_s:
                self.opened_at = None  # half-open: cho 1 lượt thử
                self.failures = self.threshold - 1
                return
            raise CircuitOpenError("Circuit breaker đang mở cho provider này")

    def success(self) -> None:
        with self._lock:
            self.failures = 0
            self.opened_at = None

    def failure(self) -> None:
        with self._lock:
            self.failures += 1
            if self.failures >= self.threshold:
                self.opened_at = time.monotonic()


def with_retry(fn: Callable[[], Any], *, attempts: int = 3, base_delay: float = 1.0,
               sleep: Callable[[float], None] = time.sleep) -> Any:
    last: Exception | None = None
    for i in range(attempts):
        try:
            return fn()
        except ProviderTransientError as exc:
            last = exc
            if i < attempts - 1:
                sleep(base_delay * (2 ** i) + random.uniform(0, base_delay / 2))
    assert last is not None
    raise last


JSON_BLOCK = re.compile(r"```(?:json)?\s*(\{.*?\})\s*```", re.S)


def extract_json(text: str) -> dict[str, Any]:
    """Lấy object JSON từ phản hồi model (thuần hoặc trong khối ```json)."""
    text = text.strip()
    candidates = [text]
    m = JSON_BLOCK.search(text)
    if m:
        candidates.insert(0, m.group(1))
    start, end = text.find("{"), text.rfind("}")
    if start != -1 and end > start:
        candidates.append(text[start:end + 1])
    for c in candidates:
        try:
            obj = json.loads(c)
            if isinstance(obj, dict):
                return obj
        except json.JSONDecodeError:
            continue
    raise ProviderPermanentError("Phản hồi không phải JSON hợp lệ theo schema yêu cầu")


class Provider:
    """Lớp cơ sở. Provider thật override _call()."""

    name = "base"
    is_live = True

    def __init__(self, *, api_key: str | None = None, model: str | None = None,
                 timeout_s: float = 120.0, base_url: str | None = None,
                 price_in_per_mtok: float = 0.0, price_out_per_mtok: float = 0.0,
                 retry_attempts: int = 3, http_client: Any = None):
        self.api_key = api_key
        self.model = model
        self.timeout_s = timeout_s
        self.base_url = base_url
        self.price_in = price_in_per_mtok
        self.price_out = price_out_per_mtok
        self.retry_attempts = retry_attempts
        self.breaker = CircuitBreaker()
        self._http = http_client
        self._usage = {"calls": 0, "input_tokens": 0, "output_tokens": 0, "cost_usd_estimate": 0.0}

    # ---- giao diện chung ----
    def configured(self) -> tuple[bool, str]:
        if not self.api_key:
            return False, f"Chưa có API key cho {self.name}"
        if not self.model:
            return False, f"Chưa cấu hình model ID cho {self.name} (không hardcode model)"
        return True, "ok"

    def capabilities(self) -> dict[str, Any]:
        ok, why = self.configured()
        return {"provider": self.name, "live": self.is_live, "configured": ok, "reason": why,
                "model": self.model, "generate": True, "research": False}

    def usage(self) -> dict[str, Any]:
        return dict(self._usage)

    def estimate_cost(self, input_tokens: int, output_tokens: int) -> float:
        return round(input_tokens / 1e6 * self.price_in + output_tokens / 1e6 * self.price_out, 6)

    def generate(self, req: GenerateRequest) -> TaskOutput:
        ok, why = self.configured()
        if not ok:
            raise ProviderNotConfigured(why)
        self.breaker.check()
        try:
            text, usage = with_retry(lambda: self._call(req), attempts=self.retry_attempts)
        except ProviderTransientError:
            self.breaker.failure()
            raise
        self.breaker.success()
        self._usage["calls"] += 1
        self._usage["input_tokens"] += usage.input_tokens
        self._usage["output_tokens"] += usage.output_tokens
        self._usage["cost_usd_estimate"] += usage.cost_usd
        data = extract_json(text) if req.json_schema is not None else {}
        content = data.pop("content", None) if data else None
        if content is None:
            content = text if req.json_schema is None else ""
        return TaskOutput(
            task_id=req.envelope.task_id, snapshot_id=req.envelope.snapshot_id,
            base_revision=req.envelope.base_revision, artifact_type=req.envelope.stage,
            content=content, data=data, content_hash=sha256_text(content or json.dumps(data, sort_keys=True)),
            evidence_ids=[str(x) for x in data.get("evidence_ids", [])] if data else [],
            assumptions=[str(x) for x in data.get("assumptions", [])] if data else [],
            unresolved=[str(x) for x in data.get("unresolved", [])] if data else [],
            usage=usage, model=f"{self.name}:{self.model}",
        )

    def research(self, query: str, scope: dict[str, Any]) -> list[dict[str, Any]]:
        raise ProviderPermanentError(f"{self.name} không hỗ trợ research")

    def _call(self, req: GenerateRequest) -> tuple[str, Usage]:  # pragma: no cover
        raise NotImplementedError

    # ---- tiện ích HTTP ----
    def _client(self):
        import httpx
        if self._http is None:
            self._http = httpx.Client(timeout=self.timeout_s)
        return self._http

    def _post(self, url: str, *, headers: dict, payload: dict) -> dict:
        import httpx
        try:
            resp = self._client().post(url, headers=headers, json=payload)
        except (httpx.TimeoutException, httpx.TransportError) as exc:
            raise ProviderTransientError(f"{self.name}: lỗi mạng/timeout: {type(exc).__name__}") from exc
        if resp.status_code in (408, 409, 425, 429) or resp.status_code >= 500:
            raise ProviderTransientError(f"{self.name}: HTTP {resp.status_code}")
        if resp.status_code >= 400:
            # Không log nội dung yêu cầu (có thể chứa dữ liệu dự án); chỉ mã lỗi.
            raise ProviderPermanentError(f"{self.name}: HTTP {resp.status_code}")
        return resp.json()
