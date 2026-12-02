"use client";
import { useEffect, useState } from "react";
import { Action, Badge, Card, useData } from "@/components/ui";
import { post } from "@/lib/api";
import { fmtTime, providerLabel, STAGE, TASK_STATUS } from "@/lib/labels";

export default function Log({ pid }: { pid: string }) {
  const tasks = useData<any>(`/projects/${pid}/tasks?limit=200`);
  const [events, setEvents] = useState<any[]>([]);
  useEffect(() => {
    let last = 0;
    const es = new EventSource(`/api/v1/projects/${pid}/events/stream?since_seq=0`);
    const onMsg = (e: MessageEvent) => {
      const ev = JSON.parse(e.data);
      if (ev.seq > last) { last = ev.seq; setEvents((x) => [ev, ...x].slice(0, 300)); }
      if (/TASK|SECTION|REVIEW/.test(ev.type)) tasks.reload();
    };
    es.onmessage = onMsg;
    ["TASK_FAILED", "SECTION_STATUS", "REVIEW_READY", "APPROVAL_REQUIRED", "SNAPSHOT_CHANGED", "SECTION_STALE", "BUDGET_EXCEEDED",
      "SECTION_APPROVED", "SOURCE_VERIFIED", "RELEASE_READY", "RELEASE_EXPORTED", "SYNC_CONFLICT", "REVISION_CREATED"].forEach((t) => es.addEventListener(t, onMsg as EventListener));
    return () => es.close();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [pid]);
  return (
    <div className="grid2">
      <Card title="Tác vụ AI" actions={<Action label="Chạy hàng đợi ngay" run={async () => { await post(`/projects/${pid}/tasks/run-now`); tasks.reload(); }} />}>
        <table><thead><tr><th>Công đoạn</th><th>Mục</th><th>Provider</th><th>Trạng thái</th><th>Lần</th><th>Lúc</th><th></th></tr></thead>
          <tbody>{tasks.data?.items.map((t: any) => <tr key={t.id}><td>{STAGE[t.stage] || t.stage}{t.round ? ` (vòng ${t.round})` : ""}</td><td>{t.section_code}</td>
            <td>{providerLabel(t.provider)}</td><td><Badge status={t.status}>{TASK_STATUS[t.status]}</Badge>{t.error && <div><small className="muted">{t.error}</small></div>}</td>
            <td>{t.attempt}/{t.max_attempts}</td><td>{fmtTime(t.created_at)}</td>
            <td className="row">
              {["FAILED", "WAITING_INPUT", "CANCELLED"].includes(t.status) && <Action label="Chạy lại" run={async () => { await post(`/projects/${pid}/tasks/${t.id}/control`, { action: "retry" }); tasks.reload(); }} />}
              {["READY", "WAITING_INPUT", "RUNNING"].includes(t.status) && <Action label="Huỷ" kind="danger" run={async () => { await post(`/projects/${pid}/tasks/${t.id}/control`, { action: "cancel" }); tasks.reload(); }} />}
            </td></tr>)}</tbody></table>
      </Card>
      <Card title="Sự kiện (trực tiếp)">
        <table><tbody>{events.map((e) => <tr key={e.seq}><td>#{e.seq}</td><td><Badge kind="muted">{e.type}</Badge></td><td>{e.payload?.message || ""}</td><td>{fmtTime(e.created_at)}</td></tr>)}</tbody></table>
      </Card>
    </div>
  );
}
