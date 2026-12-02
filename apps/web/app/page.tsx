"use client";
import Link from "next/link";
import { useMe } from "@/components/Shell";
import { Badge, ErrorBox, Note, useData } from "@/components/ui";
import { fmtTime, fmtUsd, ROLE, SECTION_STATUS } from "@/lib/labels";

function Spark({ values, w = 110, h = 34 }: { values: number[]; w?: number; h?: number }) {
  const max = Math.max(1, ...values);
  const pts = values.map((v, i) => `${(i / Math.max(1, values.length - 1)) * w},${h - 3 - (v / max) * (h - 6)}`).join(" ");
  return (
    <svg className="spark" width={w} height={h} viewBox={`0 0 ${w} ${h}`} aria-hidden>
      <defs><linearGradient id="sg" x1="0" x2="0" y1="0" y2="1"><stop offset="0" stopColor="#c8102e" stopOpacity=".25" /><stop offset="1" stopColor="#c8102e" stopOpacity="0" /></linearGradient></defs>
      <polygon points={`0,${h} ${pts} ${w},${h}`} fill="url(#sg)" />
      <polyline points={pts} fill="none" stroke="#c8102e" strokeWidth="2" strokeLinejoin="round" />
    </svg>
  );
}

function Ring({ value, total, size = 112 }: { value: number; total: number; size?: number }) {
  const r = size / 2 - 9, c = 2 * Math.PI * r, pct = total ? value / total : 0;
  return (
    <div className="ring" style={{ width: size, height: size }}>
      <svg width={size} height={size}>
        <circle cx={size / 2} cy={size / 2} r={r} stroke="#f0f0f3" strokeWidth="10" fill="none" />
        <circle cx={size / 2} cy={size / 2} r={r} stroke="url(#rg)" strokeWidth="10" fill="none" strokeLinecap="round"
          strokeDasharray={`${c * pct} ${c}`} transform={`rotate(-90 ${size / 2} ${size / 2})`} />
        <defs><linearGradient id="rg"><stop offset="0" stopColor="#ff5a72" /><stop offset="1" stopColor="#a50d26" /></linearGradient></defs>
      </svg>
      <span>{Math.round(pct * 100)}%</span>
    </div>
  );
}

const PROV_COLOR: Record<string, string> = { openai: "#10a37f", anthropic: "#d97757", gemini: "#4f7cf7", perplexity: "#1f8a9e" };
const PROV_INI: Record<string, string> = { openai: "GPT", anthropic: "CL", gemini: "GE", perplexity: "PX" };

export default function Dashboard() {
  const me = useMe();
  const { data: o, error } = useData<any>("/dashboard/overview");
  const mine = useData<any>("/dashboard");
  const k = o?.kpi;
  const days = (o?.tasks_per_day || []).map((d: any) => d.n);
  const anyLive = o?.providers?.some((p: any) => p.live);
  return (
    <>
      <section className="hero">
        <div className="eyebrow">ACUD Brain · In-house AI operating system</div>
        <h1>Xin chào{me ? `, ${me.user.full_name}` : ""}</h1>
        <p>Trung tâm điều hành AI của ACUD cho đồ án quy hoạch, chương trình phát triển đô thị và hạ tầng kỹ thuật.
          {o?.scope === "system" ? " Anh/chị đang xem số liệu toàn hệ thống (chỉ số đếm, không mở nội dung hồ sơ)." : ""}</p>
        {k && <div className="hero-stats">
          <div><b>{k.projects}</b><span>Dự án</span></div>
          <div><b>{k.approved_sections}/{k.required_sections}</b><span>Mục bắt buộc đã duyệt</span></div>
          <div><b>{k.tasks_done}</b><span>Tác vụ AI hoàn thành</span></div>
          <div><b>{k.experts}</b><span>Chuyên gia AI</span></div>
          <div><b><span className={`pulse ${anyLive ? "" : "mock"}`} /> {anyLive ? "Đang kết nối" : "Mô phỏng"}</b><span>Trạng thái AI</span></div>
        </div>}
      </section>
      <ErrorBox error={error} />
      {o?.demo_projects > 0 && <Note kind="demo"><b>DỮ LIỆU MINH HOẠ.</b> Có {o.demo_projects} dự án gắn nhãn DEMO được tạo để xem trước chức năng. Số liệu, văn bản và nội dung AI trong các dự án này là giả lập, không phải hồ sơ thật.</Note>}
      {o && !anyLive && <Note kind="mock">Chưa có API key của ChatGPT, Claude, Gemini, Perplexity: AI đang chạy chế độ <b>MÔ PHỎNG</b>. Nội dung có nhãn MÔ PHỎNG không phải kết quả AI thật.</Note>}

      {k && <div className="grid4" style={{ marginBottom: 16 }}>
        <div className="kpi"><div className="label">Tác vụ AI · 14 ngày</div><div className="value">{days.reduce((a: number, b: number) => a + b, 0)}</div>
          <div className="sub">Đang chạy {k.tasks_running} · chờ {k.tasks_queued} · lỗi {k.tasks_failed}</div><Spark values={days} /></div>
        <div className="kpi"><div className="label">Lỗi chặn đang mở</div><div className="value" style={{ color: k.blockers ? "var(--red)" : undefined }}>{k.blockers}</div>
          <div className="sub">BLOCKER phải xử lý trước khi duyệt</div></div>
        <div className="kpi"><div className="label">Kho tri thức</div><div className="value">{k.sources}</div>
          <div className="sub">nguồn · {k.evidence} trích dẫn · {k.metrics} chỉ tiêu · {k.gis_layers} lớp GIS</div></div>
        <div className="kpi"><div className="label">Chi phí AI (ước tính)</div><div className="value">{fmtUsd(k.spent_estimated_usd)}</div>
          <div className="sub">Hạn mức {fmtUsd(k.budget_usd)}</div>
          <div className="progress" style={{ marginTop: 8 }}><div style={{ width: `${k.budget_usd ? Math.min(100, (100 * k.spent_estimated_usd) / k.budget_usd) : 0}%` }} /></div></div>
      </div>}

      {o && <div className="grid2">
        <section className="card">
          <div className="card-head"><h3>Dây chuyền hồ sơ</h3><span className="muted small">Số mục theo trạng thái, mọi dự án</span></div>
          <div className="pipeline">
            {Object.entries(o.pipeline).map(([s, n]) => (
              <div key={s} className={`stage ${s === "APPROVED" ? "done" : (s === "NEEDS_DECISION" || s === "IN_REVIEW") && (n as number) > 0 ? "hot" : ""}`}>
                <b>{n as number}</b><span>{SECTION_STATUS[s]}</span></div>))}
          </div>
          <div className="row" style={{ marginTop: 16, gap: 18 }}>
            <Ring value={k.approved_sections} total={k.required_sections} />
            <div><b>Tiến độ mục bắt buộc</b><p className="muted" style={{ margin: "4px 0" }}>{k.approved_sections} trên {k.required_sections} mục bắt buộc đã được chủ nhiệm duyệt đúng phiên bản.</p>
              <div className="flow"><span className="step">Viết</span><span className="arrow">→</span><span className="step">Phản biện</span><span className="arrow">→</span>
                <span className="step">Kiểm máy</span><span className="arrow">→</span><span className="step">Sửa</span><span className="arrow">→</span><span className="step">Duyệt</span></div></div>
          </div>
        </section>
        <section className="card">
          <div className="card-head"><h3>Tổ chuyên gia AI</h3><Link href="/experts" className="small">{k.experts} vai trò · {k.expert_knowledge} tri thức chuyên gia →</Link></div>
          <div className="grid2" style={{ gap: 10 }}>
            {o.providers.map((p: any) => {
              const u = o.usage.find((x: any) => x.provider === p.provider || x.provider === `mock:${p.provider}`);
              return (
                <div className="prov" key={p.provider}>
                  <div className="ico" style={{ background: PROV_COLOR[p.provider] }}>{PROV_INI[p.provider]}</div>
                  <div style={{ minWidth: 0 }}>
                    <div className="row" style={{ gap: 6 }}><b>{p.label}</b><span className={`pulse ${p.live ? "" : "mock"}`} /><small className="muted">{p.live ? (p.model || "đã kết nối") : "mô phỏng"}</small></div>
                    <div className="small muted">{p.role}</div>
                    <div className="small">{u ? `${u.calls} lượt · ${(u.tokens / 1000).toFixed(1)}k token` : "chưa có lượt gọi"}</div>
                  </div>
                </div>);
            })}
          </div>
        </section>
      </div>}

      {o && <div className="grid2">
        <section className="card">
          <div className="card-head"><h3>Dự án</h3><Link href="/projects" className="small">Tất cả dự án →</Link></div>
          {!o.projects.length && <p className="muted">Chưa có dự án. {me?.user.system_role === "system_admin" ? "Tạo tài khoản Quản trị công ty ở mục Dự án để bắt đầu." : ""}</p>}
          {(mine.data?.projects?.length ? mine.data.projects : o.projects).map((p: any) => {
            const demo = p.is_demo ?? String(p.code).startsWith("DEMO-");
            return (
              <div className="proj-row" key={p.id}>
                <div style={{ minWidth: 0 }}>
                  <div className="row" style={{ gap: 6 }}>{demo && <Badge kind="demo">DEMO</Badge>}<Link href={`/projects/${p.id}`}><b>{p.code}</b></Link>{p.role && <Badge kind="muted">{ROLE[p.role] || p.role}</Badge>}</div>
                  <div className="small muted" style={{ whiteSpace: "nowrap", overflow: "hidden", textOverflow: "ellipsis" }}>{p.name}</div>
                </div>
                {p.progress ? <div><div className="small muted">{p.progress.approved}/{p.progress.required} mục đã duyệt</div>
                  <div className="progress"><div style={{ width: `${p.progress.required ? (100 * p.progress.approved) / p.progress.required : 0}%` }} /></div></div>
                  : <span className="small muted">{p.member ? "" : "Chỉ siêu dữ liệu"}</span>}
              </div>);
          })}
        </section>
        <section className="card">
          <div className="card-head"><h3>Hoạt động gần đây</h3><span className="muted small">Thời gian thực từ nhật ký sự kiện</span></div>
          {!o.activity.length && <p className="muted">Chưa có hoạt động.</p>}
          <ul className="timeline">
            {o.activity.map((a: any, i: number) => <li key={i}><span className="dot" /><span><b>{a.label}</b> <span className="muted">· {a.project}</span></span><small className="muted">{fmtTime(a.time)}</small></li>)}
          </ul>
        </section>
      </div>}
    </>
  );
}
