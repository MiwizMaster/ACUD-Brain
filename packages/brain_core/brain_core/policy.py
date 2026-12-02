"""Chính sách gửi dữ liệu tới provider cloud (SPEC §4: mặc định deny nếu chưa phân loại)."""
from __future__ import annotations

from dataclasses import dataclass

LOCAL_PROVIDERS = {"mock", "local"}
CLASSIFICATIONS = ("unclassified", "public", "internal", "restricted")


@dataclass(frozen=True)
class SourcePolicy:
    source_key: str
    classification: str
    allowed_providers: frozenset[str]


def may_send(policy: SourcePolicy, provider: str) -> tuple[bool, str]:
    if provider in LOCAL_PROVIDERS:
        return True, "provider cục bộ"
    if policy.classification == "unclassified":
        return False, "nguồn chưa phân loại: mặc định từ chối gửi cloud"
    if policy.classification == "restricted":
        return False, "nguồn hạn chế: không gửi cloud"
    if provider not in policy.allowed_providers:
        return False, f"nguồn chưa được phép gửi tới {provider}"
    return True, "được phép"


def filter_context(policies: list[SourcePolicy], provider: str) -> tuple[list[str], list[tuple[str, str]]]:
    allowed, denied = [], []
    for p in policies:
        ok, why = may_send(p, provider)
        (allowed.append(p.source_key) if ok else denied.append((p.source_key, why)))
    return allowed, denied
