"use client";
import { useState } from "react";
import { useMe } from "@/components/Shell";
import { Action, Badge, Card, ErrorBox, Markdown, Note, useData } from "@/components/ui";
import { patch } from "@/lib/api";

export default function Page() {
  const me = useMe();
  const { data, error, reload } = useData<any[]>("/admin/agents");
  const [edit, setEdit] = useState<{ code: string; text: string } | null>(null);
  const admin = !!me?.user.system_role;
  return (
    <>
      <h1>Chuyên gia AI</h1>
      <Note>Các “chuyên gia” là hồ sơ vai trò (ABOUTME) hướng dẫn AI; không phải chuyên gia có chứng chỉ. Kết luận chuyên môn, ký và nộp hồ sơ thuộc về người có thẩm quyền.</Note>
      <ErrorBox error={error} />
      <div className="grid2">
        {data?.map((a) => (
          <Card key={a.code} title={<>{a.name} <Badge kind="muted">{a.kind === "provider" ? "vai trò AI" : "bộ môn"}</Badge></>}
            actions={<>{a.provider && <Badge kind="muted">{a.provider}</Badge>}<small className="muted">v{a.version}</small>
              {admin && <button className="btn" onClick={() => setEdit({ code: a.code, text: a.about_md })}>Sửa</button>}</>}>
            {edit?.code === a.code ? <>
              <textarea style={{ minHeight: 300 }} value={edit?.text ?? ""} onChange={(e) => setEdit({ code: a.code, text: e.target.value })} />
              <div className="row"><Action kind="primary" label="Lưu phiên bản mới" run={async () => { await patch(`/admin/agents/${a.code}`, { about_md: edit?.text ?? "" }); setEdit(null); reload(); }} />
                <button className="btn" onClick={() => setEdit(null)}>Huỷ</button></div>
            </> : <details><summary>Xem hồ sơ vai trò</summary><Markdown text={a.about_md} /></details>}
          </Card>
        ))}
      </div>
    </>
  );
}
