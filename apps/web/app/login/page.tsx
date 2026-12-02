"use client";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useState } from "react";
import { post } from "@/lib/api";

function LoginForm() {
  const router = useRouter();
  const params = useSearchParams();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);
  return (
    <form className="card login" onSubmit={async (e) => {
      e.preventDefault(); setBusy(true); setErr("");
      try { await post("/auth/login", { email, password }); router.push(params.get("next") || "/"); }
      catch (ex) { setErr((ex as Error).message); } finally { setBusy(false); }
    }}>
      <h1>ACUD Brain</h1>
      <p className="muted">Hệ thống AI doanh nghiệp – triển khai nội bộ ACUD</p>
      <label className="field"><span>Email</span><input type="email" autoComplete="username" value={email} onChange={(e) => setEmail(e.target.value)} required /></label>
      <label className="field"><span>Mật khẩu</span><input type="password" autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} required /></label>
      {err && <div className="alert bad">{err}</div>}
      <button className="btn primary" disabled={busy}>{busy ? "Đang đăng nhập…" : "Đăng nhập"}</button>
    </form>
  );
}

export default function LoginPage() {
  return <Suspense><LoginForm /></Suspense>;
}
