"use client";
import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useState } from "react";
import { Action, Badge, ErrorBox, Markdown, Note, Tabs, useData } from "@/components/ui";
import { get, newKey, post } from "@/lib/api";
import { fmtTime, ISSUE_STATUS, providerLabel, SECTION_STATUS, SEVERITY, STAGE, TASK_STATUS } from "@/lib/labels";

function Diff({ text }: { text: string }) {
  return <div className="diff">{text.split("\n").map((l, i) =>
    <span key={i} className={l.startsWith("+") && !l.startsWith("+++") ? "add" : l.startsWith("-") && !l.startsWith("---") ? "del" : ""}>{l}{"\n"}</span>)}</div>;
}

export default function Studio() {
  const { id, sid } = useParams<{ id: string; sid: string }>();
  const project = useData<any>(`/projects/${id}`);
  const outline = useData<any>(`/projects/${id}/outline`);
  const sec = useData<any>(`/projects/${id}/sections/${sid}`);
  const [right, setRight] = useState("issues");
  const [view, setView] = useState<{ kind: "current" | "rev" | "diff" | "edit"; text?: string }>({ kind: "current" });
  const [edit, setEdit] = useState("");
  const [chat, setChat] = useState<{ q: string; a?: string; model?: string }[]>([]);
  const [msg, setMsg] = useState("");
  const [resp, setResp] = useState<Record<string, string>>({});
  const [issueForm, setIssueForm] = useState({ severity: "MAJOR", locator: "", rationale: "", suggested_fix: "", acceptance_test: "" });
  const s = sec.data;
  const role = project.data?.role;
  const running = s?.tasks?.some((t: any) => ["READY", "RUNNING"].includes(t.status));

  useEffect(() => {
    if (!running) return;
    const t = setInterval(() => { sec.reload(); outline.reload(); }, 3000);
    return () => clearInterval(t);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [running]);
  useEffect(() => { setView({ kind: "current" }); }, [sid]);

  const cur = s?.current;
  const mock = cur?.model?.startsWith?.("mock") || cur?.content_md?.includes("[MOCK]");
  return (
    <>
      <div className="row" style={{ justifyContent: "space-between" }}>
        <h1><Link href={`/projects/${id}`}>{project.data?.code}</Link> · AI Studio</h1>
        {s && <div className="row"><Badge status={s.node.status}>{SECTION_STATUS[s.node.status] || s.node.status}</Badge>
          {running && <Badge status="RUNNING">AI đang chạy…</Badge>}</div>}
      </div>
      <ErrorBox error={sec.error} />
      <div className="studio">
        <div className="pane">
          <h3>Đề cương</h3>
          {outline.data?.nodes.map((n: any) => (
            <Link key={n.id} href={`/projects/${id}/studio/${n.id}`} className={n.id === sid ? "outline-item active" : "outline-item"}>
              <div>{n.code} {n.title}</div><Badge status={n.status}>{SECTION_STATUS[n.status] || n.status}</Badge>
            </Link>))}
        </div>

        <div className="pane">
          {s && <>
            <div className="row" style={{ justifyContent: "space-between" }}>
              <h2 style={{ margin: 0 }}>{s.node.code} – {s.node.title}</h2>
              <div className="row">
                <Action kind="primary" label={cur ? "Viết lại + phản biện" : "Viết bản nháp"} disabled={running}
                  run={async () => { await post(`/projects/${id}/sections/${sid}/run`, { mode: "full" }, { "Idempotency-Key": newKey() }); sec.reload(); }} />
                {cur && <Action label="Chỉ phản biện bản hiện tại" disabled={running}
                  run={async () => { await post(`/projects/${id}/sections/${sid}/run`, { mode: "review" }, { "Idempotency-Key": newKey() }); sec.reload(); }} />}
                {cur && <button className="btn" onClick={() => { setEdit(cur.content_md); setView({ kind: "edit" }); }}>Sửa tay</button>}
              </div>
            </div>
            {mock && <Note kind="mock">Nội dung do <b>provider mô phỏng</b> tạo (chưa có API key). Không dùng làm văn bản chuyên môn.</Note>}
            {s.node.status === "STALE" && <Note kind="warn">Dữ liệu nguồn đã thay đổi sau khi mục được duyệt. Cần chạy lại hoặc sửa và duyệt lại.</Note>}
            {s.node.status === "NEEDS_DECISION" && <Note kind="warn">Cần chủ nhiệm quyết định: xem lỗi chặn còn mở, tác vụ lỗi hoặc vượt ngân sách ở khung bên phải.</Note>}
            <div className="row" style={{ margin: "8px 0" }}>
              <select value={view.kind === "rev" ? "rev" : ""} onChange={async (e) => {
                const rid = e.target.value;
                if (!rid) return setView({ kind: "current" });
                const r = await get(`/projects/${id}/sections/${sid}/revisions/${rid}`);
                setView({ kind: "rev", text: r.content_md });
              }} style={{ width: 260 }}>
                <option value="">Bản hiện hành {cur ? `(v${cur.revision_no})` : ""}</option>
                {s.revisions.map((r: any) => <option key={r.id} value={r.id}>v{r.revision_no} · {r.author_type === "ai" ? providerLabel(r.model?.split(":")[0]) : "người"} · {fmtTime(r.created_at)}</option>)}
              </select>
              {s.revisions.length > 1 && <button className="btn" onClick={async () => {
                const [b, a] = s.revisions;
                const d = await get(`/projects/${id}/sections/${sid}/diff?a=${a.id}&b=${b.id}`);
                setView({ kind: "diff", text: d.diff });
              }}>So sánh 2 bản gần nhất</button>}
            </div>
            {view.kind === "edit" ? <>
              <textarea style={{ minHeight: 420 }} value={edit} onChange={(e) => setEdit(e.target.value)} />
              <div className="row"><Action kind="primary" label="Lưu thành revision mới" run={async () => {
                await post(`/projects/${id}/sections/${sid}/revisions`, { base_revision_id: cur?.id ?? null, content_md: edit, note: "Sửa tay" });
                setView({ kind: "current" }); sec.reload();
              }} /><button className="btn" onClick={() => setView({ kind: "current" })}>Huỷ</button></div>
            </> : view.kind === "diff" ? <Diff text={view.text || ""} />
              : <Markdown text={view.kind === "rev" ? view.text || "" : cur?.content_md || "_Chưa có nội dung. Bấm “Viết bản nháp”._"} />}
            {cur && <div className="card" style={{ marginTop: 12 }}>
              <div className="row" style={{ justifyContent: "space-between" }}>
                <small className="muted">v{cur.revision_no} · sha256 {cur.content_hash.slice(0, 16)}… · trích dẫn {cur.evidence_codes.join(", ") || "-"}</small>
                {role === "project_lead" && <div className="row">
                  <Action kind="primary" label="Duyệt bản này" confirm={`Duyệt ${s.node.code} v${cur.revision_no}?`}
                    run={async () => { await post(`/projects/${id}/sections/${sid}/approve`, { revision_id: cur.id, content_hash: cur.content_hash, comment: "" }); sec.reload(); outline.reload(); }} />
                  <Action label="Yêu cầu sửa thêm 1 vòng" run={async () => { await post(`/projects/${id}/sections/${sid}/request-changes`, { comment: "Yêu cầu sửa thêm", more_rounds: 1 }); sec.reload(); }} />
                </div>}
              </div>
            </div>}
          </>}
        </div>

        <div className="pane">
          <Tabs tabs={[["issues", `Phản biện (${s?.issues?.length ?? 0})`], ["tasks", "Tác vụ"], ["chat", "Trao đổi"], ["visuals", "Hình/bảng"]]} value={right} onChange={setRight} />
          {right === "issues" && <>
            {s?.issues.map((i: any) => (
              <div key={i.id} className="issue">
                <div className="row"><b>{i.code}</b><Badge status={i.severity}>{SEVERITY[i.severity]}</Badge><Badge status={i.status}>{ISSUE_STATUS[i.status]}</Badge><small className="muted">{i.origin}</small></div>
                <p style={{ margin: "4px 0" }}>{i.rationale}</p>
                {i.suggested_fix && <small>Gợi ý: {i.suggested_fix}</small>}
                {i.acceptance_test && <div><small className="muted">Kiểm đạt: {i.acceptance_test}</small></div>}
                {i.responses.map((r: any, k: number) => <div key={k}><small>↳ {r.actor_type}: {r.response} {r.note}</small></div>)}
                {i.status !== "CLOSED" && <div className="row" style={{ marginTop: 4 }}>
                  <input placeholder="Ghi chú" value={resp[i.id] || ""} onChange={(e) => setResp({ ...resp, [i.id]: e.target.value })} />
                  {role === "reviewer" || role === "project_lead" ? <Action label="Đóng" run={async () => { await post(`/projects/${id}/reviews/issues/${i.id}/respond`, { status: "CLOSED", note: resp[i.id] || "" }); sec.reload(); }} /> : null}
                  <Action label="Phản hồi" run={async () => { await post(`/projects/${id}/reviews/issues/${i.id}/respond`, { status: "RESPONDED", note: resp[i.id] || "" }); sec.reload(); }} />
                  {role === "project_lead" && <Action label="Không sửa" run={async () => { await post(`/projects/${id}/reviews/issues/${i.id}/respond`, { status: "WONTFIX", note: resp[i.id] || "", lead_decision: resp[i.id] || "Chủ nhiệm quyết định giữ nguyên" }); sec.reload(); }} />}
                </div>}
              </div>))}
            {(role === "reviewer" || role === "project_lead") && cur && <div className="issue">
              <b>Thêm ý kiến phản biện</b>
              <select value={issueForm.severity} onChange={(e) => setIssueForm({ ...issueForm, severity: e.target.value })}>{Object.entries(SEVERITY).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select>
              <input placeholder="Vị trí (dòng/đoạn)" value={issueForm.locator} onChange={(e) => setIssueForm({ ...issueForm, locator: e.target.value })} />
              <textarea style={{ minHeight: 60 }} placeholder="Vấn đề và lý do" value={issueForm.rationale} onChange={(e) => setIssueForm({ ...issueForm, rationale: e.target.value })} />
              <input placeholder="Cách kiểm đạt" value={issueForm.acceptance_test} onChange={(e) => setIssueForm({ ...issueForm, acceptance_test: e.target.value })} />
              <Action label="Thêm" run={async () => { await post(`/projects/${id}/sections/${sid}/issues`, issueForm); setIssueForm({ ...issueForm, rationale: "", locator: "" }); sec.reload(); }} />
            </div>}
          </>}
          {right === "tasks" && <table><tbody>{s?.tasks.map((t: any) => <tr key={t.id}><td>{STAGE[t.stage] || t.stage}{t.round ? ` v${t.round}` : ""}<br /><small className="muted">{providerLabel(t.provider)}</small></td>
            <td><Badge status={t.status}>{TASK_STATUS[t.status]}</Badge>{t.error && <div><small className="muted">{t.error}</small></div>}</td>
            <td>{["FAILED", "WAITING_INPUT"].includes(t.status) && <Action label="Chạy lại" run={async () => { await post(`/projects/${id}/tasks/${t.id}/control`, { action: "retry" }); sec.reload(); }} />}</td></tr>)}</tbody></table>}
          {right === "chat" && <>
            <Note>Trao đổi chuyên đề với AI theo mục này. Câu trả lời không tự thay nội dung; muốn áp dụng hãy sửa tay và lưu revision.</Note>
            {chat.map((c, i) => <div key={i} className="issue"><b>Hỏi:</b> {c.q}<br />{c.a ? <><b>Đáp</b> <small className="muted">({c.model})</small>: <Markdown text={c.a} /></> : <i>Đang trả lời…</i>}</div>)}
            <textarea style={{ minHeight: 60 }} value={msg} onChange={(e) => setMsg(e.target.value)} />
            <Action label="Gửi" disabled={!msg.trim()} run={async () => {
              const q = msg; setMsg(""); setChat((c) => [...c, { q }]);
              const r = await post(`/projects/${id}/sections/${sid}/chat`, { message: q });
              setChat((c) => c.map((x) => x.q === q && !x.a ? { ...x, a: r.reply, model: r.model } : x));
            }} />
          </>}
          {right === "visuals" && (s?.visuals.length ? s.visuals.map((v: any) => <div key={v.id} className="issue"><b>{v.code}</b> <Badge kind="muted">{v.status}</Badge><pre>{JSON.stringify(v.spec, null, 2)}</pre></div>)
            : <p className="muted">Chưa có đề xuất hình/bảng.</p>)}
        </div>
      </div>
    </>
  );
}
