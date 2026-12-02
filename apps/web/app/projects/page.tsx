"use client";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { useMe } from "@/components/Shell";
import { Action, Badge, Card, ErrorBox, Field, Note, useData } from "@/components/ui";
import { post } from "@/lib/api";
import { fmtTime, ROLE } from "@/lib/labels";

type Member = { user_id: string; role: string };

function Wizard({ onDone, meId }: { onDone: (id: string) => void; meId?: string }) {
  const profiles = useData<any[]>("/profiles");
  const users = useData<any[]>("/directory/users");
  const [step, setStep] = useState(1);
  const [f, setF] = useState<any>({ code: "", name: "", profile_code: "DO_AN_QUY_HOACH", plan_type: "", plan_level: "", mode: "lap_moi",
    approved_task_ref: "", map_scale: "", base_year: 2025, target_year: 2040, legal_date: new Date().toISOString().slice(0, 10),
    boundary_name: "", drive_folder_id: "", git_repo: "", budget_usd: 50 });
  const [members, setMembers] = useState<Member[]>([]);
  const [selfLead, setSelfLead] = useState(true);
  const [err, setErr] = useState("");
  const set = (k: string) => (e: any) => setF({ ...f, [k]: e.target.value });
  const prof = profiles.data?.find((p) => p.code === f.profile_code);
  return (
    <Card title={`Khởi tạo dự án – bước ${step}/4`}>
      {step === 1 && <>
        <Field label="Hồ sơ mẫu (profile)">
          <select value={f.profile_code} onChange={set("profile_code")}>{profiles.data?.map((p) => <option key={p.code} value={p.code}>{p.name}</option>)}</select>
        </Field>
        <div className="grid2">
          <Field label="Mã dự án" hint="Chữ, số, - hoặc _"><input value={f.code} onChange={set("code")} /></Field>
          <Field label="Tên dự án"><input value={f.name} onChange={set("name")} /></Field>
          <Field label="Loại quy hoạch / chương trình"><input value={f.plan_type} onChange={set("plan_type")} placeholder="VD: Quy hoạch chung đô thị" /></Field>
          <Field label="Cấp quy hoạch"><input value={f.plan_level} onChange={set("plan_level")} /></Field>
          <Field label="Hình thức"><select value={f.mode} onChange={set("mode")}><option value="lap_moi">Lập mới</option><option value="dieu_chinh">Điều chỉnh</option></select></Field>
          <Field label="Nhiệm vụ đã duyệt (số hiệu)"><input value={f.approved_task_ref} onChange={set("approved_task_ref")} /></Field>
        </div>
      </>}
      {step === 2 && <div className="grid2">
        <Field label="Ngày áp dụng pháp lý" hint="Căn cứ có hiệu lực sau ngày này sẽ bị kiểm máy báo lỗi"><input type="date" value={f.legal_date} onChange={set("legal_date")} /></Field>
        <Field label="Tên ranh giới"><input value={f.boundary_name} onChange={set("boundary_name")} /></Field>
        <Field label="Năm hiện trạng"><input type="number" value={f.base_year} onChange={set("base_year")} /></Field>
        <Field label="Năm mục tiêu"><input type="number" value={f.target_year} onChange={set("target_year")} /></Field>
        <Field label="Tỷ lệ bản đồ"><input value={f.map_scale} onChange={set("map_scale")} placeholder="1/10.000" /></Field>
        <Field label="Hạn mức chi phí AI (USD, ước tính)"><input type="number" value={f.budget_usd} onChange={set("budget_usd")} /></Field>
        <Field label="Thư mục Google Drive (ID)" hint="Có thể bổ sung sau"><input value={f.drive_folder_id} onChange={set("drive_folder_id")} /></Field>
        <Field label="Kho Git"><input value={f.git_repo} onChange={set("git_repo")} /></Field>
      </div>}
      {step === 3 && <>
        <p className="muted">Phân quyền theo dự án. Người không có trong danh sách sẽ không thấy dự án.</p>
        <label className="row" style={{ marginBottom: 10 }}><input type="checkbox" style={{ width: "auto" }} checked={selfLead} onChange={(e) => setSelfLead(e.target.checked)} />
          Tôi tham gia dự án với vai trò <b>Chủ nhiệm</b> (để tự làm việc trên hồ sơ)</label>
        {members.map((m, i) => (
          <div className="row" key={i} style={{ marginBottom: 6 }}>
            <select value={m.user_id} onChange={(e) => setMembers(members.map((x, j) => j === i ? { ...x, user_id: e.target.value } : x))}>
              <option value="">– chọn người –</option>
              {users.data?.map((u) => <option key={u.id} value={u.id}>{u.full_name} ({u.email})</option>)}
            </select>
            <select value={m.role} onChange={(e) => setMembers(members.map((x, j) => j === i ? { ...x, role: e.target.value } : x))}>
              {["project_lead", "specialist", "reviewer", "viewer"].map((r) => <option key={r} value={r}>{ROLE[r]}</option>)}
            </select>
            <button className="btn danger" onClick={() => setMembers(members.filter((_, j) => j !== i))}>Bỏ</button>
          </div>
        ))}
        <button className="btn" onClick={() => setMembers([...members, { user_id: "", role: "specialist" }])}>+ Thêm thành viên</button>
      </>}
      {step === 4 && prof && <>
        <p>Hệ thống sẽ tạo đề cương <b>{prof.outline.length}</b> mục và ma trận <b>{prof.requirements.length}</b> yêu cầu từ hồ sơ mẫu. Đề cương cần chủ nhiệm duyệt trước khi chạy AI.</p>
        <table><thead><tr><th>Mã</th><th>Mục</th><th>Phụ thuộc</th></tr></thead>
          <tbody>{prof.outline.map((o: any) => <tr key={o.code}><td>{o.code}</td><td>{o.title}</td><td>{o.depends_on.join(", ")}</td></tr>)}</tbody></table>
        <Note kind="warn">Ma trận yêu cầu từ hồ sơ mẫu chỉ là gợi ý; căn cứ pháp lý cụ thể phải được chuyên gia pháp lý xác nhận.</Note>
      </>}
      <ErrorBox error={err || profiles.error} />
      <div className="row" style={{ marginTop: 10 }}>
        {step > 1 && <button className="btn" onClick={() => setStep(step - 1)}>Quay lại</button>}
        {step < 4 && <button className="btn primary" onClick={() => setStep(step + 1)}>Tiếp</button>}
        {step === 4 && <button className="btn primary" onClick={async () => {
          try {
            const body = { ...f, base_year: Number(f.base_year) || null, target_year: Number(f.target_year) || null,
              budget_usd: Number(f.budget_usd) || null,
              members: [...(selfLead && meId ? [{ user_id: meId, role: "project_lead" }] : []), ...members.filter((m) => m.user_id && m.user_id !== meId)] };
            const p = await post("/projects", body);
            onDone(p.id);
          } catch (e) { setErr((e as Error).message); }
        }}>Tạo dự án</button>}
      </div>
    </Card>
  );
}

function SysAdminHelp() {
  const [f, setF] = useState({ email: "", full_name: "", password: "" });
  const [done, setDone] = useState("");
  return (
    <section className="card">
      <div className="card-head"><h3>Vì sao chưa thấy nút “Khởi tạo dự án”?</h3></div>
      <p>Anh/chị đang đăng nhập bằng tài khoản <b>Quản trị hệ thống</b>. Theo nguyên tắc phân quyền của ACUD Brain, tài khoản này quản lý hạ tầng
        và người dùng, <b>không tạo và không đọc hồ sơ dự án</b>. Dự án do <b>Quản trị công ty</b> (giám đốc/trưởng phòng) tạo.</p>
      <p className="muted">Tạo ngay một tài khoản Quản trị công ty (có thể là email khác của chính anh/chị), đăng xuất rồi đăng nhập bằng tài khoản đó để tạo dự án:</p>
      <div className="grid3">
        <Field label="Email"><input type="email" value={f.email} onChange={(e) => setF({ ...f, email: e.target.value })} /></Field>
        <Field label="Họ tên"><input value={f.full_name} onChange={(e) => setF({ ...f, full_name: e.target.value })} /></Field>
        <Field label="Mật khẩu (≥ 12 ký tự)"><input type="password" value={f.password} onChange={(e) => setF({ ...f, password: e.target.value })} /></Field>
      </div>
      <Action kind="primary" label="Tạo tài khoản Quản trị công ty" disabled={!f.email || !f.full_name || f.password.length < 12}
        run={async () => { await post("/admin/users", { ...f, system_role: "company_admin" }); setDone(f.email); setF({ email: "", full_name: "", password: "" }); }} />
      {done && <Note kind="info">Đã tạo <b>{done}</b>. Đăng xuất (góc trái dưới) và đăng nhập bằng tài khoản này để khởi tạo dự án.</Note>}
    </section>
  );
}

export default function ProjectsPage() {
  const me = useMe();
  const router = useRouter();
  const { data, error } = useData<any[]>("/projects");
  const [wizard, setWizard] = useState(false);
  const canCreate = me?.user.system_role === "company_admin";
  return (
    <>
      <div className="page-head">
        <div><div className="eyebrow">Projects</div><h1>Dự án</h1><p>Đồ án quy hoạch, chương trình phát triển đô thị và các hồ sơ đang thực hiện.</p></div>
        {canCreate && !wizard && <button className="btn primary" onClick={() => setWizard(true)}>+ Khởi tạo dự án</button>}
      </div>
      {wizard && <Wizard meId={me?.user.id} onDone={(id) => router.push(`/projects/${id}`)} />}
      {me?.user.system_role === "system_admin" && <SysAdminHelp />}
      {me && !me.user.system_role && <Note>Dự án do <b>Quản trị công ty</b> khởi tạo; anh/chị sẽ thấy dự án khi được thêm làm thành viên.</Note>}
      <ErrorBox error={error} />
      {data && !data.length && !wizard && <Note>Chưa có dự án nào anh/chị được xem.</Note>}
      {!!data?.length && <Card>
        <table>
          <thead><tr><th>Mã</th><th>Tên</th><th>Hồ sơ mẫu</th><th>Vai trò</th><th>Tiến độ</th><th>Đề cương</th><th>Tạo lúc</th></tr></thead>
          <tbody>{data?.map((p) => (
            <tr key={p.id}><td><div className="row" style={{ gap: 6 }}>{p.is_demo && <Badge kind="demo">DEMO</Badge>}<Link href={`/projects/${p.id}`}>{p.code}</Link></div></td><td>{p.name}</td><td>{p.profile_code}</td>
              <td>{ROLE[p.role] || (p.role ?? "Quản trị (siêu dữ liệu)")}</td><td>{p.progress.approved}/{p.progress.required}</td>
              <td><Badge status={p.outline_status}>{p.outline_status === "APPROVED" ? "Đã duyệt" : "Chưa duyệt"}</Badge></td><td>{fmtTime(p.created_at)}</td></tr>
          ))}</tbody>
        </table>
      </Card>}
    </>
  );
}
