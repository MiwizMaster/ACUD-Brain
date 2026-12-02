"use client";
import Link from "next/link";
import { Badge, Card, ErrorBox, useData } from "@/components/ui";
import { fmtTime, providerLabel, STAGE, TASK_STATUS } from "@/lib/labels";

export default function Page() {
  const { data, error, reload } = useData<any[]>("/jobs");
  return (
    <>
      <div className="row" style={{ justifyContent: "space-between" }}><h1>Công việc AI</h1><button className="btn" onClick={reload}>Tải lại</button></div>
      <ErrorBox error={error} />
      <Card>
        <table><thead><tr><th>Dự án</th><th>Công đoạn</th><th>Provider</th><th>Trạng thái</th><th>Lần thử</th><th>Tạo</th><th>Xong</th></tr></thead>
          <tbody>{data?.map((t) => <tr key={t.id}><td><Link href={`/projects/${t.project_id}?tab=nhat-ky`}>{t.project_code}</Link></td>
            <td>{STAGE[t.stage] || t.stage}</td><td>{providerLabel(t.provider)}</td>
            <td><Badge status={t.status}>{TASK_STATUS[t.status]}</Badge>{t.error && <div><small className="muted">{t.error}</small></div>}</td>
            <td>{t.attempt}</td><td>{fmtTime(t.created_at)}</td><td>{fmtTime(t.finished_at)}</td></tr>)}</tbody></table>
      </Card>
    </>
  );
}
