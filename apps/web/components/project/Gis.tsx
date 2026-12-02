"use client";
import { useState } from "react";
import { Action, Badge, Card, ErrorBox, Field, Note, useData } from "@/components/ui";
import { post } from "@/lib/api";

type Geo = any;

function coords(g: Geo, out: number[][] = []): number[][] {
  if (!g) return out;
  if (g.type === "FeatureCollection") g.features.forEach((f: Geo) => coords(f.geometry, out));
  else if (g.type === "Feature") coords(g.geometry, out);
  else if (g.type === "GeometryCollection") g.geometries.forEach((x: Geo) => coords(x, out));
  else {
    const walk = (c: any) => (typeof c[0] === "number" ? out.push(c) : c.forEach(walk));
    walk(g.coordinates);
  }
  return out;
}

function paths(g: Geo, proj: (p: number[]) => string): string[] {
  const res: string[] = [];
  const geom = (x: Geo) => {
    if (!x) return;
    if (x.type === "FeatureCollection") x.features.forEach((f: Geo) => geom(f.geometry));
    else if (x.type === "Feature") geom(x.geometry);
    else if (x.type === "Polygon") res.push(x.coordinates.map((r: number[][]) => "M" + r.map(proj).join("L") + "Z").join(""));
    else if (x.type === "MultiPolygon") x.coordinates.forEach((p: number[][][]) => res.push(p.map((r) => "M" + r.map(proj).join("L") + "Z").join("")));
    else if (x.type === "LineString") res.push("M" + x.coordinates.map(proj).join("L"));
    else if (x.type === "MultiLineString") x.coordinates.forEach((l: number[][]) => res.push("M" + l.map(proj).join("L")));
    else if (x.type === "Point") { const [a, b] = proj(x.coordinates).split(","); res.push(`M${a},${b}m-3,0a3,3 0 1,0 6,0a3,3 0 1,0 -6,0`); }
  };
  geom(g);
  return res;
}

function MapPreview({ layers }: { layers: { geo: Geo; color: string; fill?: boolean }[] }) {
  const all = layers.flatMap((l) => coords(l.geo));
  if (!all.length) return <p className="muted">Chưa có hình học.</p>;
  const xs = all.map((c) => c[0]), ys = all.map((c) => c[1]);
  const [minx, maxx, miny, maxy] = [Math.min(...xs), Math.max(...xs), Math.min(...ys), Math.max(...ys)];
  const W = 640, H = 420, pad = 16;
  const s = Math.min((W - 2 * pad) / (maxx - minx || 1), (H - 2 * pad) / (maxy - miny || 1));
  const proj = (p: number[]) => `${(pad + (p[0] - minx) * s).toFixed(1)},${(H - pad - (p[1] - miny) * s).toFixed(1)}`;
  return (
    <svg viewBox={`0 0 ${W} ${H}`} style={{ width: "100%", maxWidth: W, background: "#f8faf9", border: "1px solid var(--line)", borderRadius: 6 }}>
      {layers.map((l, i) => paths(l.geo, proj).map((d, j) => <path key={`${i}-${j}`} d={d} stroke={l.color} strokeWidth={2} fill={l.fill ? l.color + "22" : "none"} />))}
    </svg>
  );
}

const COLORS = ["#c2410c", "#1d4ed8", "#7c3aed", "#0f766e", "#b91c1c"];

export default function Gis({ pid }: { pid: string }) {
  const gis = useData<any>(`/projects/${pid}/gis`);
  const [f, setF] = useState({ name: "", version: "v1", code: "", set_official: false, kind: "boundary" });
  const [geo, setGeo] = useState<any>(null);
  const [err, setErr] = useState("");
  const d = gis.data;
  return (
    <>
      <Card title="Bản đồ xem nhanh (WGS84)">
        <Note>Xem nhanh để kiểm tra; không thay phần mềm GIS/CAD. Bản vẽ pháp định do chuyên gia lập và ký.</Note>
        <ErrorBox error={gis.error} />
        {d && <MapPreview layers={[...d.boundaries.map((b: any) => ({ geo: b.geojson, color: b.id === d.official_boundary_id ? "#0b6e4f" : "#9ca3af", fill: true })),
          ...d.layers.map((l: any, i: number) => ({ geo: l.geojson, color: COLORS[i % COLORS.length] }))]} />}
      </Card>
      <div className="grid2">
        <Card title="Ranh giới">
          <table><tbody>{d?.boundaries.map((b: any) => <tr key={b.id}><td>{b.name} {b.version}</td><td>{(b.area_m2 / 1e4).toLocaleString("vi-VN", { maximumFractionDigits: 2 })} ha</td>
            <td>{b.id === d.official_boundary_id ? <Badge status="ok">chính thức</Badge> : <Badge kind="muted">tham khảo</Badge>}</td></tr>)}</tbody></table>
        </Card>
        <Card title="Lớp dữ liệu">
          <table><tbody>{d?.layers.map((l: any) => <tr key={l.id}><td>{l.code}</td><td>{l.name}</td><td>{l.feature_count} đối tượng</td>
            <td><Badge kind={l.validation?.valid ? "ok" : "bad"}>{l.validation?.valid ? "hợp lệ" : "lỗi"}</Badge>
              {(l.validation?.errors || []).slice(0, 3).map((e: string, i: number) => <div key={i}><small className="muted">{e}</small></div>)}</td></tr>)}</tbody></table>
        </Card>
      </div>
      <Card title="Nạp GeoJSON">
        <div className="grid3">
          <Field label="Loại"><select value={f.kind} onChange={(e) => setF({ ...f, kind: e.target.value })}><option value="boundary">Ranh giới</option><option value="layer">Lớp dữ liệu</option></select></Field>
          <Field label="Tên"><input value={f.name} onChange={(e) => setF({ ...f, name: e.target.value })} /></Field>
          {f.kind === "boundary" ? <Field label="Phiên bản"><input value={f.version} onChange={(e) => setF({ ...f, version: e.target.value })} /></Field>
            : <Field label="Mã lớp"><input value={f.code} onChange={(e) => setF({ ...f, code: e.target.value })} /></Field>}
          <Field label="Tệp .geojson (EPSG:4326)"><input type="file" accept=".geojson,.json" onChange={async (e) => {
            setErr("");
            const file = e.target.files?.[0];
            if (!file) return;
            try { setGeo(JSON.parse(await file.text())); } catch { setErr("Tệp không phải GeoJSON hợp lệ"); }
          }} /></Field>
          {f.kind === "boundary" && <label className="row"><input type="checkbox" style={{ width: "auto" }} checked={f.set_official} onChange={(e) => setF({ ...f, set_official: e.target.checked })} /> Đặt làm ranh chính thức</label>}
        </div>
        <ErrorBox error={err} />
        <Action kind="primary" label="Nạp" disabled={!geo} run={async () => {
          const body = { name: f.name, version: f.version, code: f.code || null, geojson: geo, set_official: f.set_official };
          await post(`/projects/${pid}/gis/${f.kind === "boundary" ? "boundaries" : "layers"}`, body);
          gis.reload();
        }} />
      </Card>
    </>
  );
}
