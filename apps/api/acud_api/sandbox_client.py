"""Gửi phép tính sang service `sandbox` (container network_mode: none) qua thư mục dùng chung."""
from __future__ import annotations

import json
import os
import time
import uuid
from pathlib import Path

from brain_core.sandbox import SandboxResult

from .config import get_settings


def run_via_service(code: str, inputs: dict, timeout_s: int = 30) -> SandboxResult:
    base = Path(get_settings().sandbox_dir)
    (base / "jobs").mkdir(parents=True, exist_ok=True)
    (base / "results").mkdir(parents=True, exist_ok=True)
    jid = uuid.uuid4().hex
    tmp = base / "jobs" / f".{jid}.tmp"
    tmp.write_text(json.dumps({"code": code, "inputs": inputs}), encoding="utf-8")
    os.replace(tmp, base / "jobs" / f"{jid}.json")
    res = base / "results" / f"{jid}.json"
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        if res.exists():
            d = json.loads(res.read_text(encoding="utf-8"))
            res.unlink(missing_ok=True)
            return SandboxResult(d["ok"], d.get("result"), d.get("stdout", ""), d.get("error", ""))
        time.sleep(0.2)
    return SandboxResult(False, None, "", "Sandbox không phản hồi (service sandbox có chạy không?)")
