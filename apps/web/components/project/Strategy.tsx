"use client";
import { useState } from "react";
import { Action, Badge, Card, ErrorBox, Field, Note, useData } from "@/components/ui";
import { post, put } from "@/lib/api";
import { run_tasks_hint } from "./hints";

export default function Strategy({ pid }: { pid: string }) {
  const alts = useData<any>(`/projects/${pid}/alternatives`);
  const outline = useData<any>(`/projects/${pid}/outline`);
  const [q, setQ] = useState({ question_code: "Q-01", question: "", section_id: "" });
  const [sc, setSc] = useState<Record<string, { level: string; rationale: string }>>({});
  const d = alts.data;
  const groups: Record<string, any[]> = {};
  d?.items.forEach((a: any) => (groups[a.question_code] = groups[a.question_code] || []).push(a));
  const dinhHuong = (outline.data?.nodes || []).filter((n: any) => n.kind === "dinh_huong");
  return (
    <>
      <Card title="Tìm phương án định hướng">
        <Note>ChatGPT và Claude đề xuất độc lập, Perplexity tìm phản chứng. Phương án chỉ được chọn khi ≥ 2 người chấm độc lập, điểm trung bình ≥ {d?.threshold ?? 80}/100 và không có lỗi chặn. {run_tasks_hint}</Note>
        <div className="grid3">
          <Field label="Mã câu hỏi"><input value={q.question_code} onChange={(e) => setQ({ ...q, question_code: e.target.value })} /></Field>
          <Field label="Mục định hướng"><select value={q.section_id} onChange={(e) => setQ({ ...q, section_id: e.target.value })}>
            <option value="">– không gắn –</option>{dinhHuong.map((n: any) => <option key={n.id} value={n.id}>{n.code} {n.title}</option>)}</select></Field>
        </div>
        <Field label="Câu hỏi quyết định"><textarea value={q.question} onChange={(e) => setQ({ ...q, question: e.target.value })} placeholder="VD: Hướng phát triển hệ thống xử lý nước thải đến 2040?" /></Field>
        <Action kind="primary" label="Chạy đề xuất phương án" run={async () => { await post(`/projects/${pid}/strategy/run`, { ...q, section_id: q.section_id || null }); setTimeout(alts.reload, 3000); }} />
        <button className="btn" onClick={alts.reload}>Tải lại</button>
      </Card>
      <ErrorBox error={alts.error} />
      {Object.entries(groups).map(([code, items]) => (
        <Card key={code} title={`${code}: ${items[0].question}`}>
          {items.map((a) => (
            <div key={a.id} className="issue">
              <div className="row" style={{ justifyContent: "space-between" }}>
                <b>{a.code} – {a.title}</b>
                <div className="row">
                  <Badge kind={a.proposer.startsWith("mock") ? "mock" : "muted"}>{a.proposer}</Badge>
                  {a.evaluation.passes ? <Badge status="ok">Đạt ngưỡng</Badge> : <Badge status="warn">Chưa đạt</Badge>}
                  {a.status === "chosen" && <Badge status="ok">Đã chọn</Badge>}
                </div>
              </div>
              <p>{a.content?.summary}</p>
              {a.content?.tradeoffs && <p className="muted">Đánh đổi: {String(a.content.tradeoffs)}</p>}
              <p>Điểm trung bình: <b>{a.evaluation.average ?? "-"}</b> · người chấm độc lập: {a.evaluation.independent_scorers}
                {a.evaluation.deviations.length > 0 && <> · lệch ≥2 mức: {a.evaluation.deviations.map((x: any) => x.criterion).join(", ")}</>}
                {a.evaluation.blocked && <Badge status="bad">Lỗi chặn: {a.evaluation.blockers.join(", ")}</Badge>}</p>
              <table><thead><tr><th>Tiêu chí</th><th>Trọng số</th><th>Mức (0–4)</th><th>Lý do</th><th></th></tr></thead>
                <tbody>{d.criteria.map((c: any) => {
                  const k = `${a.id}:${c.code}`;
                  const v = sc[k] || { level: "", rationale: "" };
                  return <tr key={c.code}><td>{c.name}</td><td>{c.weight}</td>
                    <td><select value={v.level} onChange={(e) => setSc({ ...sc, [k]: { ...v, level: e.target.value } })}><option value="">–</option>
                      {Object.entries(d.levels).map(([lv, txt]) => <option key={lv} value={lv}>{lv} – {String(txt)}</option>)}</select></td>
                    <td><input value={v.rationale} onChange={(e) => setSc({ ...sc, [k]: { ...v, rationale: e.target.value } })} /></td>
                    <td><Action label="Chấm" disabled={v.level === ""} run={async () => { await post(`/projects/${pid}/alternatives/${a.id}/score`, { criterion: c.code, level: Number(v.level), rationale: v.rationale }); alts.reload(); }} /></td></tr>;
                })}</tbody></table>
              <div className="row" style={{ marginTop: 6 }}>
                <span>Lỗi chặn:</span>
                {d.blocker_types.map((b: string) => <label key={b} className="row" style={{ gap: 2 }}><input type="checkbox" style={{ width: "auto" }} checked={a.blockers.includes(b)}
                  onChange={async (e) => { await put(`/projects/${pid}/alternatives/${a.id}/blockers`, { blockers: e.target.checked ? [...a.blockers, b] : a.blockers.filter((x: string) => x !== b) }); alts.reload(); }} />{b}</label>)}
                <Action kind="primary" label="Chọn phương án" confirm="Ghi quyết định chọn phương án này vào sổ quyết định?" run={async () => { await post(`/projects/${pid}/alternatives/${a.id}/choose`, { comment: "" }); alts.reload(); }} />
              </div>
            </div>
          ))}
        </Card>
      ))}
    </>
  );
}
