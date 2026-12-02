"use client";
import Link from "next/link";
import { Badge, Card, Empty, ErrorBox, Note, useData } from "@/components/ui";
import { fmtUsd, ROLE, SECTION_STATUS } from "@/lib/labels";

export default function Dashboard() {
  const { data, error } = useData<any>("/dashboard");
  const providers = useData<any[]>("/admin/stage-mappings");
  const mock = (providers.data || []).some((m) => String(m.provider).startsWith("mock"));
  return (
    <>
      <h1>Tổng quan</h1>
      {mock && <Note kind="mock">Một số công đoạn AI đang chạy bằng <b>provider mô phỏng (MOCK)</b> vì máy chủ chưa có API key/model ID. Nội dung có nhãn MÔ PHỎNG không phải kết quả AI thật.</Note>}
      <ErrorBox error={error} />
      {data && data.projects.length === 0 && <Empty>Anh/chị chưa là thành viên dự án nào. Quản trị công ty tạo dự án ở mục Dự án.</Empty>}
      <div className="grid2">
        {data?.projects.map((p: any) => (
          <Card key={p.id} title={<Link href={`/projects/${p.id}`}>{p.code} – {p.name}</Link>} actions={<Badge kind="muted">{ROLE[p.role] || p.role}</Badge>}>
            <div className="row" style={{ justifyContent: "space-between" }}>
              <span>Mục bắt buộc đã duyệt: <b>{p.progress.approved}/{p.progress.required}</b></span>
              <span>Đề cương: <Badge status={p.outline_status}>{p.outline_status === "APPROVED" ? "Đã duyệt" : "Chưa duyệt"}</Badge></span>
            </div>
            <div className="progress" style={{ margin: "8px 0" }}><div style={{ width: `${p.progress.required ? (100 * p.progress.approved) / p.progress.required : 0}%` }} /></div>
            <div className="row">
              {Object.entries(p.status_counts).filter(([, v]) => (v as number) > 0).map(([k, v]) => <Badge key={k} status={k}>{SECTION_STATUS[k]}: {String(v)}</Badge>)}
            </div>
            <div className="row" style={{ marginTop: 8 }}>
              <span>Lỗi chặn mở: <Badge status={p.blockers ? "BLOCKER" : "ok"}>{p.blockers}</Badge></span>
              <span>Hàng đợi: {Object.entries(p.queue).map(([k, v]) => `${k} ${v}`).join(" · ") || "trống"}</span>
            </div>
            <div className="row muted" style={{ marginTop: 6 }}>
              <span>Chi phí ước tính {fmtUsd(p.cost.spent_estimated_usd)} / hạn mức {fmtUsd(p.cost.limit_usd)}</span>
              {p.sync.problems > 0 && <Badge status="conflict">Đồng bộ lỗi: {p.sync.problems}</Badge>}
            </div>
          </Card>
        ))}
      </div>
    </>
  );
}
