"use client";
import { useState } from "react";
import { useMe } from "@/components/Shell";
import { Action, Badge, Card, ErrorBox, Field, Note, Tabs, useData } from "@/components/ui";
import { patch, post, put } from "@/lib/api";
import { fmtTime, providerLabel, ROLE, STAGE } from "@/lib/labels";

function Users() {
  const users = useData<any[]>("/admin/users");
  const [f, setF] = useState({ email: "", full_name: "", password: "", system_role: "" });
  return (
    <>
      <Card title="Tạo người dùng">
        <div className="grid3">
          <Field label="Email"><input value={f.email} onChange={(e) => setF({ ...f, email: e.target.value })} /></Field>
          <Field label="Họ tên"><input value={f.full_name} onChange={(e) => setF({ ...f, full_name: e.target.value })} /></Field>
          <Field label="Mật khẩu tạm (≥ 12 ký tự)"><input type="password" value={f.password} onChange={(e) => setF({ ...f, password: e.target.value })} /></Field>
          <Field label="Vai trò hệ thống"><select value={f.system_role} onChange={(e) => setF({ ...f, system_role: e.target.value })}>
            <option value="">Người dùng thường</option><option value="company_admin">Quản trị công ty</option><option value="system_admin">Quản trị hệ thống</option></select></Field>
        </div>
        <Action kind="primary" label="Tạo" run={async () => { await post("/admin/users", { ...f, system_role: f.system_role || null }); setF({ email: "", full_name: "", password: "", system_role: "" }); users.reload(); }} />
      </Card>
      <Card title="Người dùng">
        <ErrorBox error={users.error} />
        <table><tbody>{users.data?.map((u) => <tr key={u.id}><td>{u.full_name}</td><td>{u.email}</td><td>{u.system_role ? ROLE[u.system_role] : "-"}</td>
          <td>{u.is_active ? <Badge status="ok">hoạt động</Badge> : <Badge status="bad">đã khoá</Badge>}</td>
          <td><Action label={u.is_active ? "Khoá" : "Mở khoá"} kind={u.is_active ? "danger" : ""} run={async () => { await patch(`/admin/users/${u.id}`, { is_active: !u.is_active }); users.reload(); }} /></td></tr>)}</tbody></table>
      </Card>
    </>
  );
}

function Providers({ isSys }: { isSys: boolean }) {
  const caps = useData<any>("/admin/providers");
  const maps = useData<any[]>("/admin/stage-mappings");
  const opts = ["openai", "anthropic", "gemini", "perplexity", "mock:openai", "mock:anthropic", "mock:gemini", "mock:perplexity"];
  return (
    <>
      <Card title="Nhà cung cấp AI">
        <Note>API key chỉ cấu hình qua biến môi trường/kho bí mật trên máy chủ, không nhập ở giao diện. Model ID phải do ACUD chọn và cấu hình rõ.</Note>
        <ErrorBox error={caps.error} />
        <table><thead><tr><th>Provider</th><th>Đã cấu hình</th><th>Model</th><th>Ghi chú</th></tr></thead>
          <tbody>{caps.data?.providers.map((c: any) => <tr key={c.provider}><td>{providerLabel(c.provider)}</td>
            <td>{c.configured ? <Badge status="ok">sẵn sàng</Badge> : <Badge status="bad">chưa</Badge>}</td><td>{c.model || "-"}</td><td className="muted">{c.reason}</td></tr>)}</tbody></table>
      </Card>
      <Card title="Ánh xạ công đoạn → provider">
        <Note kind="warn">Không tự chuyển sang mô phỏng khi provider thật lỗi. Chọn “mock:…” chỉ để chạy thử; kết quả có nhãn MÔ PHỎNG.</Note>
        <table><thead><tr><th>Công đoạn</th><th>Provider hiện dùng</th><th>Mặc định</th><th>Đổi</th></tr></thead>
          <tbody>{maps.data?.map((m) => <tr key={m.stage}><td>{STAGE[m.stage] || m.stage}</td><td>{providerLabel(m.provider)} {m.explicit && <Badge kind="muted">đặt tay</Badge>}</td>
            <td>{providerLabel(m.default_persona)}</td>
            <td>{isSys ? <select value={m.provider} onChange={async (e) => { await put("/admin/stage-mappings", { stage: m.stage, provider: e.target.value }).catch((x) => alert(x.message)); maps.reload(); }}>
              {opts.map((o) => <option key={o} value={o}>{providerLabel(o)}</option>)}</select> : "-"}</td></tr>)}</tbody></table>
      </Card>
    </>
  );
}

function Health() {
  const h = useData<any>("/admin/health");
  const d = h.data;
  return (
    <Card title="Sức khoẻ hệ thống" actions={<button className="btn" onClick={h.reload}>Tải lại</button>}>
      <ErrorBox error={h.error} />
      {d && <div className="grid3">
        <div className="stat">Môi trường<b>{d.env}</b><small>sandbox: {d.sandbox_mode}</small></div>
        <div className="stat">Hàng đợi<b>{Object.entries(d.queue).map(([k, v]) => `${k}:${v}`).join(" ") || "trống"}</b></div>
        <div className="stat">Outbox (Git/Drive)<b>{Object.entries(d.outbox).map(([k, v]) => `${k}:${v}`).join(" ") || "trống"}</b></div>
        <div className="stat">Tác vụ lỗi 24h<b>{d.provider_failures_24h}</b></div>
        <div className="stat">Ổ đĩa trống<b>{d.disk.free_gb} / {d.disk.total_gb} GB</b></div>
        <div className="stat">Bản sao lưu gần nhất<b>{d.backup_age_hours === null ? "chưa có" : `${d.backup_age_hours} giờ trước`}</b>
          {(d.backup_age_hours === null || d.backup_age_hours > 26) && <Badge status="bad">cần kiểm tra</Badge>}</div>
        <div className="stat">Chuỗi audit<b>{d.audit_chain.ok ? "toàn vẹn" : "BỊ SỬA"}</b><small>{d.audit_chain.rows ?? "?"} bản ghi</small></div>
      </div>}
    </Card>
  );
}

function Audit() {
  const a = useData<any>("/admin/audit?limit=300");
  return (
    <Card title="Nhật ký kiểm toán (siêu dữ liệu)">
      <Note>Quản trị hệ thống chỉ xem siêu dữ liệu (ai, làm gì, lúc nào, hash), không xem nội dung hồ sơ.</Note>
      <ErrorBox error={a.error} />
      {a.data && <p>Chuỗi hash: {a.data.chain.ok ? <Badge status="ok">toàn vẹn</Badge> : <Badge status="bad">bị sửa tại #{a.data.chain.broken_at}</Badge>}</p>}
      <table><thead><tr><th>#</th><th>Lúc</th><th>Hành động</th><th>Đối tượng</th><th>Người</th><th>Hash</th></tr></thead>
        <tbody>{a.data?.items.map((r: any) => <tr key={r.id}><td>{r.id}</td><td>{fmtTime(r.ts)}</td><td>{r.action}</td><td>{r.target_type} {String(r.target_id || "").slice(0, 8)}</td>
          <td>{String(r.actor_id || "hệ thống").slice(0, 8)}</td><td><small>{String(r.row_hash).slice(0, 12)}…</small></td></tr>)}</tbody></table>
    </Card>
  );
}

export default function Page() {
  const me = useMe();
  const [tab, setTab] = useState("users");
  const isSys = me?.user.system_role === "system_admin";
  if (me && !me.user.system_role) return <p>Chỉ quản trị mới vào được trang này.</p>;
  const tabs: [string, string][] = [["users", "Người dùng"], ["providers", "AI & ánh xạ"], ["health", "Sức khoẻ"], ...(isSys ? [["audit", "Audit"] as [string, string]] : [])];
  return (
    <>
      <h1>Quản trị</h1>
      <Tabs tabs={tabs} value={tab} onChange={setTab} />
      {tab === "users" && <Users />}
      {tab === "providers" && <Providers isSys={isSys} />}
      {tab === "health" && <Health />}
      {tab === "audit" && isSys && <Audit />}
    </>
  );
}
