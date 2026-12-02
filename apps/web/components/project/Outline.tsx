"use client";
import Link from "next/link";
import { Action, Badge, Card, ErrorBox, Note, useData } from "@/components/ui";
import { post } from "@/lib/api";
import { SECTION_STATUS } from "@/lib/labels";

export default function Outline({ pid, project, reload }: { pid: string; project: any; reload: () => void }) {
  const o = useData<any>(`/projects/${pid}/outline`);
  const req = useData<any[]>(`/projects/${pid}/requirements`);
  const byId: Record<string, string> = Object.fromEntries((o.data?.nodes || []).map((n: any) => [n.id, n.code]));
  const lead = project.role === "project_lead";
  return (
    <>
      <Card title="Đề cương" actions={o.data?.outline_status !== "APPROVED" && lead &&
        <Action kind="primary" label="Duyệt đề cương" confirm="Duyệt đề cương? Sau khi duyệt, AI mới được chạy theo từng mục."
          run={async () => { await post(`/projects/${pid}/outline/approve`, { comment: "" }); o.reload(); reload(); }} />}>
        {o.data?.outline_status !== "APPROVED" && <Note kind="warn">Đề cương chưa duyệt: chưa chạy được AI cho các mục.</Note>}
        <ErrorBox error={o.error} />
        <table>
          <thead><tr><th>Mã</th><th>Mục</th><th>Loại</th><th>Phụ thuộc</th><th>Trạng thái</th><th>Vòng sửa</th><th></th></tr></thead>
          <tbody>{o.data?.nodes.map((n: any) => (
            <tr key={n.id}>
              <td>{n.code}</td><td>{n.title}{n.required ? "" : " (không bắt buộc)"}</td><td>{n.kind}</td>
              <td>{n.depends_on.map((d: string) => byId[d]).join(", ")}</td>
              <td><Badge status={n.status}>{SECTION_STATUS[n.status] || n.status}</Badge></td><td>{n.revision_rounds}</td>
              <td><Link href={`/projects/${pid}/studio/${n.id}`}>Mở Studio →</Link></td>
            </tr>
          ))}</tbody>
        </table>
      </Card>
      <Card title="Ma trận yêu cầu – sản phẩm">
        <table><thead><tr><th>Mã</th><th>Nhóm</th><th>Yêu cầu</th><th>Mục đáp ứng</th><th>Áp dụng</th><th>Căn cứ</th></tr></thead>
          <tbody>{req.data?.map((r) => <tr key={r.id}><td>{r.code}</td><td>{r.group_name}</td><td>{r.text}</td><td>{r.node_code}</td>
            <td>{r.applicable ? "Có" : `Không – ${r.reason}`}</td><td className="muted">{r.basis}</td></tr>)}</tbody></table>
      </Card>
    </>
  );
}
