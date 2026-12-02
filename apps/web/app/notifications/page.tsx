"use client";
import Link from "next/link";
import { Action, Card, ErrorBox, useData } from "@/components/ui";
import { post } from "@/lib/api";
import { fmtTime } from "@/lib/labels";

export default function Page() {
  const { data, error, reload } = useData<any[]>("/notifications");
  return (
    <>
      <h1>Thông báo</h1>
      <ErrorBox error={error} />
      <Card>
        <table><tbody>{data?.map((n) => <tr key={n.id} style={{ fontWeight: n.read_at ? 400 : 600 }}>
          <td>{fmtTime(n.created_at)}</td><td>{n.link ? <Link href={n.link}>{n.title}</Link> : n.title}<br /><small className="muted">{n.body}</small></td>
          <td>{!n.read_at && <Action label="Đã đọc" run={async () => { await post(`/notifications/${n.id}/read`); reload(); }} />}</td></tr>)}</tbody></table>
      </Card>
    </>
  );
}
