"use client";
import { useState } from "react";
import { Action, Badge, Card, ErrorBox, Field, Note, useData } from "@/components/ui";
import { chunkedUpload, get, patch, post } from "@/lib/api";
import { fmtTime } from "@/lib/labels";

const DOC_TYPES: [string, string][] = [["van_ban_phap_ly", "Văn bản pháp lý"], ["quy_hoach", "Đồ án/quy hoạch"], ["thong_ke", "Thống kê/số liệu"],
  ["bao_cao", "Báo cáo"], ["ban_do", "Bản đồ/GIS"], ["nghien_cuu", "Nghiên cứu"], ["khac", "Khác"]];
const CLASS: [string, string][] = [["unclassified", "Chưa phân loại (không gửi AI cloud)"], ["public", "Công khai"],
  ["internal", "Nội bộ"], ["restricted", "Hạn chế (không gửi AI cloud)"]];
const PROVIDERS = ["openai", "anthropic", "gemini", "perplexity"];

export default function Sources({ pid }: { pid: string }) {
  const sources = useData<any[]>(`/projects/${pid}/sources`);
  const evidence = useData<any[]>(`/projects/${pid}/evidence`);
  const [file, setFile] = useState<File | null>(null);
  const [meta, setMeta] = useState({ title: "", doc_type: "khac", classification: "unclassified", effective_from: "", publisher: "", url: "" });
  const [progress, setProgress] = useState(0);
  const [chunks, setChunks] = useState<{ sv: string; items: any[] } | null>(null);
  const [ev, setEv] = useState({ source_version_id: "", locator: "", excerpt: "" });
  const [q, setQ] = useState("");
  const [hits, setHits] = useState<any[] | null>(null);
  const reload = () => { sources.reload(); evidence.reload(); };
  return (
    <>
      <Card title="Nạp tài liệu">
        <Note>Tệp được kiểm tra (định dạng cho phép, macro, zip bomb), lưu theo SHA-256, trích văn bản và chỉ tiêu ứng viên. Mọi nguồn cần người xác minh trước khi vào snapshot. Nguồn <b>chưa phân loại</b> không được gửi tới AI cloud.</Note>
        <div className="grid2">
          <Field label="Tệp (PDF, DOCX, XLSX, CSV, TXT, MD, GeoJSON…)"><input type="file" onChange={(e) => setFile(e.target.files?.[0] || null)} /></Field>
          <Field label="Tiêu đề"><input value={meta.title} onChange={(e) => setMeta({ ...meta, title: e.target.value })} /></Field>
          <Field label="Loại tài liệu"><select value={meta.doc_type} onChange={(e) => setMeta({ ...meta, doc_type: e.target.value })}>{DOC_TYPES.map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select></Field>
          <Field label="Phân loại bảo mật"><select value={meta.classification} onChange={(e) => setMeta({ ...meta, classification: e.target.value })}>{CLASS.map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select></Field>
          <Field label="Hiệu lực từ (văn bản pháp lý)"><input type="date" value={meta.effective_from} onChange={(e) => setMeta({ ...meta, effective_from: e.target.value })} /></Field>
          <Field label="Cơ quan ban hành / nguồn"><input value={meta.publisher} onChange={(e) => setMeta({ ...meta, publisher: e.target.value })} /></Field>
        </div>
        <div className="row">
          <Action kind="primary" label="Tải lên" disabled={!file} run={async () => {
            if (!file) return;
            setProgress(0);
            if (file.size > 8 * 1024 * 1024) {
              await chunkedUpload(pid, file, { title: meta.title, doc_type: meta.doc_type, classification: meta.classification }, setProgress);
            } else {
              const fd = new FormData();
              fd.append("file", file);
              Object.entries(meta).forEach(([k, v]) => v && fd.append(k, v));
              const { api } = await import("@/lib/api");
              await api(`/projects/${pid}/sources/upload`, { method: "POST", body: fd });
            }
            setProgress(1); reload();
          }} />
          {progress > 0 && progress < 1 && <span>{Math.round(progress * 100)}%</span>}
        </div>
      </Card>
      <Card title="Nguồn và phiên bản">
        <ErrorBox error={sources.error} />
        <table>
          <thead><tr><th>Mã</th><th>Tiêu đề</th><th>Loại</th><th>Phân loại / được gửi tới</th><th>Phiên bản</th></tr></thead>
          <tbody>{sources.data?.map((s) => (
            <tr key={s.id}>
              <td>{s.code}{s.status === "tombstoned" && <Badge status="bad">đã xoá ở nguồn</Badge>}</td>
              <td>{s.title}<br /><small className="muted">{s.publisher} {s.effective_from ? `· hiệu lực ${s.effective_from}` : ""} · {s.origin}</small></td>
              <td>{s.doc_type}</td>
              <td>
                <select value={s.classification} onChange={async (e) => { await patch(`/projects/${pid}/sources/${s.id}`, { classification: e.target.value }).catch((x) => alert(x.message)); sources.reload(); }}>
                  {CLASS.map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select>
                <div className="row">{PROVIDERS.map((p) => (
                  <label key={p} className="row" style={{ gap: 2 }}><input type="checkbox" style={{ width: "auto" }} checked={(s.allowed_providers || []).includes(p)}
                    onChange={async (e) => {
                      const next = e.target.checked ? [...(s.allowed_providers || []), p] : (s.allowed_providers || []).filter((x: string) => x !== p);
                      await patch(`/projects/${pid}/sources/${s.id}`, { allowed_providers: next }).catch((x) => alert(x.message)); sources.reload();
                    }} />{p}</label>))}</div>
              </td>
              <td>{s.versions.map((v: any) => (
                <div key={v.id} className="row" style={{ marginBottom: 4 }}>
                  <span>v{v.version_no}</span><Badge status={v.status}>{v.status}</Badge><Badge kind="muted">{v.parse_status}</Badge>
                  {v.ocr && <Badge status="warn">OCR</Badge>}
                  {v.injection_flags?.length > 0 && <Badge status="bad" >Nghi prompt injection</Badge>}
                  <a href={`/api/v1/projects/${pid}/source-versions/${v.id}/download`}>Tải</a>
                  <button className="btn" onClick={async () => setChunks({ sv: v.id, items: await get(`/projects/${pid}/source-versions/${v.id}/chunks`) })}>Xem trích</button>
                  {v.status !== "verified" && <Action label="Xác minh" run={async () => { await post(`/projects/${pid}/source-versions/${v.id}/verify`, { decision: "verified" }); reload(); }} />}
                  {v.status !== "rejected" && v.status !== "verified" && <Action label="Loại" kind="danger" run={async () => { await post(`/projects/${pid}/source-versions/${v.id}/verify`, { decision: "rejected" }); reload(); }} />}
                </div>))}
              </td>
            </tr>))}</tbody>
        </table>
        {chunks && <div className="card"><div className="card-head"><h3>Đoạn trích</h3><button className="btn" onClick={() => setChunks(null)}>Đóng</button></div>
          {chunks.items.slice(0, 50).map((c) => <div key={c.id} style={{ marginBottom: 8 }}><small className="muted">{JSON.stringify(c.locator)}</small><pre>{c.text}</pre>
            <button className="btn" onClick={() => setEv({ source_version_id: chunks.sv, locator: JSON.stringify(c.locator), excerpt: c.text.slice(0, 1000) })}>Dùng làm bằng chứng</button></div>)}</div>}
      </Card>
      <Card title="Bằng chứng (evidence)">
        <div className="grid2">
          <Field label="Phiên bản nguồn"><select value={ev.source_version_id} onChange={(e) => setEv({ ...ev, source_version_id: e.target.value })}>
            <option value="">– chọn –</option>{sources.data?.flatMap((s) => s.versions.map((v: any) => <option key={v.id} value={v.id}>{s.code} v{v.version_no} – {s.title}</option>))}</select></Field>
          <Field label="Vị trí (JSON, ví dụ {&quot;trang&quot;: 3})"><input value={ev.locator} onChange={(e) => setEv({ ...ev, locator: e.target.value })} /></Field>
        </div>
        <Field label="Trích đoạn"><textarea value={ev.excerpt} onChange={(e) => setEv({ ...ev, excerpt: e.target.value })} /></Field>
        <Action label="Tạo bằng chứng" run={async () => {
          let loc = {};
          try { loc = ev.locator ? JSON.parse(ev.locator) : {}; } catch { loc = { ghi_chu: ev.locator }; }
          await post(`/projects/${pid}/evidence`, { ...ev, locator: loc }); setEv({ source_version_id: "", locator: "", excerpt: "" }); evidence.reload();
        }} />
        <table style={{ marginTop: 10 }}><thead><tr><th>Mã</th><th>Nguồn</th><th>Vị trí</th><th>Trích</th><th>Trạng thái</th><th></th></tr></thead>
          <tbody>{evidence.data?.map((e) => <tr key={e.id}><td>{e.code}</td><td>{e.source_code} v{e.source_version}</td><td><small>{JSON.stringify(e.locator)}</small></td>
            <td><small>{String(e.excerpt).slice(0, 200)}</small></td><td><Badge status={e.status}>{e.status}</Badge></td>
            <td>{e.status !== "verified" && <Action label="Xác minh" run={async () => { await post(`/projects/${pid}/evidence/${e.id}/verify`, {}); evidence.reload(); }} />}</td></tr>)}</tbody></table>
      </Card>
      <Card title="Tìm trong kho dự án (văn bản + ngữ nghĩa)">
        <div className="row"><input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Từ khoá…" style={{ maxWidth: 360 }} />
          <Action label="Tìm" run={async () => setHits(await get(`/projects/${pid}/evidence/search?q=${encodeURIComponent(q)}`))} /></div>
        {hits && <table><tbody>{hits.map((h, i) => <tr key={i}><td><small>{JSON.stringify(h.locator)}</small></td><td>{String(h.text).slice(0, 300)}</td>
          <td><small>văn bản {h.score_text?.toFixed?.(3) ?? "-"} · ngữ nghĩa {h.score_semantic?.toFixed?.(3) ?? "-"}</small></td></tr>)}</tbody></table>}
        <small className="muted">Cập nhật: {fmtTime(new Date().toISOString())}</small>
      </Card>
    </>
  );
}
