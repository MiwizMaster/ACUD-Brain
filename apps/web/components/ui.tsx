"use client";
import { ReactNode, useCallback, useEffect, useState } from "react";
import { tone } from "@/lib/labels";

export function useData<T = any>(path: string | null, deps: unknown[] = []) {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<string>("");
  const [loading, setLoading] = useState(false);
  const reload = useCallback(async () => {
    if (!path) return;
    setLoading(true);
    try {
      const { get } = await import("@/lib/api");
      setData(await get<T>(path));
      setError("");
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setLoading(false);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [path, ...deps]);
  useEffect(() => { reload(); }, [reload]);
  return { data, error, loading, reload, setData };
}

export function Badge({ children, status, kind }: { children: ReactNode; status?: string; kind?: string }) {
  return <span className={`badge ${kind || tone(status)}`}>{children}</span>;
}

export function Card({ title, actions, children }: { title?: ReactNode; actions?: ReactNode; children: ReactNode }) {
  return (
    <section className="card">
      {(title || actions) && <div className="card-head"><h3>{title}</h3><div className="row">{actions}</div></div>}
      {children}
    </section>
  );
}

export function ErrorBox({ error }: { error?: string }) {
  return error ? <div className="alert bad" role="alert">{error}</div> : null;
}

export function Note({ children, kind = "info" }: { children: ReactNode; kind?: string }) {
  return <div className={`alert ${kind}`}>{children}</div>;
}

export function Empty({ children }: { children: ReactNode }) {
  return <p className="muted">{children}</p>;
}

/** Nút thực hiện hành động bất đồng bộ, khoá khi đang chạy, hiện lỗi. */
export function Action({ label, run, kind = "", confirm: confirmText, disabled }: {
  label: ReactNode; run: () => Promise<unknown>; kind?: string; confirm?: string; disabled?: boolean;
}) {
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  return (
    <span className="action">
      <button className={`btn ${kind}`} disabled={busy || disabled} onClick={async () => {
        if (confirmText && !window.confirm(confirmText)) return;
        setBusy(true); setErr("");
        try { await run(); } catch (e) { setErr((e as Error).message); } finally { setBusy(false); }
      }}>{busy ? "Đang xử lý…" : label}</button>
      {err && <span className="err-inline">{err}</span>}
    </span>
  );
}

/** Hiển thị Markdown an toàn (không dùng innerHTML): tiêu đề, danh sách, bảng, trích dẫn, đoạn. */
export function Markdown({ text }: { text: string }) {
  const lines = (text || "").split("\n");
  const out: ReactNode[] = [];
  let i = 0;
  const inline = (s: string, k: number) => {
    const parts = s.split(/(\*\*[^*]+\*\*|\[E-[A-Za-z0-9_-]+\]|\[CHỜ XÁC MINH\]|\[MOCK\])/g);
    return parts.map((p, j) => {
      if (p.startsWith("**") && p.endsWith("**")) return <strong key={`${k}-${j}`}>{p.slice(2, -2)}</strong>;
      if (/^\[E-/.test(p)) return <span key={`${k}-${j}`} className="cite">{p}</span>;
      if (p === "[CHỜ XÁC MINH]") return <span key={`${k}-${j}`} className="badge warn">CHỜ XÁC MINH</span>;
      if (p === "[MOCK]") return <span key={`${k}-${j}`} className="badge mock">MÔ PHỎNG</span>;
      return p;
    });
  };
  while (i < lines.length) {
    const l = lines[i];
    if (/^#{1,4} /.test(l)) {
      const lvl = l.match(/^#+/)![0].length;
      const H = (`h${Math.min(lvl + 1, 5)}`) as "h2";
      out.push(<H key={i}>{inline(l.replace(/^#+ /, ""), i)}</H>);
      i++;
    } else if (/^\|/.test(l)) {
      const rows: string[][] = [];
      while (i < lines.length && /^\|/.test(lines[i])) {
        const cells = lines[i].replace(/^\||\|$/g, "").split("|").map((c) => c.trim());
        if (!cells.every((c) => /^:?-{3,}:?$/.test(c))) rows.push(cells);
        i++;
      }
      out.push(<table key={i} className="md-table"><tbody>{rows.map((r, ri) =>
        <tr key={ri}>{r.map((c, ci) => ri === 0 ? <th key={ci}>{inline(c, ci)}</th> : <td key={ci}>{inline(c, ci)}</td>)}</tr>)}</tbody></table>);
    } else if (/^\s*[-*] /.test(l)) {
      const items: string[] = [];
      while (i < lines.length && /^\s*[-*] /.test(lines[i])) { items.push(lines[i].replace(/^\s*[-*] /, "")); i++; }
      out.push(<ul key={i}>{items.map((it, k) => <li key={k}>{inline(it, k)}</li>)}</ul>);
    } else if (/^> /.test(l)) {
      out.push(<blockquote key={i}>{inline(l.slice(2), i)}</blockquote>);
      i++;
    } else if (l.trim() === "") {
      i++;
    } else {
      out.push(<p key={i}>{inline(l, i)}</p>);
      i++;
    }
  }
  return <div className="md">{out}</div>;
}

export function Tabs({ tabs, value, onChange }: { tabs: [string, string][]; value: string; onChange: (v: string) => void }) {
  return (
    <nav className="tabs" role="tablist">
      {tabs.map(([k, label]) => (
        <button key={k} role="tab" aria-selected={value === k} className={value === k ? "tab active" : "tab"} onClick={() => onChange(k)}>{label}</button>
      ))}
    </nav>
  );
}

export function Field({ label, children, hint }: { label: string; children: ReactNode; hint?: string }) {
  return <label className="field"><span>{label}</span>{children}{hint && <small className="muted">{hint}</small>}</label>;
}
