"""Hợp đồng tác vụ (SPEC §7): task envelope, output, review issue, approval, event.

Mọi output của model được validate bằng các schema này. project_id KHÔNG bao giờ
lấy từ output của model — hệ thống tự gán từ envelope.
"""
from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class JobStatus(str, Enum):
    READY = "READY"
    RUNNING = "RUNNING"
    WAITING_INPUT = "WAITING_INPUT"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"
    SUCCEEDED = "SUCCEEDED"


class SectionStatus(str, Enum):
    DRAFT = "DRAFT"
    IN_REVIEW = "IN_REVIEW"
    NEEDS_REVISION = "NEEDS_REVISION"
    NEEDS_DECISION = "NEEDS_DECISION"
    APPROVED = "APPROVED"
    STALE = "STALE"


class Severity(str, Enum):
    BLOCKER = "BLOCKER"
    MAJOR = "MAJOR"
    MINOR = "MINOR"


class Stage(str, Enum):
    RESEARCH_OFFICIAL = "research_official"      # Gemini
    RESEARCH_STUDIES = "research_studies"        # Perplexity
    DRAFT = "draft"                              # OpenAI
    REVIEW_CONTENT = "review_content"            # Claude
    VISUAL = "visual"                            # Gemini
    CALC = "calc"                                # Claude thiết kế, sandbox chạy
    MACHINE_CHECK = "machine_check"              # local
    REVIEW_CONSOLIDATED = "review_consolidated"  # Claude
    REVISE = "revise"                            # OpenAI
    RECHECK = "recheck"                          # Claude + local
    PROPOSE = "propose"                          # GPT & Claude độc lập
    SPATIAL_CHECK = "spatial_check"              # Gemini
    COUNTER_EVIDENCE = "counter_evidence"        # Perplexity
    CHAT = "chat"


class Budget(BaseModel):
    max_usd: float = 0.0
    reserved_usd: float = 0.0


class TaskEnvelope(BaseModel):
    model_config = ConfigDict(use_enum_values=True)

    project_id: UUID
    section_id: UUID | None = None
    task_id: UUID
    stage: Stage
    dependencies: list[UUID] = Field(default_factory=list)
    snapshot_id: UUID | None = None
    base_revision: UUID | None = None
    role_id: str
    provider: str
    input_artifact_ids: list[UUID] = Field(default_factory=list)
    expected_outputs: list[str] = Field(default_factory=list)
    prompt_version: str
    attempt: int = 1
    budget: Budget = Field(default_factory=Budget)
    deadline: datetime | None = None
    idempotency_key: str


class Usage(BaseModel):
    input_tokens: int = 0
    output_tokens: int = 0
    cost_usd: float = 0.0
    is_estimate: bool = True


class TaskOutput(BaseModel):
    """Output chuẩn hoá từ provider. Không có project_id: hệ thống tự gán."""
    model_config = ConfigDict(extra="forbid")

    task_id: UUID
    snapshot_id: UUID | None = None
    base_revision: UUID | None = None
    artifact_type: str
    content: str = ""
    data: dict[str, Any] = Field(default_factory=dict)
    content_hash: str = ""
    evidence_ids: list[str] = Field(default_factory=list)
    assumptions: list[str] = Field(default_factory=list)
    unresolved: list[str] = Field(default_factory=list)
    usage: Usage = Field(default_factory=Usage)
    model: str = ""
    status: Literal["ok", "partial", "refused", "error"] = "ok"


class ReviewIssueOut(BaseModel):
    model_config = ConfigDict(extra="ignore")

    id: str
    severity: Severity
    claim_id: str | None = None
    locator: str = ""
    evidence_ids: list[str] = Field(default_factory=list)
    rationale: str
    suggested_fix: str = ""
    fix_replace: list[list[str]] = Field(default_factory=list)  # [[cũ, mới], ...] máy áp được
    acceptance_test: str = ""
    status: str = "OPEN"


class IssueResponseOut(BaseModel):
    issue_id: str
    response: Literal["accept", "partial", "reserve"]
    note: str = ""


class ApprovalRecord(BaseModel):
    actor: UUID
    exact_revision: UUID
    hash: str
    snapshot_id: UUID | None
    decision: Literal["approve", "reject", "request_changes", "choose"]
    comment: str = ""
    timestamp: datetime


class EventOut(BaseModel):
    event_id: UUID
    project_id: UUID
    type: str
    payload: dict[str, Any]
    created_at: datetime
