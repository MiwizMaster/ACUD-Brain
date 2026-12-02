"""GIS cơ bản: đăng ký ranh/lớp GeoJSON, kiểm CRS, topology (ST_IsValid), diện tích (geography).
Không công nhận bản vẽ pháp định; CAD/DWG lưu và giao chuyên gia."""
from __future__ import annotations

import json

from sqlalchemy import text

from ..audit import audit
from ..errors import Unprocessable
from ..models import Boundary, GisLayer

WGS84_NAMES = {None, "EPSG:4326", "urn:ogc:def:crs:OGC:1.3:CRS84", "urn:ogc:def:crs:EPSG::4326"}


def _crs_of(fc: dict) -> str | None:
    return ((fc.get("crs") or {}).get("properties") or {}).get("name")


def _features(fc: dict) -> list:
    if fc.get("type") == "FeatureCollection":
        return fc.get("features", [])
    if fc.get("type") == "Feature":
        return [fc]
    raise Unprocessable("GeoJSON phải là Feature hoặc FeatureCollection")


def register_boundary(db, actor, project, name: str, version: str, geojson: dict, set_official: bool = False,
                      source_version_id=None) -> Boundary:
    crs = _crs_of(geojson)
    if crs not in WGS84_NAMES:
        raise Unprocessable(f"CRS {crs} chưa hỗ trợ ở v1 — chuyển về EPSG:4326 (VN-2000 cần chuyên gia GIS chuyển đổi)")
    geoms = [json.dumps(f["geometry"]) for f in _features(geojson) if f.get("geometry")]
    if not geoms:
        raise Unprocessable("Không có hình học")
    row = db.execute(text(
        "WITH g AS (SELECT ST_SetSRID(ST_GeomFromGeoJSON(x), 4326) AS geom FROM unnest(CAST(:gs AS text[])) AS x) "
        "SELECT ST_AsEWKB(ST_Multi(ST_Union(geom))) AS wkb, bool_and(ST_IsValid(geom)) AS valid, "
        "ST_Area(ST_Union(geom)::geography) AS area, bool_and(GeometryType(geom) IN ('POLYGON','MULTIPOLYGON')) AS poly FROM g"),
        {"gs": geoms}).one()
    if not row.poly:
        raise Unprocessable("Ranh giới phải là Polygon/MultiPolygon khép kín")
    if not row.valid:
        raise Unprocessable("Ranh giới không hợp lệ về topology (tự cắt/không khép)")
    b = Boundary(project_id=project.id, name=name, version=version, crs="EPSG:4326",
                 geom=text_wkb(row.wkb), area_m2=round(row.area, 2), source_version_id=source_version_id)
    db.add(b)
    db.flush()
    if set_official:
        project.boundary_id = b.id
        project.boundary_name = name
    audit(db, actor_id=actor.id, action="gis.boundary", project_id=project.id, target_type="boundary", target_id=b.id,
          after={"name": name, "version": version, "area_m2": float(b.area_m2)})
    return b


def text_wkb(wkb):
    from geoalchemy2.elements import WKBElement
    return WKBElement(bytes(wkb), srid=4326, extended=True)


def register_layer(db, actor, project, code: str, name: str, geojson: dict, source_version_id=None) -> GisLayer:
    crs = _crs_of(geojson)
    feats = _features(geojson)
    geoms = [json.dumps(f["geometry"]) for f in feats if f.get("geometry")]
    v = {"crs_ok": crs in WGS84_NAMES, "features": len(feats), "with_geometry": len(geoms)}
    layer = GisLayer(project_id=project.id, code=code, name=name, crs=crs or "EPSG:4326",
                     boundary_id=project.boundary_id, source_version_id=source_version_id, feature_count=len(feats))
    if geoms and v["crs_ok"]:
        row = db.execute(text(
            "WITH g AS (SELECT ST_SetSRID(ST_GeomFromGeoJSON(x), 4326) AS geom FROM unnest(CAST(:gs AS text[])) AS x) "
            "SELECT ST_AsEWKB(ST_Collect(geom)) AS wkb, count(*) FILTER (WHERE NOT ST_IsValid(geom)) AS invalid, "
            "COALESCE(sum(ST_Area(geom::geography)),0) AS area FROM g"), {"gs": geoms}).one()
        layer.geom = text_wkb(row.wkb)
        v.update({"invalid_geometries": int(row.invalid), "area_m2": round(float(row.area), 2)})
        if project.boundary_id:
            inside = db.execute(text(
                "SELECT ST_CoveredBy(ST_GeomFromEWKB(decode(:w, 'hex')), ST_Buffer(b.geom, 0.000001)) FROM boundaries b WHERE b.id=:b"),
                {"w": bytes(row.wkb).hex(), "b": project.boundary_id}).scalar()
            v["within_boundary"] = bool(inside)
    v["valid"] = bool(v["crs_ok"] and v.get("invalid_geometries", 1) == 0 and v.get("within_boundary", True) and geoms)
    layer.validation = v
    layer.status = "validated" if v["valid"] else "needs_fix"
    db.add(layer)
    db.flush()
    audit(db, actor_id=actor.id, action="gis.layer", project_id=project.id, target_type="gis_layer", target_id=layer.id, after=v)
    return layer
