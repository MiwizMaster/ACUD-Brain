"use client";
import { Action, Badge, Card, ErrorBox, Note, useData } from "@/components/ui";
import { post } from "@/lib/api";
import { fmtTime } from "@/lib/labels";

export default function Releases({ pid }: { pid: string }) {
  const rels = useData<any[]>(`/projects/${pid}/releases`);
  return (
    <>
      <Card title="Ghép hồ sơ và kiểm cổng phát hành" actions={<>
        <Action label="Ghép bản nháp (xem trước)" run={async () => { await post(`/projects/${pid}/releases/assemble`, { draft: true }); rels.reload(); }} />
        <Action kind="primary" label="Ghép bản chính thức" run={async () => { await post(`/projects/${pid}/releases/assemble`, { draft: false }); rels.reload(); }} /></>}>
        <Note>Bản chính thức chỉ ghép các revision đã duyệt và phải qua 7 cổng: mục bắt buộc đã duyệt, đúng snapshot, ma trận yêu cầu đủ, trích dẫn hợp lệ, không còn lỗi chặn, kiểm liên chương, GIS hợp lệ. Hệ thống không tự ký hay tự nộp cơ quan.</Note>
        <ErrorBox error={rels.error} />
      </Card>
      {rels.data?.map((r) => (
        <Card key={r.id} title={<>{r.code} <Badge status={r.status}>{r.status}</Badge></>} actions={<>
          {r.status === "ASSEMBLED" && <Action kind="primary" label="Phê duyệt bản ghép" confirm={`Phê duyệt ${r.code} (hash ${String(r.hash).slice(0, 12)}…)?`}
            run={async () => { await post(`/projects/${pid}/releases/${r.id}/approve`, { hash: r.hash, comment: "" }); rels.reload(); }} />}
          {(r.status === "DRAFT" || r.status === "APPROVED") && <Action label={r.status === "DRAFT" ? "Xuất bản nháp" : "Xuất hồ sơ chính thức"} kind={r.status === "APPROVED" ? "primary" : ""}
            run={async () => { await post(`/projects/${pid}/releases/${r.id}/export`); rels.reload(); }} />}</>}>
          <p className="muted">{r.item_count} mục · snapshot {String(r.snapshot_id || "").slice(0, 8)} · hash {String(r.hash).slice(0, 16)}… · {fmtTime(r.created_at)}</p>
          {r.gate_report?.gates && <table><tbody>{r.gate_report.gates.map((g: any) => <tr key={g.code}><td>{g.code}</td><td>{g.name}</td>
            <td><Badge status={g.ok ? "ok" : "bad"}>{g.ok ? "Đạt" : "Trượt"}</Badge></td><td><small>{(g.detail || []).join(", ")}</small></td></tr>)}</tbody></table>}
          {r.files?.length > 0 && <><h4>Tệp xuất</h4><ul>{r.files.map((f: any) => <li key={f.id}><a href={`/api/v1/projects/${pid}/exports/${f.id}/download`}>{f.filename}</a> {f.official ? <Badge status="ok">chính thức</Badge> : <Badge status="warn">DỰ THẢO</Badge>} <small className="muted">sha256 {f.sha256.slice(0, 12)}…</small></li>)}</ul></>}
        </Card>
      ))}
    </>
  );
}
