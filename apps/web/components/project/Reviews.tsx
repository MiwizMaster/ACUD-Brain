"use client";
import Link from "next/link";
import { useState } from "react";
import { Action, Badge, Card, ErrorBox, useData } from "@/components/ui";
import { post } from "@/lib/api";
import { ISSUE_STATUS, SEVERITY } from "@/lib/labels";

export default function Reviews({ pid }: { pid: string }) {
  const [status, setStatus] = useState("");
  const issues = useData<any[]>(`/projects/${pid}/reviews/issues${status ? `?status=${status}` : ""}`);
  const outline = useData<any>(`/projects/${pid}/outline`);
  const ids: Record<string, string> = Object.fromEntries((outline.data?.nodes || []).map((n: any) => [n.code, n.id]));
  return (
    <Card title="Sổ phản biện" actions={<select value={status} onChange={(e) => setStatus(e.target.value)} style={{ width: 200 }}>
      <option value="">Tất cả trạng thái</option>{Object.entries(ISSUE_STATUS).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select>}>
      <ErrorBox error={issues.error} />
      <table>
        <thead><tr><th>Mã</th><th>Mục</th><th>Mức</th><th>Nguồn</th><th>Vấn đề</th><th>Cách kiểm đạt</th><th>Trạng thái</th><th></th></tr></thead>
        <tbody>{issues.data?.map((i) => (
          <tr key={i.id}>
            <td>{i.code}</td><td><Link href={`/projects/${pid}/studio/${ids[i.section_code] || ""}`}>{i.section_code}</Link></td>
            <td><Badge status={i.severity}>{SEVERITY[i.severity]}</Badge></td><td>{i.origin}</td>
            <td>{i.rationale}<br /><small className="muted">{i.locator}</small></td><td><small>{i.acceptance_test}</small></td>
            <td><Badge status={i.status}>{ISSUE_STATUS[i.status] || i.status}</Badge></td>
            <td className="row">
              {i.status !== "CLOSED" && <Action label="Đóng" run={async () => { await post(`/projects/${pid}/reviews/issues/${i.id}/respond`, { status: "CLOSED", note: "" }); issues.reload(); }} />}
              {i.status === "CLOSED" && <Action label="Mở lại" run={async () => { await post(`/projects/${pid}/reviews/issues/${i.id}/respond`, { status: "REOPENED", note: "" }); issues.reload(); }} />}
            </td>
          </tr>))}</tbody>
      </table>
    </Card>
  );
}
