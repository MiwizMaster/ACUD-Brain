"use client";
import { useParams, useRouter, useSearchParams } from "next/navigation";
import { Suspense } from "react";
import { Badge, ErrorBox, Note, Tabs, useData } from "@/components/ui";
import { ROLE } from "@/lib/labels";
import Overview from "@/components/project/Overview";
import Outline from "@/components/project/Outline";
import Sources from "@/components/project/Sources";
import Metrics from "@/components/project/Metrics";
import Gis from "@/components/project/Gis";
import Strategy from "@/components/project/Strategy";
import Reviews from "@/components/project/Reviews";
import Releases from "@/components/project/Releases";
import Log from "@/components/project/Log";

const TABS: [string, string][] = [
  ["tong-quan", "Tổng quan"], ["de-cuong", "Đề cương"], ["nguon", "Nguồn"], ["chi-tieu", "Chỉ tiêu & snapshot"], ["gis", "GIS"],
  ["studio", "Studio"], ["phuong-an", "Phương án"], ["phan-bien", "Phản biện"], ["phe-duyet", "Phê duyệt & xuất hồ sơ"], ["nhat-ky", "Nhật ký"],
];

function Workspace() {
  const { id } = useParams<{ id: string }>();
  const sp = useSearchParams();
  const router = useRouter();
  const tab = sp.get("tab") || "tong-quan";
  const project = useData<any>(`/projects/${id}`);
  const p = project.data;
  const go = (t: string) => t === "studio" ? router.push(`/projects/${id}/studio`) : router.replace(`/projects/${id}?tab=${t}`);
  return (
    <>
      <div className="page-head">
        <div><div className="eyebrow">{p?.profile_code === "CHUONG_TRINH_CAP_TINH" ? "Chương trình phát triển đô thị" : "Đồ án quy hoạch"}</div>
          <h1>{p ? `${p.code} – ${p.name}` : "Dự án"}</h1></div>
        {p && <div className="row">{p.is_demo && <Badge kind="demo">DỮ LIỆU MINH HOẠ</Badge>}<Badge kind="muted">{ROLE[p.role] || "Quản trị (chỉ siêu dữ liệu)"}</Badge>{p.paused && <Badge status="bad">Tạm dừng AI</Badge>}</div>}
      </div>
      <ErrorBox error={project.error} />
      {p?.is_demo && <Note kind="demo">Dự án minh hoạ (DEMO): số liệu, văn bản, ranh giới và nội dung AI đều là giả lập để xem trước chức năng.</Note>}
      <Tabs tabs={TABS} value={tab} onChange={go} />
      {p && p.role === null && <p className="muted">Quản trị công ty không phải thành viên chỉ xem siêu dữ liệu dự án.</p>}
      {p && p.role !== null && <>
        {tab === "tong-quan" && <Overview pid={id} project={p} reload={project.reload} />}
        {tab === "de-cuong" && <Outline pid={id} project={p} reload={project.reload} />}
        {tab === "nguon" && <Sources pid={id} />}
        {tab === "chi-tieu" && <Metrics pid={id} />}
        {tab === "gis" && <Gis pid={id} />}
        {tab === "phuong-an" && <Strategy pid={id} />}
        {tab === "phan-bien" && <Reviews pid={id} />}
        {tab === "phe-duyet" && <Releases pid={id} />}
        {tab === "nhat-ky" && <Log pid={id} />}
      </>}
    </>
  );
}

export default function Page() {
  return <Suspense><Workspace /></Suspense>;
}
