"use client";
import { useState } from "react";
import { Badge, Card, ErrorBox, useData } from "@/components/ui";
import { fmtTime, ISSUE_STATUS, SEVERITY } from "@/lib/labels";
import Link from "next/link";

export default function Page() {
  const { data, error } = useData<any[]>("/reviews");
  const [only, setOnly] = useState(true);
  const rows = (data || []).filter((i) => !only || !["CLOSED", "WONTFIX"].includes(i.status));
  return (
    <>
      <h1>Phản biện</h1>
      <label className="row"><input type="checkbox" style={{ width: "auto" }} checked={only} onChange={(e) => setOnly(e.target.checked)} /> Chỉ hiện ý kiến chưa đóng</label>
      <ErrorBox error={error} />
      <Card>
        <table><thead><tr><th>Dự án</th><th>Mục</th><th>Mã</th><th>Mức</th><th>Vấn đề</th><th>Trạng thái</th><th>Lúc</th></tr></thead>
          <tbody>{rows.map((i) => <tr key={i.id}><td><Link href={`/projects/${i.project_id}?tab=phan-bien`}>{i.project_code}</Link></td><td>{i.section_code}</td><td>{i.code}</td>
            <td><Badge status={i.severity}>{SEVERITY[i.severity]}</Badge></td><td>{i.rationale}</td><td><Badge status={i.status}>{ISSUE_STATUS[i.status]}</Badge></td><td>{fmtTime(i.created_at)}</td></tr>)}</tbody></table>
      </Card>
    </>
  );
}
