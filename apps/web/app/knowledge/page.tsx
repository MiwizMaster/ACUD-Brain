"use client";
import Link from "next/link";
import { useState } from "react";
import { Action, Badge, ErrorBox, Note, useData } from "@/components/ui";
import { get } from "@/lib/api";

const STRUCTURE: [string, string][] = [
  ["Nguồn", "Một tài liệu (văn bản pháp lý, đồ án, số liệu, báo cáo, bản đồ…) thuộc một dự án, có loại, cơ quan ban hành, hiệu lực, mức bảo mật."],
  ["Phiên bản", "Mỗi lần tải lên/đổi trên Drive là một phiên bản mới, lưu theo mã SHA-256; bản cũ không bị ghi đè."],
  ["Đoạn chỉ mục", "Văn bản được cắt thành đoạn có vị trí (trang, đoạn, ô, dòng) để tìm kiếm toàn văn và theo nghĩa."],
  ["Bằng chứng", "Trích đoạn đã xác minh (E-0001…), AI bắt buộc trích dẫn khi đưa ra khẳng định."],
  ["Chỉ tiêu", "Số liệu có đơn vị, kỳ, ranh, nguồn và trạng thái xác minh; dùng cho tính toán và kiểm máy."],
  ["Lớp GIS / ranh", "GeoJSON đã kiểm hệ toạ độ, hình học, diện tích, nằm trong ranh."],
  ["Snapshot", "Bộ dữ liệu được khoá tại một thời điểm để AI viết; đổi dữ liệu sẽ báo mục bị ảnh hưởng."],
];

export default function Page() {
  const { data: o, error } = useData<any>("/knowledge/overview");
  const [q, setQ] = useState("");
  const [hits, setHits] = useState<any[] | null>(null);
  const maxType = Math.max(1, ...Object.values<number>(o?.by_type || {}));
  return (
    <>
      <div className="page-head"><div><div className="eyebrow">Knowledge base</div><h1>Kho tri thức</h1>
        <p>Có gì, tổ chức thế nào, lưu ở đâu — và tìm kiếm trong toàn bộ tài liệu anh/chị được phép xem.</p></div></div>
      <ErrorBox error={error} />
      {o?.scope === "system" && <Note>Anh/chị đang xem số đếm toàn hệ thống. Nội dung tài liệu chỉ hiển thị cho thành viên của từng dự án.</Note>}

      <section className="card">
        <div className="card-head"><h3>Dữ liệu được lưu ở đâu</h3><span className="muted small">Năm lớp lưu trữ, tất cả do ACUD quản lý</span></div>
        <div className="layers">
          {o?.layers.map((l: any, i: number) => (
            <div className="layer" key={l.key}>
              <span className="num">{i + 1}</span>
              <h3>{l.name}</h3>
              <div className="where">{l.where}</div>
              <div className="small muted">{l.how}</div>
              <dl>{Object.entries(l.stats).flatMap(([kk, v]) => [<dt key={`t${kk}`}>{kk}</dt>, <dd key={`d${kk}`}>{String(v)}</dd>])}</dl>
            </div>))}
        </div>
        <div className="flow" style={{ marginTop: 14 }}>
          <span className="step">Tải lên / Google Drive</span><span className="arrow">→</span><span className="step">Kho tệp gốc (SHA-256)</span><span className="arrow">→</span>
          <span className="step">Đọc & cắt đoạn có vị trí</span><span className="arrow">→</span><span className="step">Chuyên gia xác minh</span><span className="arrow">→</span>
          <span className="step">Bằng chứng & chỉ tiêu</span><span className="arrow">→</span><span className="step">Khoá snapshot</span><span className="arrow">→</span><span className="step">AI viết có trích dẫn</span>
        </div>
      </section>

      <div className="grid2">
        <section className="card">
          <div className="card-head"><h3>Cấu trúc tri thức</h3></div>
          <table><tbody>{STRUCTURE.map(([a, b]) => <tr key={a}><td style={{ width: 130 }}><b>{a}</b></td><td className="muted">{b}</td></tr>)}</tbody></table>
        </section>
        <section className="card">
          <div className="card-head"><h3>Tài liệu theo loại</h3>
            <div className="row">{Object.entries(o?.verify || {}).map(([s, n]) => <Badge key={s} status={s}>{s === "verified" ? "Đã xác minh" : s === "pending" ? "Chờ xác minh" : s}: {String(n)}</Badge>)}</div></div>
          {o && !Object.keys(o.by_type).length && <p className="muted">Chưa có tài liệu. Tải lên trong tab Nguồn của từng dự án.</p>}
          {Object.entries<number>(o?.by_type || {}).map(([t, n]) => (
            <div className="bar" key={t}><span>{t}</span><div className="track"><div style={{ width: `${(100 * n) / maxType}%` }} /></div><b>{n}</b></div>))}
          {o?.parse?.needs_ocr > 0 && <Note kind="warn">{o.parse.needs_ocr} tệp PDF scan cần OCR và kiểm tay.</Note>}
          {o?.parse?.manual > 0 && <p className="small muted">{o.parse.manual} tệp (CAD/ảnh…) lưu để chuyên gia xử lý thủ công.</p>}
        </section>
      </div>

      <section className="card">
        <div className="card-head"><h3>Theo dự án</h3></div>
        <table><thead><tr><th>Dự án</th><th>Nguồn</th><th>Bằng chứng</th><th>Chỉ tiêu</th><th>Lớp GIS</th></tr></thead>
          <tbody>{o?.projects.map((p: any) => <tr key={p.id}>
            <td><div className="row" style={{ gap: 6 }}>{p.is_demo && <Badge kind="demo">DEMO</Badge>}{p.member ? <Link href={`/projects/${p.id}?tab=nguon`}><b>{p.code}</b></Link> : <b>{p.code}</b>}</div><div className="small muted">{p.name}</div></td>
            <td>{p.sources}</td><td>{p.evidence}</td><td>{p.metrics}</td><td>{p.gis_layers}</td></tr>)}</tbody></table>
        {o?.recent.length > 0 && <>
          <h2>Tài liệu mới nhất</h2>
          <table><thead><tr><th>Mã</th><th>Tiêu đề</th><th>Loại</th><th>Dự án</th><th>Bảo mật</th></tr></thead>
            <tbody>{o.recent.map((s: any) => <tr key={s.project + s.code}><td>{s.code}</td><td>{s.title}</td><td>{s.type}</td>
              <td><Link href={`/projects/${s.project_id}?tab=nguon`}>{s.project}</Link></td><td><Badge kind="muted">{s.classification}</Badge></td></tr>)}</tbody></table></>}
      </section>

      <section className="card">
        <div className="card-head"><h3>Tìm kiếm</h3><span className="muted small">Toàn văn (không dấu) + theo nghĩa · chỉ trong dự án anh/chị là thành viên</span></div>
        <div className="row"><input value={q} onChange={(e) => setQ(e.target.value)} placeholder="VD: nước thải, công suất, ranh giới…" style={{ maxWidth: 460 }}
          onKeyDown={async (e) => { if (e.key === "Enter" && q.trim().length >= 2) setHits(await get(`/knowledge/search?q=${encodeURIComponent(q)}`)); }} />
          <Action kind="primary" label="Tìm" disabled={q.trim().length < 2} run={async () => setHits(await get(`/knowledge/search?q=${encodeURIComponent(q)}`))} /></div>
        {hits && (hits.length ? <table style={{ marginTop: 10 }}><thead><tr><th>Dự án</th><th>Vị trí</th><th>Đoạn</th><th>Điểm</th></tr></thead>
          <tbody>{hits.map((h, i) => <tr key={i}><td><Link href={`/projects/${h.project_id}?tab=nguon`}>{h.project_code}</Link></td><td><small>{Object.entries(h.locator || {}).map(([a, b]) => `${a} ${b}`).join(", ")}</small></td>
            <td>{String(h.text).slice(0, 400)}</td><td><small>{h.score_text?.toFixed?.(3) ?? "-"} / {h.score_semantic?.toFixed?.(3) ?? "-"}</small></td></tr>)}</tbody></table>
          : <p className="muted">Không có kết quả.</p>)}
      </section>
    </>
  );
}
