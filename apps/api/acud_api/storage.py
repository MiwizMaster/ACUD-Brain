"""Kho tệp gốc content-addressed SHA-256, ngoài webroot, bất biến."""
from __future__ import annotations

import hashlib
import os
from pathlib import Path

from .config import get_settings


def root() -> Path:
    p = Path(get_settings().data_dir)
    p.mkdir(parents=True, exist_ok=True)
    return p


def key_for(sha: str) -> str:
    return f"sha256/{sha[:2]}/{sha[2:4]}/{sha}"


def path_for(key: str) -> Path:
    p = (root() / key).resolve()
    if root().resolve() not in p.parents:
        raise ValueError("Khoá lưu trữ không hợp lệ")
    return p


def put_bytes(data: bytes) -> tuple[str, str]:
    sha = hashlib.sha256(data).hexdigest()
    key = key_for(sha)
    p = path_for(key)
    if not p.exists():
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp = p.with_suffix(".tmp-" + os.urandom(4).hex())
        tmp.write_bytes(data)
        if hashlib.sha256(tmp.read_bytes()).hexdigest() != sha:  # kiểm lại byte trước khi commit
            tmp.unlink(missing_ok=True)
            raise IOError("Ghi tệp lỗi: hash không khớp")
        os.replace(tmp, p)
        os.chmod(p, 0o440)
    return sha, key


def get_bytes(key: str) -> bytes:
    return path_for(key).read_bytes()


def staging_dir() -> Path:
    p = root() / "staging"
    p.mkdir(parents=True, exist_ok=True)
    return p
