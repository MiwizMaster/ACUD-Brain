"use client";
import Link from "next/link";
import { useState } from "react";
import { Action, Card, Note } from "@/components/ui";
import { get } from "@/lib/api";

export default function Page() {
  const [q, setQ] = useState("");
  const [hits, setHits] = useState<any[] | null>(null);
  return (
    <>
      <h1>Kho tri thức</h1>
      <Note>Tìm kiếm toàn văn (không dấu) và ngữ nghĩa trong mọi dự án anh/chị là thành viên. Không trả kết quả của dự án khác.</Note>
      <Card>
        <div className="row"><input value={q} onChange={(e) => setQ(e.target.value)} placeholder="VD: nước thải, công suất, ranh giới…" style={{ maxWidth: 420 }} />
          <Action kind="primary" label="Tìm" disabled={q.trim().length < 2} run={async () => setHits(await get(`/knowledge/search?q=${encodeURIComponent(q)}`))} /></div>
        {hits && (hits.length ? <table style={{ marginTop: 10 }}><thead><tr><th>Dự án</th><th>Vị trí</th><th>Đoạn</th><th>Điểm</th></tr></thead>
          <tbody>{hits.map((h, i) => <tr key={i}><td><Link href={`/projects/${h.project_id}?tab=nguon`}>{h.project_code}</Link></td><td><small>{JSON.stringify(h.locator)}</small></td>
            <td>{String(h.text).slice(0, 400)}</td><td><small>{h.score_text?.toFixed?.(3) ?? "-"} / {h.score_semantic?.toFixed?.(3) ?? "-"}</small></td></tr>)}</tbody></table>
          : <p className="muted">Không có kết quả.</p>)}
      </Card>
    </>
  );
}
