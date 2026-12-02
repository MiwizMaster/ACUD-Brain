"""AI Studio: mục, revision, pipeline, tác vụ, phản biện, chat chuyên đề, diff; định hướng; phát hành."""
import difflib
import uuid

from fastapi import APIRouter, Depends, Header, Query
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from urban import strategy as ustrategy

from .. import storage
from ..db import get_db
from ..deps import Auth, ProjectCtx, current_auth, member_ctx
from ..errors import NotFound, Unprocessable
from ..models import (Alternative, Artifact, ExportFile, IssueResponse, JobAttempt, Membership, OutlineNode,
                      Project, Release, ReleaseItem, ReviewIssue, Score, SectionRevision, Task, User, Visual)
from ..serial import ser
from ..services import decisions as dsvc
from ..services import releases as rsvc
from ..services import workflow as wf

router = APIRouter(tags=["studio"])


def _node(db, ctx, sid) -> OutlineNode:
    n = db.get(OutlineNode, sid)
    if not n or n.project_id != ctx.project.id:
        raise NotFound("Không tìm thấy mục")
    return n


def _rev_brief(r: SectionRevision) -> dict:
    return ser(r, "id", "revision_no", "parent_revision_id", "content_hash", "snapshot_id", "author_type", "author_id",
               "model", "prompt_hash", "evidence_codes", "note", "created_at")


@router.get("/projects/{project_id}/sections/{sid}")
def section(sid: uuid.UUID, ctx: ProjectCtx = Depends(member_ctx), db: Session = Depends(get_db)):
    n = _node(db, ctx, sid)
    revs = db.query(SectionRevision).filter_by(section_id=n.id).order_by(SectionRevision.revision_no.desc()).all()
    cur = db.get(SectionRevision, n.current_revision_id) if n.current_revision_id else None
    issues = db.query(ReviewIssue).filter_by(section_id=n.id).order_by(ReviewIssue.code).all()
    responses = {}
    for r in db.query(IssueResponse).filter(IssueResponse.issue_id.in_([i.id for i in issues] or [None])).order_by(IssueResponse.created_at):
        responses.setdefault(r.issue_id, []).append(ser(r, "response", "note", "lead_decision", "actor_type", "created_at"))
    tasks = db.query(Task).filter_by(section_id=n.id).order_by(Task.created_at.desc()).limit(40).all()
    visuals = db.query(Visual).filter_by(section_id=n.id).all()
    return {"node": ser(n), "current": {**_rev_brief(cur), "content_md": cur.content_md} if cur else None,
            "revisions": [_rev_brief(r) for r in revs],
            "issues": [ser(i, responses=responses.get(i.id, [])) for i in issues],
            "tasks": [ser(t, "id", "stage", "status", "provider", "round", "attempt", "error", "created_at", "finished_at",
                          "base_revision_id", "snapshot_id", "prompt_version_id") for t in tasks],
            "visuals": [ser(v) for v in visuals]}


@router.get("/projects/{project_id}/sections/{sid}/revisions/{rid}")
def revision(sid: uuid.UUID, rid: uuid.UUID, ctx: ProjectCtx = Depends(member_ctx), db: Session = Depends(get_db)):
    r = db.get(SectionRevision, rid)
    if not r or r.project_id != ctx.project.id or r.section_id != sid:
        raise NotFound()
    return {**_rev_brief(r), "content_md": r.content_md}


@router.get("/projects/{project_id}/sections/{sid}/diff")
def diff(sid: uuid.UUID, a: uuid.UUID, b: uuid.UUID, ctx: ProjectCtx = Depends(member_ctx), db: Session = Depends(get_db)):
    ra, rb = db.get(SectionRevision, a), db.get(SectionRevision, b)
    for r in (ra, rb):
        if not r or r.project_id != ctx.project.id or r.section_id != sid:
            raise NotFound()
    d = difflib.unified_diff(ra.content_md.splitlines(), rb.content_md.splitlines(),
                             fromfile=f"v{ra.revision_no}", tofile=f"v{rb.revision_no}", lineterm="")
    return {"diff": "\n".join(d)}


class RevisionIn(BaseModel):
    base_revision_id: uuid.UUID | None
    content_md: str
    note: str = ""


@router.post("/projects/{project_id}/sections/{sid}/revisions")
def human_edit(sid: uuid.UUID, body: RevisionIn, ctx: ProjectCtx = Depends(member_ctx), db: Session = Depends(get_db)):
    ctx.require("section.write")
    n = _node(db, ctx, sid)
    r = dsvc.human_revision(db, ctx.user, n, body.base_revision_id, body.content_md, body.note)
    db.commit()
    return _rev_brief(r)


class RunIn(BaseModel):
    mode: str = Field("full", pattern="^(full|review)$")


@router.post("/projects/{project_id}/sections/{sid}/run")
def run_pipeline(sid: uuid.UUID, body: RunIn, idempotency_key: str | None = Header(default=None),
                 ctx: ProjectCtx = Depends(member_ctx), db: Session = Depends(get_db)):
    ctx.require("task.run")
    n = _node(db, ctx, sid)
    res = wf.start_section_pipeline(db, ctx.user, ctx.project, n, body.mode, idempotency_key)
    db.commit()
    _kick()
    return res


class ApproveIn(BaseModel):
    revision_id: uuid.UUID
    content_hash: str
    comment: str = ""
    exception_reason: str = ""


@router.post("/projects/{project_id}/sections/{sid}/approve")
def approve(sid: uuid.UUID, body: ApproveIn, ctx: ProjectCtx = Depends(member_ctx), db: Session = Depends(get_db)):
    ctx.require("decision.approve")
    n = _node(db, ctx, sid)
    d = dsvc.approve_section(db, ctx.user, n, body.revision_id, body.content_hash, body.comment, body.exception_reason)
    db.commit()
    return ser(d)


class ChangesIn(BaseModel):
    comment: str
    more_rounds: int = 0


@router.post("/projects/{project_id}/sections/{sid}/request-changes")
def request_changes(sid: uuid.UUID, body: ChangesIn, ctx: ProjectCtx = Depends(member_ctx), db: Session = Depends(get_db)):
    ctx.require("decision.approve")
    n = _node(db, ctx, sid)
    d = dsvc.request_changes(db, ctx.user, n, body.comment, body.more_rounds)
    db.commit()
    return ser(d)


class ChatIn(BaseModel):
    message: str = Field(min_length=1, max_length=4000)


@router.post("/projects/{project_id}/sections/{sid}/chat")
def chat(sid: uuid.UUID, body: ChatIn, ctx: ProjectCtx = Depends(member_ctx), db: Session = Depends(get_db)):
    ctx.require("section.write")
    n = _node(db, ctx, sid)
    a = wf.chat(db, ctx.user, ctx.project, n, body.message)
    return {"reply": a.content, "model": a.model, "provider": a.provider, "prompt_hash": a.prompt_hash,
            "note": "Chat không tự thay nội dung; muốn áp dụng hãy sửa và tạo revision mới."}


# ------------------------------------------------------------------ phản biện
class IssueIn(BaseModel):
    severity: str = Field(pattern="^(BLOCKER|MAJOR|MINOR)$")
    locator: str = ""
    rationale: str
    suggested_fix: str = ""
    acceptance_test: str = ""
    evidence_ids: list[str] = []


@router.post("/projects/{project_id}/sections/{sid}/issues")
def add_issue(sid: uuid.UUID, body: IssueIn, ctx: ProjectCtx = Depends(member_ctx), db: Session = Depends(get_db)):
    ctx.require("review.write")
    n = _node(db, ctx, sid)
    i = dsvc.add_issue(db, ctx.user, n, body.model_dump())
    db.commit()
    return ser(i)


class IssueStatusIn(BaseModel):
    status: str
    note: str = ""
    lead_decision: str = ""


@router.post("/projects/{project_id}/reviews/issues/{iid}/respond")
def respond(iid: uuid.UUID, body: IssueStatusIn, ctx: ProjectCtx = Depends(member_ctx), db: Session = Depends(get_db)):
    i = db.get(ReviewIssue, iid)
    if not i or i.project_id != ctx.project.id:
        raise NotFound()
    ctx.require("review.write" if body.status in ("CLOSED", "REOPENED") else "review.respond")
    dsvc.set_issue_status(db, ctx.user, i, body.status, body.note, body.lead_decision, ctx.role or "")
    db.commit()
    return ser(i)


@router.get("/projects/{project_id}/reviews/issues")
def project_issues(status: str | None = None, ctx: ProjectCtx = Depends(member_ctx), db: Session = Depends(get_db)):
    nodes = {n.id: n.code for n in db.query(OutlineNode).filter_by(project_id=ctx.project.id)}
    q = db.query(ReviewIssue).filter_by(project_id=ctx.project.id)
    if status:
        q = q.filter(ReviewIssue.status == status)
    return [ser(i, section_code=nodes.get(i.section_id)) for i in q.order_by(ReviewIssue.code)]


# ------------------------------------------------------------------ tác vụ
@router.get("/projects/{project_id}/tasks")
def tasks(status: str | None = None, limit: int = Query(100, le=500), offset: int = 0,
          ctx: ProjectCtx = Depends(member_ctx), db: Session = Depends(get_db)):
    nodes = {n.id: n.code for n in db.query(OutlineNode).filter_by(project_id=ctx.project.id)}
    q = db.query(Task).filter_by(project_id=ctx.project.id)
    if status:
        q = q.filter(Task.status == status)
    total = q.count()
    rows = q.order_by(Task.created_at.desc()).offset(offset).limit(limit).all()
    return {"items": [ser(t, "id", "stage", "status", "provider", "role_code", "round", "attempt", "max_attempts", "error",
                          "pipeline_id", "created_at", "finished_at", "budget_reserved", "idempotency_key",
                          section_code=nodes.get(t.section_id)) for t in rows], "total": total}


@router.get("/projects/{project_id}/tasks/{tid}")
def task_detail(tid: uuid.UUID, ctx: ProjectCtx = Depends(member_ctx), db: Session = Depends(get_db)):
    t = db.get(Task, tid)
    if not t or t.project_id != ctx.project.id:
        raise NotFound()
    arts = db.query(Artifact).filter_by(task_id=t.id).order_by(Artifact.created_at).all()
    atts = db.query(JobAttempt).filter_by(task_id=t.id).order_by(JobAttempt.attempt).all()
    return {"task": ser(t), "attempts": [ser(a) for a in atts],
            "artifacts": [ser(a, "id", "artifact_type", "content", "data", "content_hash", "provider", "model", "prompt_hash",
                              "status", "created_at") for a in arts]}


class ControlIn(BaseModel):
    action: str = Field(pattern="^(pause|cancel|retry|resume)$")


@router.post("/projects/{project_id}/tasks/{tid}/control")
def control(tid: uuid.UUID, body: ControlIn, ctx: ProjectCtx = Depends(member_ctx), db: Session = Depends(get_db)):
    ctx.require("task.control")
    t = db.get(Task, tid)
    if not t or t.project_id != ctx.project.id:
        raise NotFound()
    wf.control(db, ctx.user, t, body.action)
    db.commit()
    _kick()
    return ser(t, "id", "status", "error")


class ResearchIn(BaseModel):
    question: str = Field(min_length=5)


@router.post("/projects/{project_id}/research")
def research(body: ResearchIn, idempotency_key: str | None = Header(default=None),
             ctx: ProjectCtx = Depends(member_ctx), db: Session = Depends(get_db)):
    ctx.require("task.run")
    res = wf.start_research(db, ctx.user, ctx.project, body.question, idempotency_key)
    db.commit()
    _kick()
    return res


@router.post("/projects/{project_id}/tasks/run-now")
def run_now(ctx: ProjectCtx = Depends(member_ctx)):
    """Chạy ngay hàng đợi trong tiến trình API (dùng khi chưa có worker, ví dụ máy dev)."""
    ctx.require("task.control")
    return {"executed": wf.run_available(100)}


def _kick():
    from ..config import get_settings
    if get_settings().task_inline:
        import threading
        threading.Thread(target=wf.run_available, kwargs={"max_tasks": 100}, daemon=True).start()
        return
    try:
        from acud_worker.celery_app import kick
        kick()
    except Exception:  # worker vẫn tự quét định kỳ
        pass


@router.get("/jobs")
def my_jobs(auth: Auth = Depends(current_auth), db: Session = Depends(get_db)):
    pids = {m.project_id: m.role_code for m in db.query(Membership).filter_by(user_id=auth.user.id)}
    codes = {p.id: p.code for p in db.query(Project).filter(Project.id.in_(pids or [None]))}
    rows = db.query(Task).filter(Task.project_id.in_(pids or [None])).order_by(Task.created_at.desc()).limit(300).all()
    return [ser(t, "id", "project_id", "stage", "status", "provider", "round", "attempt", "error", "created_at", "finished_at",
                project_code=codes.get(t.project_id)) for t in rows]


@router.get("/reviews")
def my_reviews(auth: Auth = Depends(current_auth), db: Session = Depends(get_db)):
    pids = [m.project_id for m in db.query(Membership).filter_by(user_id=auth.user.id)]
    codes = {p.id: p.code for p in db.query(Project).filter(Project.id.in_(pids or [None]))}
    nodes = {n.id: n.code for n in db.query(OutlineNode).filter(OutlineNode.project_id.in_(pids or [None]))}
    rows = db.query(ReviewIssue).filter(ReviewIssue.project_id.in_(pids or [None])).order_by(ReviewIssue.created_at.desc()).limit(500)
    return [ser(i, project_code=codes.get(i.project_id), section_code=nodes.get(i.section_id)) for i in rows]


# ------------------------------------------------------------------ định hướng
class StrategyIn(BaseModel):
    question_code: str
    question: str
    section_id: uuid.UUID | None = None


@router.post("/projects/{project_id}/strategy/run")
def strategy_run(body: StrategyIn, ctx: ProjectCtx = Depends(member_ctx), db: Session = Depends(get_db)):
    ctx.require("alternative.write")
    if not ctx.project.active_snapshot_id:
        raise Unprocessable("Cần snapshot dữ liệu trước khi tìm định hướng")
    res = wf.start_strategy(db, ctx.user, ctx.project, body.question_code, body.question, body.section_id)
    db.commit()
    _kick()
    return res


class AltIn(BaseModel):
    question_code: str
    question: str
    code: str
    title: str
    content: dict = {}
    section_id: uuid.UUID | None = None


@router.post("/projects/{project_id}/alternatives")
def add_alternative(body: AltIn, ctx: ProjectCtx = Depends(member_ctx), db: Session = Depends(get_db)):
    ctx.require("alternative.write")
    a = Alternative(project_id=ctx.project.id, proposer=f"user:{ctx.user.id}", **body.model_dump())
    db.add(a)
    db.commit()
    return ser(a)


@router.get("/projects/{project_id}/alternatives")
def alternatives(ctx: ProjectCtx = Depends(member_ctx), db: Session = Depends(get_db)):
    users = {u.id: u.full_name for u in db.query(User)}
    out = []
    for a in db.query(Alternative).filter_by(project_id=ctx.project.id).order_by(Alternative.question_code, Alternative.code):
        scores = [ser(s, scorer_name=users.get(s.scorer_id)) for s in db.query(Score).filter_by(alternative_id=a.id)]
        out.append(ser(a, scores=scores, evaluation=dsvc.evaluate_alternative(db, a)))
    return {"criteria": [{"code": c, "name": n, "weight": w} for c, n, w in ustrategy.CRITERIA],
            "levels": ustrategy.LEVELS, "threshold": ustrategy.THRESHOLD, "blocker_types": ustrategy.BLOCKER_TYPES,
            "items": out}


class ScoreIn(BaseModel):
    criterion: str
    level: int = Field(ge=0, le=4)
    rationale: str = ""
    evidence_ids: list[str] = []


@router.post("/projects/{project_id}/alternatives/{aid}/score")
def score(aid: uuid.UUID, body: ScoreIn, ctx: ProjectCtx = Depends(member_ctx), db: Session = Depends(get_db)):
    ctx.require("alternative.score")
    a = db.get(Alternative, aid)
    if not a or a.project_id != ctx.project.id:
        raise NotFound()
    s = dsvc.add_score(db, ctx.user, a, body.criterion, body.level, body.rationale, body.evidence_ids)
    db.commit()
    return ser(s)


class BlockersIn(BaseModel):
    blockers: list[str]


@router.put("/projects/{project_id}/alternatives/{aid}/blockers")
def set_blockers(aid: uuid.UUID, body: BlockersIn, ctx: ProjectCtx = Depends(member_ctx), db: Session = Depends(get_db)):
    ctx.require("alternative.score")
    a = db.get(Alternative, aid)
    if not a or a.project_id != ctx.project.id:
        raise NotFound()
    a.blockers = body.blockers
    db.commit()
    return ser(a)


class ChooseIn(BaseModel):
    comment: str = ""
    override_threshold: bool = False


@router.post("/projects/{project_id}/alternatives/{aid}/choose")
def choose(aid: uuid.UUID, body: ChooseIn, ctx: ProjectCtx = Depends(member_ctx), db: Session = Depends(get_db)):
    ctx.require("decision.approve")
    a = db.get(Alternative, aid)
    if not a or a.project_id != ctx.project.id:
        raise NotFound()
    d, ev = dsvc.choose_alternative(db, ctx.user, a, body.comment, body.override_threshold)
    db.commit()
    return {"decision": ser(d), "evaluation": ev}


# ------------------------------------------------------------------ phát hành
class AssembleIn(BaseModel):
    draft: bool = False


@router.post("/projects/{project_id}/releases/assemble")
def assemble(body: AssembleIn, ctx: ProjectCtx = Depends(member_ctx), db: Session = Depends(get_db)):
    ctx.require("release.assemble")
    r = rsvc.assemble(db, ctx.user, ctx.project, body.draft)
    db.commit()
    return ser(r)


@router.get("/projects/{project_id}/releases")
def releases(ctx: ProjectCtx = Depends(member_ctx), db: Session = Depends(get_db)):
    out = []
    for r in db.query(Release).filter_by(project_id=ctx.project.id).order_by(Release.created_at.desc()):
        files = [ser(f, "id", "kind", "filename", "sha256", "official", "created_at") for f in db.query(ExportFile).filter_by(release_id=r.id)]
        items = db.query(ReleaseItem).filter_by(release_id=r.id).count()
        out.append(ser(r, files=files, item_count=items))
    return out


class ReleaseApproveIn(BaseModel):
    hash: str
    comment: str = ""


@router.post("/projects/{project_id}/releases/{rid}/approve")
def approve_release(rid: uuid.UUID, body: ReleaseApproveIn, ctx: ProjectCtx = Depends(member_ctx), db: Session = Depends(get_db)):
    ctx.require("release.approve")
    r = rsvc.get_release(db, ctx.project, rid)
    d = rsvc.approve(db, ctx.user, r, body.hash, body.comment)
    db.commit()
    return ser(d)


@router.post("/projects/{project_id}/releases/{rid}/export")
def export(rid: uuid.UUID, ctx: ProjectCtx = Depends(member_ctx), db: Session = Depends(get_db)):
    ctx.require("release.export")
    r = rsvc.get_release(db, ctx.project, rid)
    files = rsvc.export(db, ctx.user, ctx.project, r)
    db.commit()
    return {"release": ser(r, "id", "code", "status", "hash"), "files": [ser(f, "id", "kind", "filename", "sha256", "official") for f in files]}


@router.get("/projects/{project_id}/exports/{fid}/download")
def download_export(fid: uuid.UUID, ctx: ProjectCtx = Depends(member_ctx), db: Session = Depends(get_db)):
    f = db.get(ExportFile, fid)
    if not f or f.project_id != ctx.project.id:
        raise NotFound()
    from urllib.parse import quote
    return Response(storage.get_bytes(f.storage_key), media_type="application/octet-stream",
                    headers={"Content-Disposition": f"attachment; filename*=UTF-8''{quote(f.filename)}"})
