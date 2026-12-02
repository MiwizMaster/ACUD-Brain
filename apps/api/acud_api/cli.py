"""CLI quản trị: python -m acud_api.cli <lệnh>"""
from __future__ import annotations

import argparse
import getpass
import os
import sys

from .db import session_scope


def main(argv=None):
    ap = argparse.ArgumentParser(prog="acud-api")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("seed", help="Nạp vai trò/profile/agent (idempotent)")
    b = sub.add_parser("bootstrap-admin", help="Tạo system_admin đầu tiên (chạy một lần)")
    b.add_argument("--email", required=True)
    b.add_argument("--name", default="Quản trị hệ thống")
    u = sub.add_parser("create-user")
    u.add_argument("--email", required=True)
    u.add_argument("--name", required=True)
    u.add_argument("--role", choices=["company_admin", "system_admin", "none"], default="none")
    sub.add_parser("verify-audit", help="Kiểm chuỗi hash audit")
    sub.add_parser("process-outbox")
    sub.add_parser("run-tasks", help="Chạy hàng đợi tác vụ một lượt (không cần Celery)")
    sub.add_parser("provider-smoke", help="Gọi thử 1 lượt ngắn tới từng provider đã có key+model (tốn vài token)")
    d = sub.add_parser("demo-seed", help="Tạo dữ liệu MINH HOẠ (DEMO) để xem trước — chỉ dùng trên máy thử")
    d.add_argument("--yes", action="store_true", help="Không hỏi lại")
    args = ap.parse_args(argv)

    from .bootstrap import bootstrap_admin, seed
    if args.cmd == "seed":
        with session_scope() as db:
            seed(db)
        print("Đã nạp dữ liệu nền.")
    elif args.cmd == "bootstrap-admin":
        pw = os.environ.get("ACUD_BOOTSTRAP_PASSWORD") or getpass.getpass("Mật khẩu (>=12 ký tự): ")
        with session_scope() as db:
            seed(db)
            bootstrap_admin(db, args.email, args.name, pw)
        print("Đã tạo system_admin. Xoá ACUD_BOOTSTRAP_PASSWORD khỏi môi trường nếu đã đặt.")
    elif args.cmd == "demo-seed":
        if os.environ.get("ACUD_ENV") == "production" and not args.yes:
            print("Máy đang đặt ACUD_ENV=production. Dữ liệu DEMO chỉ nên tạo trên máy thử. Thêm --yes nếu chắc chắn.")
            sys.exit(2)
        from .demo import seed_demo
        with session_scope() as db:
            seed(db)
        res = seed_demo(os.environ.get("ACUD_DEMO_PASSWORD"))
        print("\nTài khoản minh hoạ (mật khẩu chung, chỉ in một lần — hãy lưu lại):")
        for email, name in res["users"]:
            print(f"  {email:30s} {name}")
        print(f"  Mật khẩu: {res['password']}")
        print("Dự án minh hoạ: " + ", ".join(res["projects"]))
    elif args.cmd == "create-user":
        from .models import User
        from .passwords import hash_password
        pw = os.environ.get("ACUD_NEW_USER_PASSWORD") or getpass.getpass("Mật khẩu (>=12 ký tự): ")
        from .audit import audit
        with session_scope() as db:
            u = User(email=args.email.lower(), full_name=args.name, password_hash=hash_password(pw),
                     system_role=None if args.role == "none" else args.role)
            db.add(u)
            db.flush()
            audit(db, actor_id=None, action="user.create.cli", target_type="user", target_id=u.id,
                  after={"email": u.email, "role": u.system_role})
        print("Đã tạo người dùng.")
    elif args.cmd == "provider-smoke":
        import uuid as _u
        from brain_core.contracts import Stage, TaskEnvelope
        from brain_core.providers import build_registry
        from brain_core.providers.base import GenerateRequest, ProviderError
        from .config import get_settings
        reg = build_registry(get_settings().provider_settings())
        failed = 0
        for name in ("openai", "anthropic", "gemini", "perplexity"):
            p = reg.get(name)
            ok, why = p.configured()
            if not ok:
                print(f"{name}: CHƯA CẤU HÌNH — {why}")
                continue
            env = TaskEnvelope(project_id=_u.uuid4(), task_id=_u.uuid4(), stage=Stage.CHAT, role_id="smoke", provider=name,
                               prompt_version="smoke", attempt=1, idempotency_key=_u.uuid4().hex)
            req = GenerateRequest(envelope=env, system="Trả lời ngắn bằng tiếng Việt.",
                                  prompt='Trả về JSON {"content": "ok", "evidence_ids": []}', json_schema={}, max_output_tokens=200)
            try:
                out = p.generate(req)
                print(f"{name}: ĐẠT — model {out.model}, token {out.usage.input_tokens}/{out.usage.output_tokens}, "
                      f"ước tính {out.usage.cost_usd} USD, nội dung {out.content[:40]!r}")
            except ProviderError as exc:
                failed += 1
                print(f"{name}: LỖI — {exc.code}: {exc}")
        sys.exit(1 if failed else 0)
    elif args.cmd == "verify-audit":
        from .audit import verify_chain
        with session_scope() as db:
            r = verify_chain(db)
        print(r)
        sys.exit(0 if r["ok"] else 2)
    elif args.cmd == "process-outbox":
        from .services.connectors import process_outbox
        with session_scope() as db:
            print(process_outbox(db))
    elif args.cmd == "run-tasks":
        from .services.workflow import run_available
        print({"executed": run_available()})


if __name__ == "__main__":
    main()
