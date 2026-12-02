"""Kiểm thử đơn vị brain_core + adapter provider thật bằng HTTP giả (không gọi mạng, không cần key)."""
from __future__ import annotations

import json
import uuid
from decimal import Decimal

import httpx
import pytest

from brain_core.contracts import Stage, TaskEnvelope
from brain_core.dag import CycleError, downstream, find_cycle, topo_order
from brain_core.numbers import ambiguous_separator, fmt_vn, parse_vn
from brain_core.policy import SourcePolicy, may_send
from brain_core.providers import build_registry
from brain_core.providers.base import (CircuitOpenError, GenerateRequest, ProviderNotConfigured,
                                       ProviderPermanentError, ProviderTransientError, extract_json)
from brain_core.sandbox import run_code


def env(stage=Stage.REVIEW_CONTENT):
    return TaskEnvelope(project_id=uuid.uuid4(), task_id=uuid.uuid4(), stage=stage, role_id="phan_bien",
                        provider="x", prompt_version="1", attempt=1, idempotency_key="k")


def req():
    return GenerateRequest(envelope=env(), system="hệ thống", prompt="dữ liệu", json_schema={})


# ---------------- số, DAG, chính sách
def test_so_viet_nam():
    assert fmt_vn(Decimal("1234567.5")) == "1.234.567,5"
    assert parse_vn("1.234,5") == Decimal("1234.5")
    assert parse_vn("60") == Decimal(60)
    assert ambiguous_separator("6,000") and ambiguous_separator("6.000") and not ambiguous_separator("6000")


def test_dag():
    edges = [("B", "A"), ("C", "B")]
    assert find_cycle(edges) is None
    assert topo_order(["A", "B", "C"], edges) == ["A", "B", "C"]
    assert downstream({"A"}, edges) >= {"B", "C"}
    assert find_cycle(edges + [("A", "C")])


def test_chinh_sach_du_lieu():
    p = SourcePolicy("s", "unclassified", frozenset())
    assert not may_send(p, "openai")[0] and may_send(p, "mock")[0]
    assert not may_send(SourcePolicy("s", "restricted", frozenset({"openai"})), "openai")[0]
    assert may_send(SourcePolicy("s", "internal", frozenset({"openai"})), "openai")[0]
    assert not may_send(SourcePolicy("s", "internal", frozenset({"openai"})), "gemini")[0]


def test_sandbox():
    r = run_code("RESULT = {'ty_le': INPUTS['a'] / INPUTS['b'] * 100}", {"a": 6000, "b": 10000})
    assert r.ok and r.result["ty_le"] == 60
    r2 = run_code("import socket\nsocket.socket()", {})
    assert not r2.ok
    r3 = run_code("open('/etc/passwd').read()", {})
    assert not r3.ok
    r4 = run_code("while True: pass", {}, timeout_s=2)
    assert not r4.ok
    for evil in ("import _socket", "import os", "().__class__.__base__.__subclasses__()", "eval('1')",
                 "from importlib import import_module", "x = [].__class__"):
        r = run_code(evil, {})
        assert not r.ok and "sandbox" in r.error.lower(), evil
    ok = run_code("import math\nRESULT = {'v': round(math.sqrt(INPUTS['x']), 2)}", {"x": 2})
    assert ok.ok and ok.result == {"v": 1.41}


def test_extract_json():
    assert extract_json('Kết quả:\n```json\n{"a": 1}\n```') == {"a": 1}
    with pytest.raises(ProviderPermanentError):
        extract_json("không có json")


# ---------------- provider: cấu hình
def test_khong_key_khong_fallback():
    reg = build_registry({})
    for name in ("openai", "anthropic", "gemini", "perplexity"):
        p = reg.get(name)
        assert p.capabilities()["configured"] is False
        with pytest.raises(ProviderNotConfigured):
            p.generate(req())
    p = build_registry({"openai": {"api_key": "k"}}).get("openai")
    assert "model" in p.configured()[1].lower()  # có key nhưng chưa có model ID → vẫn không chạy


def _http(handler):
    return httpx.Client(transport=httpx.MockTransport(handler))


BODY = {"content": "Nhận xét", "issues": [], "evidence_ids": ["E-0001"]}


# ---------------- provider: OpenAI Responses API
def test_openai_adapter():
    seen = {}

    def h(r: httpx.Request):
        seen["url"], seen["auth"], seen["body"] = str(r.url), r.headers["authorization"], json.loads(r.content)
        return httpx.Response(200, json={"output": [{"type": "message", "content": [
            {"type": "output_text", "text": json.dumps(BODY, ensure_ascii=False)}]}],
            "usage": {"input_tokens": 1000, "output_tokens": 200}})
    p = build_registry({"openai": {"api_key": "sk-test", "model": "model-tu-cau-hinh", "price_in": 2, "price_out": 8}}).get("openai")
    p._http = _http(h)
    out = p.generate(req())
    assert seen["url"].endswith("/v1/responses") and seen["auth"] == "Bearer sk-test"
    assert seen["body"]["model"] == "model-tu-cau-hinh" and seen["body"]["text"]["format"]["type"] == "json_object"
    assert out.content == "Nhận xét" and out.evidence_ids == ["E-0001"]
    assert out.usage.input_tokens == 1000 and out.usage.cost_usd == pytest.approx(0.0036) and out.usage.is_estimate


def test_loi_tam_thoi_va_circuit_breaker():
    calls = {"n": 0}

    def h(r):
        calls["n"] += 1
        return httpx.Response(503)
    p = build_registry({"openai": {"api_key": "k", "model": "m"}}).get("openai")
    p._http = _http(h)
    p.retry_attempts = 1
    for _ in range(5):
        with pytest.raises(ProviderTransientError):
            p.generate(req())
    with pytest.raises(CircuitOpenError):
        p.generate(req())
    assert calls["n"] == 5

    p2 = build_registry({"openai": {"api_key": "k", "model": "m"}}).get("openai")
    p2._http = _http(lambda r: httpx.Response(401, json={"error": "bad key"}))
    with pytest.raises(ProviderPermanentError) as e:
        p2.generate(req())
    assert "bad key" not in str(e.value)  # không lộ nội dung phản hồi


# ---------------- Gemini
def test_gemini_adapter_va_research():
    seen = []

    def h(r):
        body = json.loads(r.content)
        seen.append((str(r.url), r.headers.get("x-goog-api-key"), body))
        cand = {"content": {"parts": [{"text": json.dumps(BODY, ensure_ascii=False)}]}}
        if body.get("tools"):
            cand["groundingMetadata"] = {"groundingChunks": [{"web": {"uri": "https://vanban.chinhphu.vn/x", "title": "VB"}}]}
        return httpx.Response(200, json={"candidates": [cand], "usageMetadata": {"promptTokenCount": 10, "candidatesTokenCount": 5}})
    p = build_registry({"gemini": {"api_key": "g-key", "model": "gemini-tu-cau-hinh"}}).get("gemini")
    p._http = _http(h)
    out = p.generate(req())
    assert out.content == "Nhận xét"
    assert seen[0][0].endswith("/v1beta/models/gemini-tu-cau-hinh:generateContent") and seen[0][1] == "g-key"
    res = p.research("quy hoạch", {"envelope": env(Stage.RESEARCH_OFFICIAL)})
    assert res[0]["url"] == "https://vanban.chinhphu.vn/x" and res[0]["confidence"] == "unverified"
    assert seen[1][2]["tools"] == [{"google_search": {}}]


# ---------------- Perplexity
def test_perplexity_adapter_va_search():
    def h(r):
        if r.url.path.endswith("/search"):
            return httpx.Response(200, json={"results": [{"url": "https://example.org/nc", "title": "NC", "snippet": "tóm tắt"}]})
        return httpx.Response(200, json={"choices": [{"message": {"content": json.dumps(BODY, ensure_ascii=False)}}],
                                         "usage": {"prompt_tokens": 7, "completion_tokens": 3}})
    p = build_registry({"perplexity": {"api_key": "p", "model": "pplx-tu-cau-hinh"}}).get("perplexity")
    p._http = _http(h)
    assert p.generate(req()).usage.output_tokens == 3
    assert p.research("đối chứng", {})[0]["url"] == "https://example.org/nc"


# ---------------- Anthropic (SDK chính thức, streaming)
def _sdk_http(handler):
    """SDK anthropic dùng gói httpx2 (không phải httpx)."""
    import httpx2

    def h(r):
        resp = handler(r)
        return httpx2.Response(resp.status_code, content=resp.content, headers=dict(resp.headers))
    return httpx2.Client(transport=httpx2.MockTransport(h))


def _sse(events):
    return "".join(f"event: {e}\ndata: {json.dumps(d, ensure_ascii=False)}\n\n" for e, d in events).encode()


def test_anthropic_adapter_sdk_stream():
    anthropic = pytest.importorskip("anthropic")
    seen = {}
    text = json.dumps(BODY, ensure_ascii=False)

    def h(r):
        seen["body"], seen["path"], seen["key"] = json.loads(r.content), r.url.path, dict(r.headers)
        msg = {"id": "msg_1", "type": "message", "role": "assistant", "model": seen["body"]["model"], "content": [],
               "stop_reason": None, "stop_sequence": None, "usage": {"input_tokens": 50, "output_tokens": 1}}
        events = [("message_start", {"type": "message_start", "message": msg}),
                  ("content_block_start", {"type": "content_block_start", "index": 0, "content_block": {"type": "text", "text": ""}}),
                  ("content_block_delta", {"type": "content_block_delta", "index": 0, "delta": {"type": "text_delta", "text": text}}),
                  ("content_block_stop", {"type": "content_block_stop", "index": 0}),
                  ("message_delta", {"type": "message_delta", "delta": {"stop_reason": "end_turn", "stop_sequence": None},
                                     "usage": {"output_tokens": 40}}),
                  ("message_stop", {"type": "message_stop"})]
        return httpx.Response(200, content=_sse(events), headers={"content-type": "text/event-stream"})
    p = build_registry({"anthropic": {"api_key": "a-key", "model": "claude-tu-cau-hinh"}}).get("anthropic")
    p._sdk = anthropic.Anthropic(api_key="a-key", http_client=_sdk_http(h), max_retries=0)
    out = p.generate(req())
    assert seen["path"] == "/v1/messages" and "a-key" in (seen["key"].get("x-api-key", "") + seen["key"].get("authorization", ""))
    assert seen["body"]["model"] == "claude-tu-cau-hinh" and seen["body"]["stream"] is True
    assert seen["body"]["thinking"] == {"type": "adaptive"} and "budget_tokens" not in json.dumps(seen["body"])
    assert out.content == "Nhận xét" and out.usage.output_tokens == 40


def test_anthropic_tu_choi():
    anthropic = pytest.importorskip("anthropic")

    def h(r):
        msg = {"id": "m", "type": "message", "role": "assistant", "model": "x", "content": [], "stop_reason": None,
               "stop_sequence": None, "usage": {"input_tokens": 1, "output_tokens": 1}}
        return httpx.Response(200, headers={"content-type": "text/event-stream"}, content=_sse([
            ("message_start", {"type": "message_start", "message": msg}),
            ("message_delta", {"type": "message_delta", "delta": {"stop_reason": "refusal", "stop_sequence": None}, "usage": {"output_tokens": 1}}),
            ("message_stop", {"type": "message_stop"})]))
    p = build_registry({"anthropic": {"api_key": "a", "model": "m"}}).get("anthropic")
    p._sdk = anthropic.Anthropic(api_key="a", http_client=_sdk_http(h), max_retries=0)
    with pytest.raises(ProviderPermanentError):
        p.generate(req())
