"""Chạy mã tính toán trong sandbox: tiến trình riêng, không mạng, timeout, giới hạn tài nguyên.

Trong Docker Compose, mã được chạy bởi service `sandbox` có `network_mode: none`, read-only rootfs.
Hàm run_code() ở đây là runner dùng chung (cũng được service sandbox gọi). Lớp chặn socket trong
preamble là phòng vệ bổ sung; cô lập mạng thật do container đảm nhiệm.
"""
from __future__ import annotations

import ast
import json
import os
import subprocess
import sys
import tempfile
from dataclasses import dataclass

PREAMBLE = r'''
import json, sys, socket, builtins
def _blocked(*a, **k):
    raise PermissionError("Sandbox: không được dùng mạng")
socket.socket = _blocked
socket.create_connection = _blocked
_real_import = builtins.__import__
_DENY = {"subprocess", "ctypes", "multiprocessing", "urllib", "http", "requests", "httpx", "shutil"}
def _imp(name, *a, **k):
    if name.split(".")[0] in _DENY:
        raise ImportError("Sandbox: module bị chặn: " + name)
    return _real_import(name, *a, **k)
builtins.__import__ = _imp
INPUTS = json.loads(sys.stdin.read())
RESULT = None
'''
POSTAMBLE = r'''
sys.stdout.write("\n__RESULT__" + json.dumps(RESULT, ensure_ascii=False, default=str))
'''


ALLOWED_IMPORTS = {"math", "statistics", "decimal", "fractions", "json", "itertools", "functools",
                   "collections", "datetime", "re", "operator"}
FORBIDDEN_NAMES = {"open", "exec", "eval", "compile", "__import__", "globals", "locals", "vars", "getattr",
                   "setattr", "delattr", "input", "breakpoint", "memoryview", "help", "exit", "quit", "type",
                   "object", "super", "classmethod", "staticmethod", "property", "dir", "id", "sys", "socket",
                   "builtins", "__builtins__", "__loader__", "__spec__"}


class SandboxViolation(ValueError):
    pass


def validate_code(code: str) -> None:
    """Danh sách trắng cú pháp: chỉ tính toán thuần. Chặn import ngoài danh sách, thuộc tính bắt đầu bằng '_'
    (đường thoát kinh điển qua __class__/__subclasses__), và các hàm vào/ra, phản chiếu, thực thi động."""
    try:
        tree = ast.parse(code, mode="exec")
    except SyntaxError as exc:
        raise SandboxViolation(f"Lỗi cú pháp: {exc.msg}") from exc
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for a in node.names:
                if a.name.split(".")[0] not in ALLOWED_IMPORTS:
                    raise SandboxViolation(f"Không cho phép import {a.name}")
        elif isinstance(node, ast.ImportFrom):
            if (node.module or "").split(".")[0] not in ALLOWED_IMPORTS or node.level:
                raise SandboxViolation(f"Không cho phép import từ {node.module}")
        elif isinstance(node, ast.Attribute) and node.attr.startswith("_"):
            raise SandboxViolation(f"Không cho phép truy cập thuộc tính {node.attr}")
        elif isinstance(node, ast.Name) and (node.id in FORBIDDEN_NAMES or node.id.startswith("__")):
            raise SandboxViolation(f"Không cho phép dùng {node.id}")
        elif isinstance(node, (ast.Global, ast.Nonlocal, ast.AsyncFunctionDef, ast.Await)):
            raise SandboxViolation("Cú pháp không được phép trong sandbox")


@dataclass
class SandboxResult:
    ok: bool
    result: object
    stdout: str
    error: str


def _limits(cpu_s: int, mem_mb: int):
    def apply():  # pragma: no cover - chạy trong tiến trình con
        import resource
        resource.setrlimit(resource.RLIMIT_CPU, (cpu_s, cpu_s))
        resource.setrlimit(resource.RLIMIT_AS, (mem_mb * 2**20, mem_mb * 2**20))
        resource.setrlimit(resource.RLIMIT_NOFILE, (32, 32))
        resource.setrlimit(resource.RLIMIT_FSIZE, (1 * 2**20, 1 * 2**20))
        os.setsid()
    return apply


def run_code(code: str, inputs: dict, *, timeout_s: int = 10, mem_mb: int = 256) -> SandboxResult:
    try:
        validate_code(code)
    except SandboxViolation as exc:
        return SandboxResult(False, None, "", f"Bị chặn bởi sandbox: {exc}")
    with tempfile.TemporaryDirectory(prefix="acud-sbx-") as tmp:
        path = os.path.join(tmp, "calc.py")
        with open(path, "w", encoding="utf-8") as f:
            f.write(PREAMBLE + "\n" + code + "\n" + POSTAMBLE)
        try:
            p = subprocess.run([sys.executable, "-I", "-S", path], input=json.dumps(inputs),
                               capture_output=True, text=True, timeout=timeout_s, cwd=tmp,
                               env={"PATH": "/usr/bin:/bin", "LANG": "C.UTF-8"},
                               preexec_fn=_limits(timeout_s, mem_mb))
        except subprocess.TimeoutExpired:
            return SandboxResult(False, None, "", "Hết thời gian chạy (timeout)")
        out = p.stdout
        if p.returncode != 0 or "__RESULT__" not in out:
            return SandboxResult(False, None, out[-2000:], (p.stderr or "lỗi không xác định")[-2000:])
        body, _, res = out.rpartition("__RESULT__")
        try:
            return SandboxResult(True, json.loads(res), body[-2000:], "")
        except json.JSONDecodeError:
            return SandboxResult(False, None, body[-2000:], "Kết quả không phải JSON")
