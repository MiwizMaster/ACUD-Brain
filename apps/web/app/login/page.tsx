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
    <div className="login-wrap">
      <div className="login-art">
        <div className="brand" style={{ padding: 0 }}><div className="logo">ACUD</div><div><strong>ACUD Brain</strong><small>In-house AI operating system</small></div></div>
        <div>
          <div className="eyebrow" style={{ color: "#ffb3bf" }}>Urban Intelligence</div>
          <h2>Hệ điều hành AI nội bộ cho quy hoạch và phát triển đô thị</h2>
          <p>Bốn mô hình AI làm việc như một tổ chuyên gia: viết, tính toán, phản biện, đối chứng — trên dữ liệu và quy trình của ACUD, chạy trên máy chủ nội bộ.</p>
        </div>
        <small style={{ color: "#8f909b" }}>Dữ liệu lưu tại máy chủ ACUD · Mọi thao tác được ghi nhật ký</small>
      </div>
      <form className="login" onSubmit={async (e) => {
        e.preventDefault(); setBusy(true); setErr("");
        try { await post("/auth/login", { email, password }); router.push(params.get("next") || "/"); }
        catch (ex) { setErr((ex as Error).message); } finally { setBusy(false); }
      }}>
        <h1>Đăng nhập</h1>
        <p className="muted">Dùng tài khoản do quản trị ACUD Brain cấp.</p>
        <label className="field"><span>Email</span><input type="email" autoComplete="username" value={email} onChange={(e) => setEmail(e.target.value)} required /></label>
        <label className="field"><span>Mật khẩu</span><input type="password" autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} required /></label>
        {err && <div className="alert bad">{err}</div>}
        <button className="btn primary" style={{ width: "100%", padding: "10px" }} disabled={busy}>{busy ? "Đang đăng nhập…" : "Đăng nhập"}</button>
      </form>
    </div>
  );
}

export default function LoginPage() {
  return <Suspense><LoginForm /></Suspense>;
}
