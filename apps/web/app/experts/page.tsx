"use client";
import { useMemo, useState } from "react";
import { useMe } from "@/components/Shell";
import { Action, Badge, ErrorBox, Field, Markdown, Note, Tabs, useData } from "@/components/ui";
import { patch, post } from "@/lib/api";
import { fmtTime, providerLabel } from "@/lib/labels";

const GUIDE: Record<string, string[]> = {
  van_phong: ["Anh/chị thường mở đầu một mục hiện trạng thế nào?", "Những từ/cách diễn đạt nên tránh trong thuyết minh?", "Dán một đoạn văn mẫu anh/chị cho là chuẩn."],
  tu_duy: ["Khi nhận bộ số liệu mới, anh/chị kiểm tra điều gì đầu tiên?", "Dấu hiệu nào cho thấy số liệu đáng ngờ?", "Anh/chị cân nhắc các phương án theo thứ tự nào?"],
  bai_hoc: ["Một lần hồ sơ bị trả lại hoặc phải sửa lớn: vì sao, rút ra gì?", "Sai sót hay gặp ở bộ môn này?"],
  checklist: ["Liệt kê các bước kiểm tra trước khi trình duyệt một mục."],
  vi_du: ["Dán đoạn thuyết minh/bảng mẫu tốt từ hồ sơ cũ đã được phép dùng (hoặc tải tệp lên)."],
  thuat_ngu: ["Thuật ngữ nào hay bị dùng sai? Định nghĩa đúng là gì?"],
};

function initials(name: string) {
  const w = name.replace(/\(.*?\)/g, "").split(/[\s–-]+/).filter(Boolean);
  return ((w[0]?.[0] || "") + (w[1]?.[0] || "")).toUpperCase();
}

function Learn({ code, kinds, reload }: { code: string; kinds: Record<string, string>; reload: () => void }) {
  const [f, setF] = useState({ kind: "tu_duy", title: "", content: "", source_person: "", source_note: "" });
  const [file, setFile] = useState<File | null>(null);
  const set = (k: string) => (e: any) => setF({ ...f, [k]: e.target.value });
  return (
    <div className="card" style={{ background: "#fcfcfd" }}>
      <h3>Dạy chuyên gia AI từ kinh nghiệm thực tế</h3>
      <p className="small muted">Ghi lại văn phong, cách tư duy, bài học của chuyên gia ACUD. Mục mới ở trạng thái <b>chờ duyệt</b>; chỉ mục đã duyệt mới được đưa vào hướng dẫn của AI.</p>
      <div className="grid2" style={{ gap: 10 }}>
        <Field label="Loại tri thức"><select value={f.kind} onChange={set("kind")}>{Object.entries(kinds).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select></Field>
        <Field label="Chuyên gia đóng góp"><input value={f.source_person} onChange={set("source_person")} placeholder="VD: KTS. Nguyễn Văn A" /></Field>
      </div>
      <div className="small muted" style={{ marginBottom: 8 }}>Gợi ý câu hỏi: {GUIDE[f.kind]?.join(" · ")}</div>
      <Field label="Tiêu đề"><input value={f.title} onChange={set("title")} placeholder="VD: Đọc số liệu nhà máy xử lý nước thải" /></Field>
      <Field label="Nội dung"><textarea className="prose" value={f.content} onChange={set("content")} style={{ minHeight: 130 }} /></Field>
      <Field label="Bối cảnh (không bắt buộc)"><input value={f.source_note} onChange={set("source_note")} placeholder="VD: Phỏng vấn ngày…, rút từ đồ án … đã được phép dùng" /></Field>
      <div className="row" style={{ justifyContent: "space-between" }}>
        <Action kind="primary" label="Gửi để duyệt" disabled={f.title.length < 3 || f.content.length < 10}
          run={async () => { await post(`/experts/${code}/knowledge`, f); setF({ ...f, title: "", content: "", source_note: "" }); reload(); }} />
        <div className="row">
          <input type="file" accept=".txt,.md,.docx,.pdf,.csv,.xlsx" onChange={(e) => setFile(e.target.files?.[0] || null)} style={{ maxWidth: 220 }} />
          <Action label="Tải văn bản mẫu" disabled={!file} run={async () => {
            const fd = new FormData(); fd.append("file", file!); fd.append("kind", f.kind === "tu_duy" ? "vi_du" : f.kind);
            fd.append("title", f.title); fd.append("source_person", f.source_person); fd.append("source_note", f.source_note);
            await post(`/experts/${code}/knowledge/upload`, fd); setFile(null); reload();
          }} />
        </div>
      </div>
    </div>
  );
}

function Detail({ code, kinds, canApprove, canEdit, onChanged }: { code: string; kinds: Record<string, string>; canApprove: boolean; canEdit: boolean; onChanged: () => void }) {
  const d = useData<any>(`/experts/${code}`, [code]);
  const [tab, setTab] = useState("learn");
  const [edit, setEdit] = useState<string | null>(null);
  const prev = useData<any>(tab === "prompt" ? `/experts/${code}/prompt-preview` : null, [tab, d.data]);
  const a = d.data;
  const reload = () => { d.reload(); onChanged(); };
  if (!a) return <div className="card detail"><ErrorBox error={d.error} /><p className="muted">Đang tải…</p></div>;
  const approved = a.knowledge.filter((k: any) => k.status === "approved").length;
  const proposed = a.knowledge.filter((k: any) => k.status === "proposed").length;
  return (
    <div className="card detail">
      <div className="row" style={{ gap: 12, alignItems: "flex-start" }}>
        <div className={`avatar ${a.kind === "provider" ? "ai" : ""}`} style={{ width: 48, height: 48 }}>{initials(a.name)}</div>
        <div style={{ flex: 1, minWidth: 0 }}>
          <h3 style={{ fontSize: 17 }}>{a.name}</h3>
          <div className="small muted">{a.summary}</div>
          <div className="row" style={{ marginTop: 6, gap: 6 }}>
            <Badge kind="muted">AI: {providerLabel(a.provider)}</Badge><Badge kind="muted">Hồ sơ v{a.version}</Badge>
            <Badge status="ok">{approved} tri thức đã duyệt</Badge>{proposed > 0 && <Badge status="warn">{proposed} chờ duyệt</Badge>}
          </div>
        </div>
      </div>
      <div style={{ marginTop: 12 }}>
        <Tabs tabs={[["learn", "Học từ chuyên gia"], ["profile", "Hồ sơ vai trò"], ["prompt", "AI nhận được gì"]]} value={tab} onChange={setTab} />
      </div>
      {tab === "profile" && (edit !== null ? <>
        <textarea style={{ minHeight: 360 }} value={edit} onChange={(e) => setEdit(e.target.value)} />
        <div className="row"><Action kind="primary" label="Lưu phiên bản mới" run={async () => { await patch(`/admin/agents/${a.code}`, { about_md: edit }); setEdit(null); reload(); }} />
          <button className="btn" onClick={() => setEdit(null)}>Huỷ</button></div>
      </> : <>
        {canEdit && <div className="row" style={{ justifyContent: "flex-end" }}><button className="btn sm" onClick={() => setEdit(a.about_md)}>Sửa hồ sơ vai trò</button></div>}
        <Markdown text={a.about_md} />
        <p className="small muted">Cập nhật {fmtTime(a.updated_at)}. Mỗi lần sửa tạo phiên bản mới và ghi nhật ký.</p>
      </>)}
      {tab === "prompt" && <>
        <Note>Đây là phần hướng dẫn vai trò mà AI nhận kèm mỗi tác vụ (chưa gồm quy tắc chung, nhiệm vụ và dữ liệu snapshot).</Note>
        <pre className="small" style={{ background: "#fafafb", border: "1px solid var(--line)", borderRadius: 10, padding: 12, maxHeight: 460, overflow: "auto" }}>{prev.data?.text || "…"}</pre>
      </>}
      {tab === "learn" && <>
        <Learn code={a.code} kinds={kinds} reload={reload} />
        {!a.knowledge.length && <p className="muted">Chưa có tri thức nào cho vai trò này.</p>}
        {a.knowledge.map((k: any) => (
          <div key={k.id} className={`kitem ${k.status}`}>
            <div className="row" style={{ justifyContent: "space-between" }}>
              <div className="row" style={{ gap: 6 }}><Badge kind="muted">{k.kind_label}</Badge>{k.is_demo && <Badge kind="demo">DEMO</Badge>}
                <Badge status={k.status === "approved" ? "ok" : k.status === "proposed" ? "warn" : "muted"}>{k.status === "approved" ? "Đã duyệt" : k.status === "proposed" ? "Chờ duyệt" : "Ngừng dùng"}</Badge>
                {k.flags?.length > 0 && <Badge status="bad">Nghi chứa câu lệnh lạ</Badge>}</div>
              {canApprove && <div className="row" style={{ gap: 4 }}>
                {k.status !== "approved" && <Action kind="primary" label="Duyệt" run={async () => { await post(`/experts/knowledge/${k.id}/status`, { status: "approved" }); reload(); }} />}
                {k.status !== "retired" && <Action label="Ngừng dùng" run={async () => { await post(`/experts/knowledge/${k.id}/status`, { status: "retired" }); reload(); }} />}
              </div>}
            </div>
            <b style={{ display: "block", marginTop: 6 }}>{k.title}</b>
            <p>{k.content.length > 600 ? k.content.slice(0, 600) + "…" : k.content}</p>
            <div className="small muted">{k.source_person || "Không ghi tên"}{k.source_note ? ` · ${k.source_note}` : ""} · gửi bởi {k.created_by_name || "?"} {fmtTime(k.created_at)}
              {k.approved_by_name && ` · duyệt bởi ${k.approved_by_name}`}</div>
          </div>))}
      </>}
    </div>
  );
}

export default function Page() {
  const me = useMe();
  const { data, error, reload } = useData<any>("/experts");
  const [sel, setSel] = useState<string>("");
  const [q, setQ] = useState("");
  const isAdmin = !!me?.user.system_role;
  const groups = useMemo(() => (data?.groups || []).map((g: any) => ({
    ...g, agents: data.agents.filter((a: any) => a.group === g.code && (!q || (a.name + a.summary).toLowerCase().includes(q.toLowerCase()))),
  })), [data, q]);
  const current = sel || data?.agents?.find((a: any) => a.group === "tong_hop")?.code || "";
  const totals = data ? { n: data.agents.length, k: data.agents.reduce((s: number, a: any) => s + a.knowledge.approved, 0), p: data.agents.reduce((s: number, a: any) => s + a.knowledge.proposed, 0) } : null;
  return (
    <>
      <div className="page-head">
        <div><div className="eyebrow">AI experts</div><h1>Chuyên gia AI</h1>
          <p>Mỗi chuyên gia AI là một hồ sơ vai trò có phiên bản, học thêm từ tri thức của chuyên gia ACUD. AI là trợ lý, không phải chuyên gia có chứng chỉ.</p></div>
        {totals && <div className="row"><Badge kind="muted">{totals.n} vai trò</Badge><Badge status="ok">{totals.k} tri thức đã duyệt</Badge>{totals.p > 0 && <Badge status="warn">{totals.p} chờ duyệt</Badge>}</div>}
      </div>
      <ErrorBox error={error} />
      <div className="experts">
        <div>
          <input placeholder="Tìm chuyên gia: thoát nước, giao thông, pháp lý…" value={q} onChange={(e) => setQ(e.target.value)} style={{ maxWidth: 420 }} />
          {groups.filter((g: any) => g.agents.length).map((g: any) => (
            <div key={g.code}>
              <div className="group-title">{g.name} <span className="badge muted">{g.agents.length}</span></div>
              <div className="xcards">
                {g.agents.map((a: any) => (
                  <button key={a.code} className={`xcard ${current === a.code ? "active" : ""}`} onClick={() => setSel(a.code)}>
                    <div className="top"><div className={`avatar ${a.kind === "provider" ? "ai" : ""}`}>{initials(a.name)}</div><div className="name">{a.name}</div></div>
                    <div className="desc">{a.summary}</div>
                    <div className="row" style={{ gap: 4 }}><Badge kind="muted">{providerLabel(a.provider)}</Badge>
                      {a.knowledge.approved > 0 && <Badge status="ok">{a.knowledge.approved} tri thức</Badge>}
                      {a.knowledge.proposed > 0 && <Badge status="warn">{a.knowledge.proposed} chờ duyệt</Badge>}</div>
                  </button>))}
              </div>
            </div>))}
        </div>
        {current && data && <Detail code={current} kinds={data.kinds} canApprove={isAdmin} canEdit={isAdmin} onChanged={reload} />}
      </div>
    </>
  );
}
