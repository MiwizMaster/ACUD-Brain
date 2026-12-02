"""Phê duyệt đúng hash, sửa tay có optimistic locking, phản hồi phản biện, chấm & chọn phương án."""
from __future__ import annotations

from brain_core.hashing import sha256_text
from urban import checks as ucheck
from urban import strategy

from ..audit import audit
from ..codes import next_code
from ..errors import Conflict, Forbidden, Gate, NotFound, Unprocessable
from ..events import emit
from ..models import (Alternative, Decision, IssueResponse, OutlineNode, Project, ReviewIssue, Score,
                      SectionRevision, utcnow)
from .snapshots import max_revision_no
from .workflow import OPEN_ISSUE, active_tasks, open_blocking


def record_decision(db, project_id, *, kind, target_type, target_id, actor, decision, comment="",
                    exact_revision_id=None, hash_=None, snapshot_id=None) -> Decision:
    d = Decision(project_id=project_id, code=next_code(db, project_id, "decision", "QD"), kind=kind,
                 target_type=target_type, target_id=target_id, exact_revision_id=exact_revision_id, hash=hash_,
                 snapshot_id=snapshot_id, decision=decision, comment=comment, actor_id=actor.id)
    db.add(d)
    db.flush()
    audit(db, actor_id=actor.id, action=f"decision.{kind}.{decision}", project_id=project_id, target_type=target_type,
          target_id=target_id, after={"code": d.code, "hash": hash_, "revision": str(exact_revision_id) if exact_revision_id else None})
    emit(db, project_id, "DECISION_RECORDED", {"code": d.code, "kind": kind, "decision": decision})
    return d


def approve_outline(db, actor, project: Project, comment=""):
    if project.outline_status == "APPROVED":
        raise Conflict("Đề cương đã duyệt")
    project.outline_status = "APPROVED"
    return record_decision(db, project.id, kind="outline", target_type="project", target_id=project.id, actor=actor,
                           decision="approve", comment=comment or "Duyệt đề cương (không tự coi mẫu là đủ pháp lý)")


def human_revision(db, actor, node: OutlineNode, base_revision_id, content: str, note="") -> SectionRevision:
    """Người dùng sửa và tạo revision mới. Optimistic locking: base phải là bản hiện hành."""
    if str(node.current_revision_id or "") != str(base_revision_id or ""):
        raise Conflict("Bản gốc đã thay đổi (409) — tải lại bản mới nhất rồi sửa tiếp")
    if active_tasks(db, node.id):
        raise Conflict("Mục đang có tác vụ AI chạy — huỷ hoặc chờ xong trước khi sửa tay")
    if not content.strip():
        raise Unprocessable("Nội dung rỗng")
    p = db.get(Project, node.project_id)
    rev = SectionRevision(project_id=node.project_id, section_id=node.id, revision_no=max_revision_no(db, node.id) + 1,
                          parent_revision_id=base_revision_id, content_md=content, content_hash=sha256_text(content),
                          snapshot_id=p.active_snapshot_id, author_type="human", author_id=actor.id,
                          evidence_codes=sorted(set(ucheck.CITE.findall(content))), note=note)
    db.add(rev)
    db.flush()
    node.current_revision_id = rev.id
    node.status = "DRAFT"
    node.version += 1
    audit(db, actor_id=actor.id, action="section.revise.human", project_id=node.project_id, target_type="section_revision",
          target_id=rev.id, after={"hash": rev.content_hash})
    return rev


def approve_section(db, actor, node: OutlineNode, revision_id, content_hash, comment="", exception_reason=""):
    if str(node.current_revision_id) != str(revision_id):
        raise Conflict("Chỉ duyệt được bản hiện hành (bản bạn xem đã cũ)")
    rev = db.get(SectionRevision, revision_id)
    if rev.content_hash != content_hash:
        raise Conflict("Hash không khớp: nội dung đã thay đổi so với bản bạn xem")
    p = db.get(Project, node.project_id)
    if rev.snapshot_id != p.active_snapshot_id:
        raise Gate("Bản này dựa trên snapshot cũ — phải chạy lại/rà lại trên snapshot hiện hành")
    if node.status not in ("IN_REVIEW", "NEEDS_DECISION"):
        raise Gate(f"Trạng thái {node.status} chưa thể duyệt (cần IN_REVIEW sau phản biện)")
    blockers = [i for i in open_blocking(db, node.id) if i.severity == "BLOCKER"]
    if blockers:
        raise Gate(f"Còn {len(blockers)} lỗi BLOCKER chưa đóng: " + ", ".join(i.code for i in blockers))
    majors = [i for i in open_blocking(db, node.id) if i.severity == "MAJOR"]
    if majors and not comment.strip():
        raise Gate("Còn lỗi MAJOR mở — phải ghi ý kiến chấp nhận có điều kiện")
    if rev.author_type == "human" and rev.author_id == actor.id:
        if not exception_reason.strip():
            raise Forbidden("Không tự duyệt sản phẩm mình viết — cần quyết định ngoại lệ có lý do (audit)")
        record_decision(db, node.project_id, kind="exception", target_type="section_revision", target_id=rev.id,
                        actor=actor, decision="approve", comment=exception_reason, exact_revision_id=rev.id,
                        hash_=rev.content_hash, snapshot_id=rev.snapshot_id)
    d = record_decision(db, node.project_id, kind="section", target_type="outline_node", target_id=node.id, actor=actor,
                        decision="approve", comment=comment, exact_revision_id=rev.id, hash_=rev.content_hash,
                        snapshot_id=rev.snapshot_id)
    node.status = "APPROVED"
    node.approved_revision_id = rev.id
    emit(db, node.project_id, "APPROVED", {"section": node.code, "revision": rev.revision_no, "hash": rev.content_hash,
                                           "message": f"{node.code} v{rev.revision_no} đã duyệt ({d.code})"})
    emit(db, node.project_id, "SECTION_APPROVED", {"section": node.code, "revision_id": str(rev.id),
                                                   "hash": rev.content_hash})
    return d


def request_changes(db, actor, node: OutlineNode, comment: str, more_rounds: int = 0):
    p = db.get(Project, node.project_id)
    node.status = "NEEDS_REVISION"
    if more_rounds:
        p.auto_revision_limit = node.revision_rounds + more_rounds
    return record_decision(db, node.project_id, kind="section", target_type="outline_node", target_id=node.id, actor=actor,
                           decision="request_changes", comment=comment, exact_revision_id=node.current_revision_id)


def add_issue(db, actor, node: OutlineNode, data: dict) -> ReviewIssue:
    if not node.current_revision_id:
        raise Gate("Chưa có bản để phản biện")
    rev = db.get(SectionRevision, node.current_revision_id)
    if rev.author_type == "human" and rev.author_id == actor.id:
        raise Forbidden("Người phản biện không phản biện bản do chính mình viết")
    ri = ReviewIssue(project_id=node.project_id, section_id=node.id, revision_id=rev.id,
                     code=next_code(db, node.project_id, "issue", "R", 3), severity=data["severity"],
                     locator=data.get("locator", ""), evidence_codes=data.get("evidence_ids", []),
                     rationale=data["rationale"], suggested_fix=data.get("suggested_fix", ""),
                     acceptance_test=data.get("acceptance_test", ""), origin="human", reviewer_id=actor.id)
    db.add(ri)
    db.flush()
    if ri.severity == "BLOCKER":
        node.status = "NEEDS_REVISION"
        emit(db, node.project_id, "BLOCKER_OPENED", {"section": node.code, "issue": ri.code, "message": ri.rationale[:200]})
    return ri


def set_issue_status(db, actor, issue: ReviewIssue, status: str, note: str = "", lead_decision: str = "", role: str = ""):
    if status not in ("CLOSED", "REOPENED", "WONTFIX", "ESCALATED"):
        raise Unprocessable("Trạng thái không hợp lệ")
    rev = db.get(SectionRevision, issue.revision_id)
    node = db.get(OutlineNode, issue.section_id)
    cur = db.get(SectionRevision, node.current_revision_id)
    if status == "CLOSED":
        # Người kiểm không đóng lỗi trên bản do mình viết.
        if cur.author_type == "human" and cur.author_id == actor.id:
            raise Forbidden("Không tự đóng lỗi trên bản do mình viết")
        issue.closed_revision_id = cur.id
    if status == "WONTFIX" and role != "project_lead":
        raise Forbidden("Chỉ chủ nhiệm được chấp nhận bảo lưu lỗi (WONTFIX)")
    issue.status = status
    db.add(IssueResponse(project_id=issue.project_id, issue_id=issue.id, revision_id=cur.id, response="partial",
                         note=note, lead_decision=lead_decision, actor_type="human", actor_id=actor.id))
    audit(db, actor_id=actor.id, action=f"issue.{status.lower()}", project_id=issue.project_id, target_type="review_issue",
          target_id=issue.id, detail={"code": issue.code, "on_revision": rev.revision_no})
    return issue


# ---------------- định hướng / phương án ----------------
def add_score(db, actor, alt: Alternative, criterion: str, level: int, rationale: str, evidence_ids=()):
    if criterion not in strategy.WEIGHTS:
        raise Unprocessable("Tiêu chí không hợp lệ")
    if not 0 <= int(level) <= 4:
        raise Unprocessable("Mức chấm 0–4")
    s = db.query(Score).filter_by(alternative_id=alt.id, scorer_id=actor.id, criterion=criterion).one_or_none()
    if s is None:
        s = Score(project_id=alt.project_id, alternative_id=alt.id, scorer_id=actor.id, criterion=criterion)
        db.add(s)
    s.level, s.rationale, s.evidence_codes = int(level), rationale, list(evidence_ids)
    db.flush()
    return s


def evaluate_alternative(db, alt: Alternative) -> dict:
    scores = [{"scorer": s.scorer_id, "criterion": s.criterion, "level": s.level, "rationale": s.rationale}
              for s in db.query(Score).filter_by(alternative_id=alt.id)]
    return strategy.evaluate(scores, list(alt.blockers or []))


def choose_alternative(db, actor, alt: Alternative, comment: str, override_threshold: bool = False):
    ev = evaluate_alternative(db, alt)
    if ev["blocked"]:
        raise Gate("Phương án có điều kiện chặn (ranh/căn cứ/số liệu/không nhất quán) — không được chọn dù điểm cao")
    if not ev["complete"]:
        raise Gate("Cần ít nhất hai chuyên gia chấm độc lập đủ 6 tiêu chí")
    if any(d["needs_justification"] for d in ev["deviations"]):
        raise Gate("Có tiêu chí lệch ≥ 2 mức chưa giải trình")
    if not ev["passes"] and not (override_threshold and comment.strip()):
        raise Gate(f"Điểm trung bình {ev['average']} < ngưỡng {ev['threshold']} — cần ghi lý do nếu vẫn chọn")
    d = record_decision(db, alt.project_id, kind="alternative", target_type="alternative", target_id=alt.id, actor=actor,
                        decision="choose", comment=comment)
    if alt.section_id:
        node = db.get(OutlineNode, alt.section_id)
        if node:
            node.decision_id = d.id
    else:
        for node in db.query(OutlineNode).filter_by(project_id=alt.project_id, requires_decision=True):
            node.decision_id = d.id
    return d, ev
