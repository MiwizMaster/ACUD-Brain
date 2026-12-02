"use client";
import { Action, Badge, Card, ErrorBox, Field, useData } from "@/components/ui";
import { del, patch, post } from "@/lib/api";
import { fmtTime, fmtUsd, providerLabel, ROLE } from "@/lib/labels";
import { useState } from "react";

export default function Overview({ pid, project, reload }: { pid: string; project: any; reload: () => void }) {
  const usage = useData<any>(`/projects/${pid}/usage`);
  const members = useData<any[]>(`/projects/${pid}/members`);
  const users = useData<any[]>(project.role === "project_lead" ? "/directory/users" : null);
  const conn = useData<any>(`/projects/${pid}/connectors`);
  const inbox = useData<any[]>(`/projects/${pid}/inbox`);
  const decisions = useData<any[]>(`/projects/${pid}/decisions`);
  const [limit, setLimit] = useState("");
  const [nm, setNm] = useState({ user_id: "", role: "specialist" });
  const lead = project.role === "project_lead";
  return (
    <div className="grid2">
      <Card title="Thông tin dự án">
        <table><tbody>
          {[["Hồ sơ mẫu", project.profile_code], ["Loại / cấp", `${project.plan_type || "-"} / ${project.plan_level || "-"}`],
            ["Ngày áp dụng pháp lý", project.legal_date], ["Ranh giới", project.boundary_name || "-"],
            ["Năm hiện trạng → mục tiêu", `${project.base_year ?? "-"} → ${project.target_year ?? "-"}`],
            ["Nhiệm vụ đã duyệt", project.approved_task_ref || "-"], ["Drive", project.drive_folder_id || "chưa cấu hình"],
            ["Git", project.git_repo || "kho mirror nội bộ"]].map(([k, v]) => <tr key={k}><th>{k}</th><td>{v}</td></tr>)}
        </tbody></table>
        {lead && <div className="row" style={{ marginTop: 8 }}>
          <Action label={project.paused ? "Tiếp tục cho AI chạy" : "Tạm dừng mọi tác vụ AI"} kind={project.paused ? "primary" : "danger"}
            run={async () => { await patch(`/projects/${pid}`, { paused: !project.paused }, { "If-Match": String(project.version) }); reload(); }} />
        </div>}
      </Card>
      <Card title="Chi phí AI (ước tính)">
        <ErrorBox error={usage.error} />
        {usage.data && <>
          <p>Đã dùng <b>{fmtUsd(usage.data.budget.spent_estimated_usd)}</b> · đang giữ chỗ {fmtUsd(usage.data.budget.reserved_usd)} · hạn mức <b>{fmtUsd(usage.data.budget.limit_usd)}</b></p>
          <table><thead><tr><th>Provider</th><th>Lượt</th><th>Token vào/ra</th><th>Chi phí</th></tr></thead>
            <tbody>{usage.data.by_provider.map((r: any, i: number) => <tr key={i}><td>{providerLabel(r.provider)}</td><td>{r.calls}</td>
              <td>{r.input_tokens.toLocaleString("vi-VN")} / {r.output_tokens.toLocaleString("vi-VN")}</td><td>{fmtUsd(r.cost_usd)}{r.is_estimate ? " (ước tính)" : ""}</td></tr>)}</tbody></table>
          <small className="muted">{usage.data.note}</small>
          {lead && <div className="row" style={{ marginTop: 8 }}>
            <input style={{ maxWidth: 140 }} type="number" placeholder="Hạn mức mới" value={limit} onChange={(e) => setLimit(e.target.value)} />
            <Action label="Đổi hạn mức" run={async () => { await patch(`/projects/${pid}/budget`, { limit_usd: Number(limit) }); usage.reload(); }} />
          </div>}
        </>}
      </Card>
      <Card title="Thành viên">
        <table><tbody>{members.data?.map((m) => <tr key={m.user_id}><td>{m.full_name}<br /><small className="muted">{m.email}</small></td><td>{ROLE[m.role]}</td>
          <td>{lead && <Action label="Gỡ" kind="danger" confirm="Gỡ thành viên khỏi dự án?" run={async () => { await del(`/projects/${pid}/members/${m.user_id}`); members.reload(); }} />}</td></tr>)}</tbody></table>
        {lead && users.data && <div className="row" style={{ marginTop: 8 }}>
          <select value={nm.user_id} onChange={(e) => setNm({ ...nm, user_id: e.target.value })}><option value="">– người dùng –</option>
            {users.data.map((u) => <option key={u.id} value={u.id}>{u.full_name}</option>)}</select>
          <select value={nm.role} onChange={(e) => setNm({ ...nm, role: e.target.value })}>{["project_lead", "specialist", "reviewer", "viewer"].map((r) => <option key={r} value={r}>{ROLE[r]}</option>)}</select>
          <Action label="Thêm/đổi vai trò" run={async () => { await post(`/projects/${pid}/members`, nm); members.reload(); }} />
        </div>}
      </Card>
      <Card title="Kết nối Git / Google Drive" actions={<>
        <Action label="Kiểm tra" run={async () => { const r = await post(`/projects/${pid}/connectors/test`); alert(JSON.stringify(r, null, 2)); }} />
        <Action label="Đồng bộ ngay" run={async () => { await post(`/projects/${pid}/connectors/sync`); conn.reload(); inbox.reload(); }} /></>}>
        <ErrorBox error={conn.error} />
        <table><tbody>{conn.data?.connectors.map((c: any) => <tr key={c.connector}><td>{c.connector}</td><td><Badge status={c.status}>{c.status}</Badge></td>
          <td>{fmtTime(c.last_sync_at)}</td><td className="muted">{c.last_error}</td></tr>)}</tbody></table>
        {conn.data?.problems?.length > 0 && <p><Badge status="bad">{conn.data.problems.length} sự kiện đồng bộ lỗi/xung đột</Badge></p>}
        <h4>Inbox (thay đổi ngoài hệ thống cần đối chiếu)</h4>
        {inbox.data?.length ? <table><tbody>{inbox.data.map((i) => <tr key={i.id}><td>{i.origin}</td><td>{i.kind}</td><td>{i.detail?.message || i.detail?.subject || i.ref}</td>
          <td><Badge status={i.status}>{i.status}</Badge></td>
          <td>{i.status !== "resolved" && <Action label="Đã xử lý" run={async () => { await patch(`/projects/${pid}/inbox/${i.id}`, { status: "resolved" }); inbox.reload(); }} />}</td></tr>)}</tbody></table>
          : <p className="muted">Trống.</p>}
      </Card>
      <Card title="Sổ quyết định">
        <table><tbody>{decisions.data?.slice(0, 30).map((d) => <tr key={d.id}><td>{d.code}</td><td>{d.kind}</td><td>{d.decision}</td><td>{d.actor_name}</td><td>{fmtTime(d.created_at)}</td><td className="muted">{d.comment}</td></tr>)}</tbody></table>
      </Card>
    </div>
  );
}
