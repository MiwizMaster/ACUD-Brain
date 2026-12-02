"use client";
import { useState } from "react";
import { Action, Badge, Card, ErrorBox, Field, Note, useData } from "@/components/ui";
import { post } from "@/lib/api";
import { fmtTime } from "@/lib/labels";

export default function Metrics({ pid }: { pid: string }) {
  const metrics = useData<any[]>(`/projects/${pid}/metrics`);
  const assumptions = useData<any[]>(`/projects/${pid}/assumptions`);
  const snaps = useData<any[]>(`/projects/${pid}/snapshots`);
  const [corr, setCorr] = useState<Record<string, string>>({});
  const [a, setA] = useState({ code: "", statement: "", value: "", unit: "", rationale: "" });
  const [note, setNote] = useState("");
  const [lockRes, setLockRes] = useState<any>(null);
  return (
    <>
      <Card title="Chỉ tiêu (sổ chỉ tiêu dự án)">
        <Note>Chỉ tiêu trích tự động là <b>ứng viên</b>. Chỉ tiêu đọc từ OCR hoặc có dấu phân cách mơ hồ (ví dụ “6.000”) phải nhập giá trị đã đối chiếu bản gốc.</Note>
        <ErrorBox error={metrics.error} />
        <table>
          <thead><tr><th>Mã</th><th>Định nghĩa</th><th>Giá trị</th><th>Đơn vị</th><th>Kỳ</th><th>Ranh</th><th>Bằng chứng</th><th>Loại</th><th>Xác minh</th><th></th></tr></thead>
          <tbody>{metrics.data?.map((m) => (
            <tr key={m.id}>
              <td>{m.code}</td><td>{m.definition}</td><td>{Number(m.value).toLocaleString("vi-VN")}<br /><small className="muted">gốc: {m.raw_text}</small></td>
              <td>{m.unit}</td><td>{m.period}</td><td>{m.boundary || "-"}</td><td>{m.evidence_code}</td><td>{m.kind}</td>
              <td><Badge status={m.verification}>{m.verification}</Badge>{m.ocr_flag && <Badge status="warn">OCR / mơ hồ</Badge>}</td>
              <td>{m.verification !== "verified" && <div className="row">
                <input style={{ width: 110 }} placeholder="Giá trị đối chiếu" value={corr[m.id] || ""} onChange={(e) => setCorr({ ...corr, [m.id]: e.target.value })} />
                <Action label="Xác minh" run={async () => {
                  const v = corr[m.id]?.replace(/\./g, "").replace(",", ".");
                  await post(`/projects/${pid}/metrics/${m.id}/verify`, { decision: "verified", corrected_value: v ? Number(v) : null, note: v ? "Đối chiếu bản gốc" : "" });
                  metrics.reload();
                }} /></div>}</td>
            </tr>))}</tbody>
        </table>
      </Card>
      <Card title="Giả định">
        <div className="grid3">
          {(["code", "statement", "value", "unit", "rationale"] as const).map((k) => <Field key={k} label={{ code: "Mã", statement: "Nội dung", value: "Giá trị", unit: "Đơn vị", rationale: "Lý do" }[k]}>
            <input value={a[k]} onChange={(e) => setA({ ...a, [k]: e.target.value })} /></Field>)}
        </div>
        <Action label="Thêm giả định" run={async () => { await post(`/projects/${pid}/assumptions`, a); assumptions.reload(); }} />
        <table style={{ marginTop: 8 }}><tbody>{assumptions.data?.map((x) => <tr key={x.id}><td>{x.code}</td><td>{x.statement}</td><td>{x.value} {x.unit}</td>
          <td><Badge status={x.status === "approved" ? "ok" : "warn"}>{x.status}</Badge></td>
          <td>{x.status !== "approved" && <Action label="Duyệt" run={async () => { await post(`/projects/${pid}/assumptions/${x.id}/approve`); assumptions.reload(); }} />}</td></tr>)}</tbody></table>
      </Card>
      <Card title="Snapshot dữ liệu (gói dữ liệu đã khoá cho AI)" actions={<>
        <input placeholder="Ghi chú" value={note} onChange={(e) => setNote(e.target.value)} style={{ width: 220 }} />
        <Action kind="primary" label="Khoá snapshot mới" run={async () => { setLockRes(await post(`/projects/${pid}/snapshots/lock`, { note })); snaps.reload(); }} /></>}>
        <Note>Snapshot gồm phiên bản nguồn đã xác minh mới nhất, bằng chứng và chỉ tiêu đã xác minh, giả định đã duyệt, ranh chính thức. Chọn snapshot mới sẽ đánh dấu <b>Lỗi thời</b> các mục trích dẫn dữ liệu đã đổi.</Note>
        {lockRes && <pre className="alert info">{JSON.stringify({ ...lockRes, snapshot: lockRes.snapshot?.code }, null, 2)}</pre>}
        <table><thead><tr><th>Mã</th><th>Số mục</th><th>Hash</th><th>Khoá lúc</th><th>Ghi chú</th><th></th></tr></thead>
          <tbody>{snaps.data?.map((s) => <tr key={s.id}><td>{s.code} {s.active && <Badge status="ok">đang dùng</Badge>}</td><td>{s.items}</td>
            <td><small>{String(s.hash).slice(0, 16)}…</small></td><td>{fmtTime(s.locked_at)}</td><td>{s.note}</td>
            <td>{!s.active && <Action label="Dùng snapshot này" run={async () => { setLockRes(await post(`/projects/${pid}/snapshots/${s.id}/select`)); snaps.reload(); }} />}</td></tr>)}</tbody></table>
      </Card>
    </>
  );
}
