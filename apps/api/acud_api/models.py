"""Mô hình dữ liệu (SPEC §8). UUID, timestamp UTC, project_id bắt buộc cho dữ liệu nghiệp vụ,
FK composite (project_id, id) để chặn liên kết chéo dự án ở tầng DB."""
from __future__ import annotations

import uuid
from datetime import datetime, timezone

from geoalchemy2 import Geometry
from pgvector.sqlalchemy import Vector
from sqlalchemy import (BigInteger, Boolean, CheckConstraint, Column, Date, DateTime,
                        ForeignKey, ForeignKeyConstraint, Index, Integer, Numeric, String, Text,
                        UniqueConstraint, Computed, Identity)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, TSVECTOR, UUID
from sqlalchemy.orm import DeclarativeBase


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    pass


def pk():
    return Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)


def ts(nullable=False, default=True):
    return Column(DateTime(timezone=True), nullable=nullable, default=utcnow if default else None)


def proj():
    return Column(UUID(as_uuid=True), ForeignKey("projects.id", ondelete="RESTRICT"), nullable=False, index=True)


def pfk(cols, target, ondelete="RESTRICT"):
    """FK composite theo dự án: (project_id, col) -> (target.project_id, target.id)."""
    return ForeignKeyConstraint(["project_id", cols], [f"{target}.project_id", f"{target}.id"], ondelete=ondelete)


def puniq(name):
    return UniqueConstraint("project_id", "id", name=f"uq_{name}_project_id")


# ---------------------------------------------------------------- người dùng & quyền
class Role(Base):
    __tablename__ = "roles"
    code = Column(String(32), primary_key=True)
    name_vi = Column(String(120), nullable=False)
    scope = Column(String(16), nullable=False)  # system | project
    description = Column(Text, default="")


class User(Base):
    __tablename__ = "users"
    id = pk()
    email = Column(String(254), nullable=False, unique=True)
    full_name = Column(String(200), nullable=False)
    password_hash = Column(String(255), nullable=False)
    system_role = Column(String(32), ForeignKey("roles.code"), nullable=True)  # system_admin | company_admin
    is_active = Column(Boolean, nullable=False, default=True)
    failed_logins = Column(Integer, nullable=False, default=0)
    locked_until = Column(DateTime(timezone=True))
    created_at = ts()


class UserSession(Base):
    __tablename__ = "user_sessions"
    id = Column(String(64), primary_key=True)  # sha256 của token
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    csrf_token = Column(String(64), nullable=False)
    created_at = ts()
    expires_at = Column(DateTime(timezone=True), nullable=False)
    ip = Column(String(64))
    user_agent = Column(String(300))


class Project(Base):
    __tablename__ = "projects"
    id = pk()
    code = Column(String(40), nullable=False, unique=True)
    name = Column(String(300), nullable=False)
    profile_code = Column(String(40), ForeignKey("profiles.code"), nullable=False)
    plan_type = Column(String(120), default="")       # loại quy hoạch
    plan_level = Column(String(120), default="")      # cấp độ
    mode = Column(String(20), default="lap_moi")      # lap_moi | dieu_chinh
    approved_task_ref = Column(Text, default="")      # nhiệm vụ được duyệt
    map_scale = Column(String(40), default="")
    base_year = Column(Integer)
    target_year = Column(Integer)
    legal_date = Column(Date, nullable=False)         # ngày áp dụng pháp lý
    boundary_name = Column(String(200), default="")
    boundary_id = Column(UUID(as_uuid=True))          # ranh chính thức (boundaries.id)
    drive_folder_id = Column(String(200), default="")
    git_repo = Column(String(300), default="")
    status = Column(String(20), nullable=False, default="ACTIVE")
    outline_status = Column(String(20), nullable=False, default="DRAFT")  # DRAFT | APPROVED
    active_snapshot_id = Column(UUID(as_uuid=True))
    auto_revision_limit = Column(Integer, nullable=False, default=2)
    paused = Column(Boolean, nullable=False, default=False)
    is_demo = Column(Boolean, nullable=False, default=False)  # dữ liệu minh hoạ (acud-api demo-seed), không phải hồ sơ thật
    created_by = Column(UUID(as_uuid=True), ForeignKey("users.id"))
    created_at = ts()
    version = Column(Integer, nullable=False, default=1)


class Membership(Base):
    __tablename__ = "memberships"
    id = pk()
    project_id = proj()
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    role_code = Column(String(32), ForeignKey("roles.code"), nullable=False)
    created_at = ts()
    __table_args__ = (UniqueConstraint("project_id", "user_id"),)


class Profile(Base):
    __tablename__ = "profiles"
    code = Column(String(40), primary_key=True)
    name = Column(String(200), nullable=False)
    version = Column(String(40), nullable=False)
    content_md = Column(Text, default="")
    template = Column(JSONB, nullable=False, default=dict)


# ---------------------------------------------------------------- đề cương
class OutlineNode(Base):
    __tablename__ = "outline_nodes"
    id = pk()
    project_id = proj()
    parent_id = Column(UUID(as_uuid=True))
    code = Column(String(40), nullable=False)
    title = Column(String(400), nullable=False)
    kind = Column(String(20), nullable=False, default="khac")
    order_idx = Column(Integer, nullable=False, default=0)
    role_code = Column(String(60))
    owner_id = Column(UUID(as_uuid=True), ForeignKey("users.id"))
    reviewer_id = Column(UUID(as_uuid=True), ForeignKey("users.id"))
    deadline = Column(Date)
    required = Column(Boolean, nullable=False, default=True)
    status = Column(String(20), nullable=False, default="DRAFT")
    current_revision_id = Column(UUID(as_uuid=True))
    approved_revision_id = Column(UUID(as_uuid=True))
    revision_rounds = Column(Integer, nullable=False, default=0)
    requires_decision = Column(Boolean, nullable=False, default=False)
    decision_id = Column(UUID(as_uuid=True))
    version = Column(Integer, nullable=False, default=1)
    __table_args__ = (UniqueConstraint("project_id", "code"), puniq("outline_nodes"))


class Requirement(Base):
    __tablename__ = "requirements"
    id = pk()
    project_id = proj()
    code = Column(String(40), nullable=False)
    group_name = Column(String(200), default="")
    text = Column(Text, nullable=False)
    basis = Column(Text, default="")
    applicable = Column(Boolean, nullable=False, default=True)
    reason = Column(Text, default="")
    outline_node_id = Column(UUID(as_uuid=True))
    product_ref = Column(String(200), default="")
    checker_id = Column(UUID(as_uuid=True), ForeignKey("users.id"))
    status = Column(String(20), nullable=False, default="OPEN")
    __table_args__ = (UniqueConstraint("project_id", "code"), pfk("outline_node_id", "outline_nodes"))


class Dependency(Base):
    __tablename__ = "dependencies"
    id = pk()
    project_id = proj()
    node_id = Column(UUID(as_uuid=True), nullable=False)        # mục phụ thuộc
    depends_on_id = Column(UUID(as_uuid=True), nullable=False)  # mục phải xong trước
    __table_args__ = (UniqueConstraint("node_id", "depends_on_id"),
                      pfk("node_id", "outline_nodes", "CASCADE"), pfk("depends_on_id", "outline_nodes", "CASCADE"))


# ---------------------------------------------------------------- nguồn & bằng chứng
class Source(Base):
    __tablename__ = "sources"
    id = pk()
    project_id = proj()
    code = Column(String(40), nullable=False)
    title = Column(String(500), nullable=False)
    doc_type = Column(String(30), nullable=False, default="khac")  # phap_ly|thong_ke|quy_hoach|khao_sat|nghien_cuu|gis|khac
    publisher = Column(String(300), default="")
    url = Column(Text, default="")
    classification = Column(String(20), nullable=False, default="unclassified")
    allowed_providers = Column(ARRAY(String), nullable=False, default=list)
    status = Column(String(20), nullable=False, default="active")  # candidate|active|tombstoned
    origin = Column(String(20), nullable=False, default="upload")  # upload|research|drive
    effective_from = Column(Date)
    effective_to = Column(Date)
    rights = Column(String(60), default="")
    created_by = Column(UUID(as_uuid=True), ForeignKey("users.id"))
    created_at = ts()
    __table_args__ = (UniqueConstraint("project_id", "code"), puniq("sources"),
                      CheckConstraint("classification in ('unclassified','public','internal','restricted')"))


class SourceVersion(Base):
    __tablename__ = "source_versions"
    id = pk()
    project_id = proj()
    source_id = Column(UUID(as_uuid=True), nullable=False)
    version_no = Column(Integer, nullable=False)
    sha256 = Column(String(64), nullable=False)
    size = Column(BigInteger, nullable=False)
    mime = Column(String(120), default="")
    filename = Column(String(255), nullable=False)
    storage_key = Column(String(200), nullable=False)
    parse_status = Column(String(20), nullable=False, default="pending")  # pending|parsed|needs_ocr|manual|failed
    ocr = Column(Boolean, nullable=False, default=False)
    ocr_confidence = Column(Numeric(5, 2))
    injection_flags = Column(ARRAY(String), nullable=False, default=list)
    status = Column(String(20), nullable=False, default="pending")  # pending|verified|rejected
    verified_by = Column(UUID(as_uuid=True), ForeignKey("users.id"))
    verified_at = Column(DateTime(timezone=True))
    drive_file_id = Column(String(200))
    drive_revision = Column(String(200))
    created_at = ts()
    __table_args__ = (UniqueConstraint("project_id", "source_id", "version_no"),
                      UniqueConstraint("project_id", "sha256", name="uq_source_versions_project_sha"),
                      puniq("source_versions"), pfk("source_id", "sources"))


class Evidence(Base):
    __tablename__ = "evidence"
    id = pk()
    project_id = proj()
    code = Column(String(40), nullable=False)
    source_version_id = Column(UUID(as_uuid=True), nullable=False)
    locator = Column(JSONB, nullable=False, default=dict)  # page/paragraph/sheet/cell/line/layer/feature
    excerpt = Column(Text, nullable=False)
    checksum = Column(String(64), nullable=False)
    status = Column(String(20), nullable=False, default="candidate")  # candidate|verified|rejected
    verified_by = Column(UUID(as_uuid=True), ForeignKey("users.id"))
    verified_at = Column(DateTime(timezone=True))
    created_by = Column(UUID(as_uuid=True), ForeignKey("users.id"))
    created_at = ts()
    __table_args__ = (UniqueConstraint("project_id", "code"), puniq("evidence"), pfk("source_version_id", "source_versions"))


class Chunk(Base):
    __tablename__ = "chunks"
    id = pk()
    project_id = proj()
    source_version_id = Column(UUID(as_uuid=True), nullable=False)
    locator = Column(JSONB, nullable=False, default=dict)
    text = Column(Text, nullable=False)
    tsv = Column(TSVECTOR, Computed("to_tsvector('simple', immutable_unaccent(text))", persisted=True))
    embedding = Column(Vector(256))
    __table_args__ = (pfk("source_version_id", "source_versions", "CASCADE"),
                      Index("ix_chunks_tsv", "tsv", postgresql_using="gin"))


class Boundary(Base):
    __tablename__ = "boundaries"
    id = pk()
    project_id = proj()
    name = Column(String(200), nullable=False)
    version = Column(String(40), nullable=False, default="v1")
    crs = Column(String(40), nullable=False, default="EPSG:4326")
    geom = Column(Geometry("MULTIPOLYGON", srid=4326))
    area_m2 = Column(Numeric(18, 2))
    source_version_id = Column(UUID(as_uuid=True))
    created_at = ts()
    __table_args__ = (UniqueConstraint("project_id", "name", "version"), puniq("boundaries"))


class Metric(Base):
    __tablename__ = "metrics"
    id = pk()
    project_id = proj()
    code = Column(String(80), nullable=False)
    definition = Column(Text, nullable=False)
    value = Column(Numeric(24, 6), nullable=False)
    raw_text = Column(String(80), default="")
    unit = Column(String(40), nullable=False)
    period = Column(String(40), nullable=False)
    boundary_id = Column(UUID(as_uuid=True))
    evidence_id = Column(UUID(as_uuid=True))
    kind = Column(String(20), nullable=False, default="observed")  # observed|assumption|forecast|target|calculated
    verification = Column(String(20), nullable=False, default="unverified")  # unverified|verified|disputed|needs_manual
    ocr_flag = Column(Boolean, nullable=False, default=False)
    conflict_group = Column(String(80))
    verified_by = Column(UUID(as_uuid=True), ForeignKey("users.id"))
    section_codes = Column(ARRAY(String), nullable=False, default=list)  # rỗng = dùng chung mọi mục
    calc = Column(JSONB)  # công thức, input/output, code hash cho chỉ tiêu tính toán
    notes = Column(Text, default="")
    created_at = ts()
    __table_args__ = (puniq("metrics"), pfk("evidence_id", "evidence"), pfk("boundary_id", "boundaries"),
                      CheckConstraint("kind in ('observed','assumption','forecast','target','calculated')"))


class GisLayer(Base):
    __tablename__ = "gis_layers"
    id = pk()
    project_id = proj()
    code = Column(String(60), nullable=False)
    name = Column(String(200), nullable=False)
    crs = Column(String(40), nullable=False)
    boundary_id = Column(UUID(as_uuid=True))
    source_version_id = Column(UUID(as_uuid=True))
    feature_count = Column(Integer, default=0)
    geom = Column(Geometry("GEOMETRY", srid=4326))
    validation = Column(JSONB, default=dict)
    status = Column(String(20), nullable=False, default="registered")
    created_at = ts()
    __table_args__ = (UniqueConstraint("project_id", "code"),)


class Assumption(Base):
    __tablename__ = "assumptions"
    id = pk()
    project_id = proj()
    code = Column(String(40), nullable=False)
    statement = Column(Text, nullable=False)
    value = Column(String(80), default="")
    unit = Column(String(40), default="")
    rationale = Column(Text, default="")
    status = Column(String(20), nullable=False, default="proposed")
    approved_by = Column(UUID(as_uuid=True), ForeignKey("users.id"))
    __table_args__ = (UniqueConstraint("project_id", "code"), puniq("assumptions"))


class Snapshot(Base):
    __tablename__ = "snapshots"
    id = pk()
    project_id = proj()
    code = Column(String(40), nullable=False)
    hash = Column(String(64), nullable=False)
    note = Column(Text, default="")
    locked_by = Column(UUID(as_uuid=True), ForeignKey("users.id"))
    locked_at = ts()
    __table_args__ = (UniqueConstraint("project_id", "code"), puniq("snapshots"))


class SnapshotItem(Base):
    __tablename__ = "snapshot_items"
    id = pk()
    project_id = proj()
    snapshot_id = Column(UUID(as_uuid=True), nullable=False)
    item_type = Column(String(30), nullable=False)  # source_version|evidence|metric|assumption|boundary
    item_id = Column(UUID(as_uuid=True), nullable=False)
    item_hash = Column(String(64), nullable=False)
    __table_args__ = (UniqueConstraint("snapshot_id", "item_type", "item_id"), pfk("snapshot_id", "snapshots", "CASCADE"))


# ---------------------------------------------------------------- agent & tác vụ
class AgentProfile(Base):
    __tablename__ = "agent_profiles"
    id = pk()
    code = Column(String(60), nullable=False, unique=True)
    name = Column(String(200), nullable=False)
    kind = Column(String(20), nullable=False)  # business|provider
    about_md = Column(Text, nullable=False)
    version = Column(Integer, nullable=False, default=1)
    approved_by = Column(UUID(as_uuid=True), ForeignKey("users.id"))
    provider = Column(String(40), nullable=False, default="mock:openai")  # ánh xạ model: openai|anthropic|gemini|perplexity|mock:<persona>
    model = Column(String(120), default="")
    updated_at = ts()


class ExpertKnowledge(Base):
    """Tri thức học từ chuyên gia thực tế cho một vai trò AI: văn phong, cách tư duy, bài học, checklist, ví dụ.
    Chỉ mục đã duyệt (approved) mới được đưa vào prompt của vai trò. Không gắn dự án: là tri thức chung của ACUD."""
    __tablename__ = "expert_knowledge"
    id = pk()
    role_code = Column(String(60), ForeignKey("agent_profiles.code", ondelete="CASCADE"), nullable=False, index=True)
    kind = Column(String(20), nullable=False)  # van_phong|tu_duy|bai_hoc|checklist|vi_du|thuat_ngu
    title = Column(String(300), nullable=False)
    content = Column(Text, nullable=False)
    source_person = Column(String(200), nullable=False, default="")  # chuyên gia đóng góp
    source_note = Column(String(500), nullable=False, default="")    # bối cảnh: dự án cũ, buổi phỏng vấn, tài liệu...
    status = Column(String(20), nullable=False, default="proposed")  # proposed|approved|retired
    is_demo = Column(Boolean, nullable=False, default=False)
    created_by = Column(UUID(as_uuid=True), ForeignKey("users.id"))
    approved_by = Column(UUID(as_uuid=True), ForeignKey("users.id"))
    approved_at = ts(nullable=True, default=False)
    created_at = ts()
    __table_args__ = (CheckConstraint("kind in ('van_phong','tu_duy','bai_hoc','checklist','vi_du','thuat_ngu')"),
                      CheckConstraint("status in ('proposed','approved','retired')"))


class StageMapping(Base):
    """Ánh xạ công đoạn -> provider (Quản trị > model mapping)."""
    __tablename__ = "stage_mappings"
    stage = Column(String(40), primary_key=True)
    provider = Column(String(40), nullable=False)
    allow_fallback_to = Column(String(40))  # None = không tự chuyển provider
    updated_at = ts()


class PromptVersion(Base):
    __tablename__ = "prompt_versions"
    id = pk()
    code = Column(String(80), nullable=False)
    version = Column(Integer, nullable=False)
    content = Column(Text, nullable=False)
    sha256 = Column(String(64), nullable=False)
    created_at = ts()
    __table_args__ = (UniqueConstraint("code", "version"),)


class Task(Base):
    __tablename__ = "tasks"
    id = pk()
    project_id = proj()
    section_id = Column(UUID(as_uuid=True))
    pipeline_id = Column(UUID(as_uuid=True), index=True)
    stage = Column(String(40), nullable=False)
    status = Column(String(20), nullable=False, default="READY")
    depends_on = Column(ARRAY(UUID(as_uuid=True)), nullable=False, default=list)
    snapshot_id = Column(UUID(as_uuid=True))
    base_revision_id = Column(UUID(as_uuid=True))
    role_code = Column(String(60), nullable=False)
    provider = Column(String(40), nullable=False)
    input_artifact_ids = Column(ARRAY(UUID(as_uuid=True)), nullable=False, default=list)
    expected_outputs = Column(JSONB, nullable=False, default=list)
    prompt_version_id = Column(UUID(as_uuid=True))
    params = Column(JSONB, nullable=False, default=dict)
    round = Column(Integer, nullable=False, default=0)
    attempt = Column(Integer, nullable=False, default=0)
    max_attempts = Column(Integer, nullable=False, default=3)
    budget_reserved = Column(Numeric(12, 6), nullable=False, default=0)
    deadline = Column(DateTime(timezone=True))
    idempotency_key = Column(String(200), nullable=False)
    lease_owner = Column(String(120))
    lease_expires_at = Column(DateTime(timezone=True))
    heartbeat_at = Column(DateTime(timezone=True))
    error = Column(Text)
    result_artifact_id = Column(UUID(as_uuid=True))
    created_by = Column(UUID(as_uuid=True), ForeignKey("users.id"))
    created_at = ts()
    finished_at = Column(DateTime(timezone=True))
    __table_args__ = (UniqueConstraint("project_id", "idempotency_key"), puniq("tasks"),
                      pfk("section_id", "outline_nodes"),
                      Index("ix_tasks_status", "status", "lease_expires_at"),
                      CheckConstraint("status in ('READY','RUNNING','WAITING_INPUT','FAILED','CANCELLED','SUCCEEDED')"))


class JobAttempt(Base):
    __tablename__ = "job_attempts"
    id = pk()
    project_id = proj()
    task_id = Column(UUID(as_uuid=True), nullable=False, index=True)
    attempt = Column(Integer, nullable=False)
    worker = Column(String(120))
    started_at = ts()
    finished_at = Column(DateTime(timezone=True))
    status = Column(String(20), nullable=False, default="RUNNING")
    error = Column(Text)
    late = Column(Boolean, nullable=False, default=False)
    __table_args__ = (pfk("task_id", "tasks", "CASCADE"),)


class Artifact(Base):
    __tablename__ = "artifacts"
    id = pk()
    project_id = proj()
    task_id = Column(UUID(as_uuid=True))
    artifact_type = Column(String(40), nullable=False)
    content = Column(Text, default="")
    data = Column(JSONB, nullable=False, default=dict)
    content_hash = Column(String(64), nullable=False)
    evidence_codes = Column(ARRAY(String), nullable=False, default=list)
    assumptions = Column(JSONB, nullable=False, default=list)
    unresolved = Column(JSONB, nullable=False, default=list)
    provider = Column(String(40), default="")
    model = Column(String(120), default="")
    prompt_hash = Column(String(64), default="")
    snapshot_id = Column(UUID(as_uuid=True))
    base_revision_id = Column(UUID(as_uuid=True))
    status = Column(String(20), nullable=False, default="accepted")  # accepted|late|superseded
    created_at = ts()
    __table_args__ = (puniq("artifacts"), pfk("task_id", "tasks"))


class SectionRevision(Base):
    __tablename__ = "section_revisions"
    id = pk()
    project_id = proj()
    section_id = Column(UUID(as_uuid=True), nullable=False)
    revision_no = Column(Integer, nullable=False)
    parent_revision_id = Column(UUID(as_uuid=True))
    content_md = Column(Text, nullable=False)
    content_hash = Column(String(64), nullable=False)
    snapshot_id = Column(UUID(as_uuid=True))
    author_type = Column(String(10), nullable=False)  # ai|human
    author_id = Column(UUID(as_uuid=True), ForeignKey("users.id"))
    task_id = Column(UUID(as_uuid=True))
    model = Column(String(120), default="")
    prompt_hash = Column(String(64), default="")
    evidence_codes = Column(ARRAY(String), nullable=False, default=list)
    note = Column(Text, default="")
    created_at = ts()
    __table_args__ = (UniqueConstraint("section_id", "revision_no"), puniq("section_revisions"),
                      pfk("section_id", "outline_nodes"))


class Visual(Base):
    __tablename__ = "visuals"
    id = pk()
    project_id = proj()
    section_id = Column(UUID(as_uuid=True), nullable=False)
    revision_id = Column(UUID(as_uuid=True))
    code = Column(String(40), nullable=False)
    spec = Column(JSONB, nullable=False, default=dict)
    status = Column(String(20), nullable=False, default="proposed")
    __table_args__ = (pfk("section_id", "outline_nodes"),)


class ReviewIssue(Base):
    __tablename__ = "review_issues"
    id = pk()
    project_id = proj()
    section_id = Column(UUID(as_uuid=True), nullable=False)
    revision_id = Column(UUID(as_uuid=True), nullable=False)
    code = Column(String(40), nullable=False)
    severity = Column(String(10), nullable=False)
    claim_id = Column(String(80))
    locator = Column(Text, default="")
    evidence_codes = Column(ARRAY(String), nullable=False, default=list)
    rationale = Column(Text, nullable=False)
    suggested_fix = Column(Text, default="")
    fix_replace = Column(JSONB, nullable=False, default=list)
    acceptance_test = Column(Text, default="")
    status = Column(String(20), nullable=False, default="OPEN")  # OPEN|RESPONDED|CLOSED|REOPENED|ESCALATED|WONTFIX
    origin = Column(String(20), nullable=False, default="ai")  # ai|machine|human
    reviewer_id = Column(UUID(as_uuid=True), ForeignKey("users.id"))
    closed_revision_id = Column(UUID(as_uuid=True))
    created_at = ts()
    __table_args__ = (puniq("review_issues"), pfk("revision_id", "section_revisions"),
                      CheckConstraint("severity in ('BLOCKER','MAJOR','MINOR')"))


class IssueResponse(Base):
    __tablename__ = "issue_responses"
    id = pk()
    project_id = proj()
    issue_id = Column(UUID(as_uuid=True), nullable=False)
    revision_id = Column(UUID(as_uuid=True))
    response = Column(String(20), nullable=False)  # accept|partial|reserve
    note = Column(Text, default="")
    lead_decision = Column(Text, default="")
    actor_type = Column(String(10), nullable=False, default="ai")
    actor_id = Column(UUID(as_uuid=True), ForeignKey("users.id"))
    created_at = ts()
    __table_args__ = (pfk("issue_id", "review_issues", "CASCADE"),)


# ---------------------------------------------------------------- định hướng
class Alternative(Base):
    __tablename__ = "alternatives"
    id = pk()
    project_id = proj()
    question_code = Column(String(40), nullable=False)
    question = Column(Text, nullable=False)
    section_id = Column(UUID(as_uuid=True))
    code = Column(String(40), nullable=False)
    title = Column(String(300), nullable=False)
    content = Column(JSONB, nullable=False, default=dict)
    proposer = Column(String(60), nullable=False)
    task_id = Column(UUID(as_uuid=True))
    blockers = Column(ARRAY(String), nullable=False, default=list)
    created_at = ts()
    __table_args__ = (UniqueConstraint("project_id", "question_code", "code"), puniq("alternatives"))


class Score(Base):
    __tablename__ = "scores"
    id = pk()
    project_id = proj()
    alternative_id = Column(UUID(as_uuid=True), nullable=False)
    scorer_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    criterion = Column(String(40), nullable=False)
    level = Column(Integer, nullable=False)
    rationale = Column(Text, default="")
    evidence_codes = Column(ARRAY(String), nullable=False, default=list)
    created_at = ts()
    __table_args__ = (UniqueConstraint("alternative_id", "scorer_id", "criterion"),
                      pfk("alternative_id", "alternatives", "CASCADE"),
                      CheckConstraint("level between 0 and 4"))


class Decision(Base):
    __tablename__ = "decisions"
    id = pk()
    project_id = proj()
    code = Column(String(40), nullable=False)
    kind = Column(String(30), nullable=False)  # outline|snapshot|alternative|section|release|exception|budget|issue
    target_type = Column(String(40), nullable=False)
    target_id = Column(UUID(as_uuid=True), nullable=False)
    exact_revision_id = Column(UUID(as_uuid=True))
    hash = Column(String(64))
    snapshot_id = Column(UUID(as_uuid=True))
    decision = Column(String(20), nullable=False)
    comment = Column(Text, default="")
    actor_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    created_at = ts()
    __table_args__ = (UniqueConstraint("project_id", "code"), puniq("decisions"))


# ---------------------------------------------------------------- phát hành
class Release(Base):
    __tablename__ = "releases"
    id = pk()
    project_id = proj()
    code = Column(String(40), nullable=False)
    status = Column(String(20), nullable=False, default="ASSEMBLED")  # ASSEMBLED|BLOCKED|APPROVED|EXPORTED|STALE
    hash = Column(String(64), nullable=False)
    snapshot_id = Column(UUID(as_uuid=True))
    gate_report = Column(JSONB, nullable=False, default=dict)
    manifest = Column(JSONB, nullable=False, default=dict)
    approved_decision_id = Column(UUID(as_uuid=True))
    created_by = Column(UUID(as_uuid=True), ForeignKey("users.id"))
    created_at = ts()
    __table_args__ = (UniqueConstraint("project_id", "code"), puniq("releases"))


class ReleaseItem(Base):
    __tablename__ = "release_items"
    id = pk()
    project_id = proj()
    release_id = Column(UUID(as_uuid=True), nullable=False)
    section_id = Column(UUID(as_uuid=True), nullable=False)
    revision_id = Column(UUID(as_uuid=True), nullable=False)
    content_hash = Column(String(64), nullable=False)
    __table_args__ = (pfk("release_id", "releases", "CASCADE"), pfk("revision_id", "section_revisions"))


class ExportFile(Base):
    __tablename__ = "export_files"
    id = pk()
    project_id = proj()
    release_id = Column(UUID(as_uuid=True), nullable=False)
    kind = Column(String(20), nullable=False)  # docx|pdf|xlsx|manifest|zip
    filename = Column(String(255), nullable=False)
    sha256 = Column(String(64), nullable=False)
    storage_key = Column(String(200), nullable=False)
    official = Column(Boolean, nullable=False, default=False)
    created_at = ts()
    __table_args__ = (pfk("release_id", "releases", "CASCADE"),)


# ---------------------------------------------------------------- sự kiện, đồng bộ, ngân sách, audit
class Event(Base):
    __tablename__ = "events"
    id = pk()
    project_id = proj()
    seq = Column(BigInteger, Identity(always=True), nullable=False, unique=True)  # thứ tự cho polling/SSE
    type = Column(String(60), nullable=False)
    payload = Column(JSONB, nullable=False, default=dict)
    created_at = ts()


class Outbox(Base):
    __tablename__ = "outbox"
    id = pk()
    project_id = proj()
    event_id = Column(UUID(as_uuid=True), nullable=False)
    consumer = Column(String(40), nullable=False)  # git|drive|notify
    status = Column(String(20), nullable=False, default="pending")  # pending|done|failed|conflict
    attempts = Column(Integer, nullable=False, default=0)
    last_error = Column(Text)
    next_attempt_at = ts()
    created_at = ts()
    __table_args__ = (UniqueConstraint("event_id", "consumer"),)


class ProcessedEvent(Base):
    __tablename__ = "processed_events"
    consumer = Column(String(40), primary_key=True)
    event_id = Column(UUID(as_uuid=True), primary_key=True)
    processed_at = ts()


class ConnectorState(Base):
    __tablename__ = "connector_state"
    id = pk()
    project_id = Column(UUID(as_uuid=True), ForeignKey("projects.id"))
    connector = Column(String(40), nullable=False)
    config = Column(JSONB, nullable=False, default=dict)  # không chứa secret
    cursor = Column(Text)
    status = Column(String(20), nullable=False, default="idle")
    last_sync_at = Column(DateTime(timezone=True))
    last_error = Column(Text)
    __table_args__ = (UniqueConstraint("project_id", "connector"),)


class InboxItem(Base):
    """Bản chỉnh ngoài hệ thống / xung đột đồng bộ chờ đối chiếu — không ghi đè bản duyệt."""
    __tablename__ = "inbox_items"
    id = pk()
    project_id = proj()
    origin = Column(String(20), nullable=False)  # drive|git
    ref = Column(Text, nullable=False)
    kind = Column(String(30), nullable=False)  # external_edit|conflict|deleted
    detail = Column(JSONB, nullable=False, default=dict)
    status = Column(String(20), nullable=False, default="open")
    created_at = ts()


class Budget(Base):
    __tablename__ = "budgets"
    project_id = Column(UUID(as_uuid=True), ForeignKey("projects.id"), primary_key=True)
    limit_usd = Column(Numeric(12, 4), nullable=False)
    reserved_usd = Column(Numeric(12, 6), nullable=False, default=0)
    spent_estimated_usd = Column(Numeric(12, 6), nullable=False, default=0)
    spent_actual_usd = Column(Numeric(12, 6), nullable=False, default=0)
    __table_args__ = (CheckConstraint("reserved_usd >= 0"),)


class Usage(Base):
    __tablename__ = "usage"
    id = pk()
    project_id = proj()
    task_id = Column(UUID(as_uuid=True))
    provider = Column(String(40), nullable=False)
    model = Column(String(120), default="")
    input_tokens = Column(Integer, nullable=False, default=0)
    output_tokens = Column(Integer, nullable=False, default=0)
    cost_usd = Column(Numeric(12, 6), nullable=False, default=0)
    is_estimate = Column(Boolean, nullable=False, default=True)
    created_at = ts()


class Audit(Base):
    """Append-only (trigger chặn UPDATE/DELETE), chuỗi hash để phát hiện sửa đổi."""
    __tablename__ = "audit"
    id = Column(BigInteger, primary_key=True, autoincrement=True)
    ts = Column(DateTime(timezone=True), nullable=False, default=utcnow)
    actor_id = Column(UUID(as_uuid=True))
    actor_label = Column(String(120), default="")
    action = Column(String(80), nullable=False)
    project_id = Column(UUID(as_uuid=True))
    target_type = Column(String(40))
    target_id = Column(String(80))
    before_hash = Column(String(64))
    after_hash = Column(String(64))
    detail = Column(JSONB, nullable=False, default=dict)
    prev_hash = Column(String(64))
    row_hash = Column(String(64), nullable=False)


class Notification(Base):
    __tablename__ = "notifications"
    id = pk()
    project_id = proj()
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    event_id = Column(UUID(as_uuid=True), nullable=False)
    title = Column(String(300), nullable=False)
    body = Column(Text, default="")
    link = Column(String(300), default="")
    read_at = Column(DateTime(timezone=True))
    created_at = ts()
    __table_args__ = (UniqueConstraint("user_id", "event_id"),)


class UploadSession(Base):
    """Upload chia khúc, nối lại được khi mất mạng. Chỉ tạo source khi đủ byte và đúng SHA-256."""
    __tablename__ = "upload_sessions"
    id = pk()
    project_id = proj()
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    filename = Column(String(255), nullable=False)
    size = Column(BigInteger, nullable=False)
    sha256 = Column(String(64), nullable=False)
    received = Column(BigInteger, nullable=False, default=0)
    status = Column(String(20), nullable=False, default="open")  # open|complete|failed
    meta = Column(JSONB, nullable=False, default=dict)
    created_at = ts()


class Counter(Base):
    """Bộ đếm mã người đọc (E-0001, SNAP-001...) theo dự án."""
    __tablename__ = "counters"
    project_id = Column(UUID(as_uuid=True), primary_key=True)
    name = Column(String(40), primary_key=True)
    value = Column(Integer, nullable=False, default=0)
