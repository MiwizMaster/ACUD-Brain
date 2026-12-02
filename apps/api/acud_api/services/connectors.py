"""Đồng bộ Git/Drive qua transactional outbox (SPEC §3). Retry idempotent; lỗi hiển thị pending/failed,
không giả báo đồng bộ. Không force push. Commit do worker tạo mang trailer để không tạo vòng lặp.
Bản chỉnh ngoài hệ thống vào inbox đối chiếu, không ghi đè bản duyệt."""
from __future__ import annotations

import hashlib
import json
import os
import shlex
import subprocess
from datetime import timedelta
from pathlib import Path
from typing import Protocol

from ..config import get_settings
from ..events import emit
from ..models import (ConnectorState, Event, InboxItem, OutlineNode, Outbox, ProcessedEvent, Project,
                      Release, ReviewIssue, SectionRevision, Source, SourceVersion, utcnow)

TRAILER = "ACUD-Brain-Event:"
MAX_ATTEMPTS = 8


# ------------------------------------------------------------------ Git
class GitError(Exception):
    pass


class GitMirror:
    def __init__(self, repo_dir: str, remote_url: str = "", branch: str = "acud-brain/worker"):
        self.dir = Path(repo_dir)
        self.remote = remote_url
        self.branch = branch

    def _git(self, *args, check=True) -> subprocess.CompletedProcess:
        env = {**os.environ, "GIT_TERMINAL_PROMPT": "0", "GIT_AUTHOR_NAME": "ACUD Brain Worker",
               "GIT_AUTHOR_EMAIL": "acud-brain@localhost", "GIT_COMMITTER_NAME": "ACUD Brain Worker",
               "GIT_COMMITTER_EMAIL": "acud-brain@localhost"}
        key = get_settings().git_ssh_key_file
        if key:
            env["GIT_SSH_COMMAND"] = (f"ssh -i {shlex.quote(key)} -o IdentitiesOnly=yes -o BatchMode=yes "
                                      f"-o StrictHostKeyChecking=accept-new "
                                      f"-o UserKnownHostsFile={shlex.quote(str(self.dir / '.git' / 'ssh_known_hosts'))}")
        p = subprocess.run(["git", "-C", str(self.dir), *args], capture_output=True, text=True, env=env, timeout=120)
        if check and p.returncode != 0:
            raise GitError((p.stderr or p.stdout).strip()[-500:])
        return p

    def ensure(self):
        if not (self.dir / ".git").exists():
            self.dir.mkdir(parents=True, exist_ok=True)
            self._git("init", "-q", "-b", self.branch)
            (self.dir / "README.md").write_text("# Kho Git của ACUD Brain (worker ghi qua nhánh riêng)\n", encoding="utf-8")
            self._git("add", "README.md")
            self._git("commit", "-q", "-m", "Khởi tạo kho mirror ACUD Brain")
        if self.remote:
            remotes = self._git("remote").stdout.split()
            if "origin" not in remotes:
                self._git("remote", "add", "origin", self.remote)

    def already_committed(self, event_id: str) -> bool:
        p = self._git("log", "--format=%B", "-n", "200", check=False)
        return f"{TRAILER} {event_id}" in (p.stdout or "")

    def commit_files(self, files: dict[str, str], message: str, event_id: str) -> str | None:
        self.ensure()
        if self.already_committed(event_id):
            return None  # idempotent
        for rel, content in files.items():
            path = (self.dir / rel).resolve()
            if self.dir.resolve() not in path.parents:
                raise GitError("Đường dẫn ngoài kho")
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8")
            self._git("add", rel)
        if not self._git("status", "--porcelain").stdout.strip():
            return None
        self._git("commit", "-q", "-m", f"{message}\n\n{TRAILER} {event_id}")
        return self._git("rev-parse", "HEAD").stdout.strip()

    def push(self) -> str:
        """Đẩy nhánh worker. Không bao giờ force. Trả 'ok' | 'conflict' | 'no_remote'."""
        if not self.remote:
            return "no_remote"
        p = self._git("push", "origin", f"HEAD:refs/heads/{self.branch}", check=False)
        if p.returncode == 0:
            return "ok"
        err = (p.stderr or "").lower()
        if "non-fast-forward" in err or "rejected" in err or "fetch first" in err:
            return "conflict"
        raise GitError(p.stderr.strip()[-300:])

    def external_commits(self) -> list[dict]:
        """Commit trên remote không do worker tạo (bản chỉnh ngoài hệ thống)."""
        if not self.remote:
            return []
        self._git("fetch", "-q", "origin", self.branch, check=False)
        p = self._git("log", f"HEAD..origin/{self.branch}", "--format=%H%x1f%an%x1f%s%x1f%B%x1e", check=False)
        out = []
        for rec in (p.stdout or "").split("\x1e"):
            parts = rec.strip().split("\x1f")
            if len(parts) >= 4 and TRAILER not in parts[3]:
                out.append({"sha": parts[0], "author": parts[1], "subject": parts[2]})
        return out


def git_mirror() -> GitMirror:
    s = get_settings()
    return GitMirror(s.git_mirror_dir, s.git_remote_url, s.git_branch)


def _git_files_for(db, ev: Event) -> tuple[dict, str]:
    p = db.get(Project, ev.project_id)
    base = f"projects/{p.code}"
    pl = ev.payload
    if ev.type == "SECTION_APPROVED":
        rev = db.get(SectionRevision, pl["revision_id"])
        node = db.get(OutlineNode, rev.section_id)
        meta = {"section": node.code, "revision_no": rev.revision_no, "sha256": rev.content_hash,
                "snapshot_id": str(rev.snapshot_id), "approved_event": str(ev.id)}
        return ({f"{base}/sections/{node.code}.md": rev.content_md,
                 f"{base}/sections/{node.code}.meta.json": json.dumps(meta, ensure_ascii=False, indent=2)},
                f"{p.code}: duyệt {node.code} v{rev.revision_no}")
    if ev.type == "REVIEW_READY":
        node = db.query(OutlineNode).filter_by(project_id=p.id, code=pl["section"]).one()
        issues = [{"code": i.code, "severity": i.severity, "rationale": i.rationale, "acceptance_test": i.acceptance_test,
                   "status": i.status, "revision_id": str(i.revision_id)}
                  for i in db.query(ReviewIssue).filter_by(section_id=node.id).order_by(ReviewIssue.code)]
        return ({f"{base}/reviews/{node.code}.json": json.dumps(issues, ensure_ascii=False, indent=2)},
                f"{p.code}: phiếu phản biện {node.code}")
    if ev.type == "RELEASE_EXPORTED":
        rel = db.query(Release).filter_by(project_id=p.id, code=pl["release"]).one()
        return ({f"{base}/releases/{rel.code}/manifest.json": json.dumps(rel.manifest, ensure_ascii=False, indent=2)},
                f"{p.code}: manifest {rel.code}")
    return ({f"{base}/events/{ev.type.lower()}-{ev.id}.json": json.dumps(pl, ensure_ascii=False, indent=2, default=str)},
            f"{p.code}: {ev.type}")


def handle_git(db, ob: Outbox) -> str:
    ev = db.get(Event, ob.event_id)
    files, msg = _git_files_for(db, ev)
    gm = git_mirror()
    gm.commit_files(files, msg, str(ev.id))
    state = _state(db, ev.project_id, "git")
    res = gm.push()
    state.last_sync_at = utcnow()
    if res == "conflict":
        state.status = "conflict"
        db.add(InboxItem(project_id=ev.project_id, origin="git", ref=gm.branch, kind="conflict",
                         detail={"event": str(ev.id), "message": "Remote đã có commit khác — không force push, cần đối chiếu"}))
        emit(db, ev.project_id, "SYNC_CONFLICT", {"connector": "git", "message": "Nhánh worker bị lệch so với remote"})
        return "conflict"
    state.status = "ok" if res == "ok" else "local_only"
    state.last_error = None
    for c in gm.external_commits():
        if not db.query(InboxItem).filter_by(project_id=ev.project_id, origin="git", ref=c["sha"]).first():
            db.add(InboxItem(project_id=ev.project_id, origin="git", ref=c["sha"], kind="external_edit", detail=c))
    return "done"


# ------------------------------------------------------------------ Drive
class DriveClient(Protocol):
    def list_changes(self, folder_id: str, cursor: str | None) -> tuple[list[dict], str]: ...
    def download(self, file_id: str) -> tuple[bytes, dict]: ...
    def get_meta(self, file_id: str) -> dict | None: ...
    def find_in_folder(self, folder_id: str, name: str) -> dict | None: ...
    def upload(self, folder_id: str, name: str, data: bytes, file_id: str | None = None) -> dict: ...


class GoogleDriveClient:
    """Google Drive API v3 bằng service account (cần google-auth). CHƯA kiểm live — thiếu tài khoản ACUD."""
    API = "https://www.googleapis.com/drive/v3"
    UPLOAD = "https://www.googleapis.com/upload/drive/v3"

    def __init__(self, sa_file: str):
        from google.oauth2 import service_account
        import google.auth.transport.requests as gtr
        self._creds = service_account.Credentials.from_service_account_file(
            sa_file, scopes=["https://www.googleapis.com/auth/drive"])
        self._req = gtr.Request()
        import httpx
        self._http = httpx.Client(timeout=120)

    def _h(self):
        if not self._creds.valid:
            self._creds.refresh(self._req)
        return {"Authorization": f"Bearer {self._creds.token}"}

    def list_changes(self, folder_id, cursor):
        if not cursor:
            r = self._http.get(f"{self.API}/changes/startPageToken", headers=self._h(), params={"supportsAllDrives": True})
            r.raise_for_status()
            cursor = r.json()["startPageToken"]
            # lần đầu: liệt kê toàn bộ thư mục như thay đổi
            r = self._http.get(f"{self.API}/files", headers=self._h(), params={
                "q": f"'{folder_id}' in parents and trashed=false", "supportsAllDrives": True, "includeItemsFromAllDrives": True,
                "fields": "files(id,name,md5Checksum,headRevisionId,mimeType,size)"})
            r.raise_for_status()
            return [{"file_id": f["id"], "removed": False, "file": f} for f in r.json().get("files", [])], cursor
        out = []
        token = cursor
        while True:
            r = self._http.get(f"{self.API}/changes", headers=self._h(), params={
                "pageToken": token, "supportsAllDrives": True, "includeItemsFromAllDrives": True,
                "fields": "nextPageToken,newStartPageToken,changes(fileId,removed,file(id,name,md5Checksum,headRevisionId,parents,trashed,size))"})
            r.raise_for_status()
            d = r.json()
            for c in d.get("changes", []):
                f = c.get("file") or {}
                if c.get("removed") or f.get("trashed"):
                    out.append({"file_id": c["fileId"], "removed": True, "file": f})
                elif folder_id in (f.get("parents") or []):
                    out.append({"file_id": c["fileId"], "removed": False, "file": f})
            if d.get("nextPageToken"):
                token = d["nextPageToken"]
                continue
            return out, d.get("newStartPageToken", token)

    def download(self, file_id):
        meta = self.get_meta(file_id)
        r = self._http.get(f"{self.API}/files/{file_id}", headers=self._h(), params={"alt": "media", "supportsAllDrives": True})
        r.raise_for_status()
        return r.content, meta

    def get_meta(self, file_id):
        r = self._http.get(f"{self.API}/files/{file_id}", headers=self._h(), params={
            "fields": "id,name,md5Checksum,headRevisionId,size", "supportsAllDrives": True})
        if r.status_code == 404:
            return None
        r.raise_for_status()
        return r.json()

    def find_in_folder(self, folder_id, name):
        r = self._http.get(f"{self.API}/files", headers=self._h(), params={
            "q": f"'{folder_id}' in parents and name='{name.replace(chr(39), '')}' and trashed=false",
            "fields": "files(id,name,md5Checksum,headRevisionId)", "supportsAllDrives": True, "includeItemsFromAllDrives": True})
        r.raise_for_status()
        files = r.json().get("files", [])
        return files[0] if files else None

    def upload(self, folder_id, name, data, file_id=None):
        meta = {"name": name} if file_id else {"name": name, "parents": [folder_id]}
        boundary = "acudbrain" + hashlib.sha256(data).hexdigest()[:16]
        body = (f"--{boundary}\r\nContent-Type: application/json; charset=UTF-8\r\n\r\n{json.dumps(meta)}\r\n"
                f"--{boundary}\r\nContent-Type: application/octet-stream\r\n\r\n").encode() + data + f"\r\n--{boundary}--".encode()
        url = f"{self.UPLOAD}/files" + (f"/{file_id}" if file_id else "")
        method = self._http.patch if file_id else self._http.post
        r = method(url, headers={**self._h(), "Content-Type": f"multipart/related; boundary={boundary}"},
                   params={"uploadType": "multipart", "supportsAllDrives": True, "fields": "id,md5Checksum,headRevisionId"},
                   content=body)
        r.raise_for_status()
        return r.json()


def drive_client() -> DriveClient | None:
    s = get_settings()
    if not s.drive_service_account_file or not os.path.exists(s.drive_service_account_file):
        return None
    return GoogleDriveClient(s.drive_service_account_file)


def _state(db, project_id, connector) -> ConnectorState:
    st = db.query(ConnectorState).filter_by(project_id=project_id, connector=connector).one_or_none()
    if st is None:
        st = ConnectorState(project_id=project_id, connector=connector, status="idle", config={})
        db.add(st)
        db.flush()
    return st


def sync_drive_input(db, actor_id, project: Project, client: DriveClient, folder_id: str) -> dict:
    """Changes cursor: tải staging, kiểm hash, tạo source_version mới, rồi mới commit cursor (cùng giao dịch)."""
    from .sources import ingest
    st = _state(db, project.id, "drive")
    changes, new_cursor = client.list_changes(folder_id, st.cursor)
    stats = {"new_versions": 0, "tombstoned": 0, "skipped": 0}
    for ch in changes:
        fid = ch["file_id"]
        existing = db.query(SourceVersion).filter_by(project_id=project.id, drive_file_id=fid).order_by(SourceVersion.version_no.desc()).first()
        if ch["removed"]:
            if existing:
                src = db.get(Source, existing.source_id)
                src.status = "tombstoned"  # không xoá bản đã dùng
                stats["tombstoned"] += 1
            continue
        f = ch["file"]
        if existing and existing.drive_revision and existing.drive_revision == f.get("headRevisionId"):
            stats["skipped"] += 1
            continue
        data, meta = client.download(fid)
        md5 = meta.get("md5Checksum") or f.get("md5Checksum")
        if md5 and hashlib.md5(data).hexdigest() != md5:
            raise IOError(f"Drive: checksum không khớp cho {fid} — không commit cursor")
        ingest(db, project_id=project.id, actor_id=actor_id, filename=meta.get("name") or f.get("name", fid), data=data,
               source_id=existing.source_id if existing else None, origin="drive",
               drive_file_id=fid, drive_revision=meta.get("headRevisionId") or f.get("headRevisionId"))
        stats["new_versions"] += 1
    st.cursor = new_cursor
    st.status = "ok"
    st.last_sync_at = utcnow()
    return stats


def handle_drive(db, ob: Outbox, client: DriveClient | None = None) -> str:
    """Đẩy bản xuất chính thức lên Drive output/. Bản trên Drive bị sửa ngoài hệ thống => inbox, không ghi đè."""
    from .. import storage
    from ..models import ExportFile
    client = client or drive_client()
    ev = db.get(Event, ob.event_id)
    st = _state(db, ev.project_id, "drive")
    folder = get_settings().drive_output_folder_id or db.get(Project, ev.project_id).drive_folder_id
    if client is None or not folder:
        st.status = "not_configured"
        st.last_error = "Drive chưa cấu hình (service account / thư mục output) — bỏ qua, không thử lại"
        return "skipped"
    rel = db.query(Release).filter_by(project_id=ev.project_id, code=ev.payload["release"]).one()
    uploaded = dict((st.config or {}).get("uploaded", {}))
    conflicts = 0
    for ef in db.query(ExportFile).filter_by(release_id=rel.id):
        data = storage.get_bytes(ef.storage_key)
        remote = client.find_in_folder(folder, ef.filename)
        if remote:
            ours = uploaded.get(ef.filename)
            if ours and remote.get("md5Checksum") != ours.get("md5"):
                db.add(InboxItem(project_id=ev.project_id, origin="drive", ref=remote["id"], kind="external_edit",
                                 detail={"file": ef.filename, "message": "Tệp trên Drive bị sửa ngoài hệ thống — không ghi đè"}))
                conflicts += 1
                continue
            if remote.get("md5Checksum") == hashlib.md5(data).hexdigest():
                continue
            res = client.upload(folder, ef.filename, data, file_id=remote["id"])
        else:
            res = client.upload(folder, ef.filename, data)
        uploaded[ef.filename] = {"id": res.get("id"), "md5": res.get("md5Checksum") or hashlib.md5(data).hexdigest()}
    st.config = {**(st.config or {}), "uploaded": uploaded}
    st.last_sync_at = utcnow()
    if conflicts:
        st.status = "conflict"
        emit(db, ev.project_id, "SYNC_CONFLICT", {"connector": "drive", "message": f"{conflicts} tệp bị sửa ngoài hệ thống"})
        return "conflict"
    st.status = "ok"
    return "done"


HANDLERS = {"git": handle_git, "drive": handle_drive}


def process_outbox(db, consumers=("git", "drive"), limit: int = 50) -> dict:
    stats = {"done": 0, "failed": 0, "conflict": 0, "dedup": 0}
    rows = (db.query(Outbox).filter(Outbox.status.in_(("pending", "failed")), Outbox.consumer.in_(consumers),
                                    Outbox.next_attempt_at <= utcnow(), Outbox.attempts < MAX_ATTEMPTS)
            .order_by(Outbox.created_at).with_for_update(skip_locked=True).limit(limit).all())
    for ob in rows:
        if db.get(ProcessedEvent, (ob.consumer, ob.event_id)):
            ob.status = "done"
            stats["dedup"] += 1
            continue
        sp = db.begin_nested()
        try:
            res = HANDLERS[ob.consumer](db, ob)
            ob.status = res if res in ("conflict", "skipped") else "done"
            ob.last_error = None
            db.add(ProcessedEvent(consumer=ob.consumer, event_id=ob.event_id))
            sp.commit()
            key = res if res in ("conflict", "skipped") else "done"
            stats[key] = stats.get(key, 0) + 1
        except Exception as exc:
            sp.rollback()
            ob.attempts += 1
            ob.status = "failed"
            ob.last_error = f"{type(exc).__name__}: {str(exc)[:300]}"
            ob.next_attempt_at = utcnow() + timedelta(seconds=min(3600, 30 * 2 ** ob.attempts))
            stats["failed"] += 1
    return stats
