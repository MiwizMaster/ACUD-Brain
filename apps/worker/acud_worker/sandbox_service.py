"""Service sandbox: chạy trong container network_mode: none, rootfs read-only.
Nhận job JSON từ thư mục dùng chung, chạy brain_core.sandbox.run_code, ghi kết quả."""
from __future__ import annotations

import json
import os
import time
from pathlib import Path

from brain_core.sandbox import run_code


def main():
    base = Path(os.environ.get("ACUD_SANDBOX_DIR", "/sandbox"))
    jobs, results = base / "jobs", base / "results"
    jobs.mkdir(parents=True, exist_ok=True)
    results.mkdir(parents=True, exist_ok=True)
    print(f"sandbox: theo dõi {jobs}", flush=True)
    while True:
        for f in sorted(jobs.glob("*.json")):
            try:
                job = json.loads(f.read_text(encoding="utf-8"))
                r = run_code(job["code"], job.get("inputs", {}), timeout_s=int(os.environ.get("SANDBOX_TIMEOUT", "10")))
                out = {"ok": r.ok, "result": r.result, "stdout": r.stdout, "error": r.error}
            except Exception as exc:
                out = {"ok": False, "result": None, "stdout": "", "error": f"{type(exc).__name__}"}
            tmp = results / f".{f.stem}.tmp"
            tmp.write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")
            os.replace(tmp, results / f"{f.stem}.json")
            f.unlink(missing_ok=True)
        time.sleep(0.2)


if __name__ == "__main__":
    main()
