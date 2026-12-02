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
    elif args.cmd == "create-user":
        from .models import User
        from .passwords import hash_password
        pw = os.environ.get("ACUD_NEW_USER_PASSWORD") or getpass.getpass("Mật khẩu (>=12 ký tự): ")
        with session_scope() as db:
            db.add(User(email=args.email.lower(), full_name=args.name, password_hash=hash_password(pw),
                        system_role=None if args.role == "none" else args.role))
        print("Đã tạo người dùng.")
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
