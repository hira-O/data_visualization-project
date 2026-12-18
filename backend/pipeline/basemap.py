"""Stage 3: builds backend/data/processed/geo.json, coastlines for the 3D globe and the Pakistan border (Natural Earth).

Run: python backend/pipeline/basemap.py
"""
import json
from pathlib import Path

def decode(topo):
    tf = topo.get("transform"); arcs = []
    for arc in topo["arcs"]:
        x = y = 0; pts = []
        for p in arc:
            if tf:
                x += p[0]; y += p[1]
                pts.append((x * tf["scale"][0] + tf["translate"][0], y * tf["scale"][1] + tf["translate"][1]))
            else:
                pts.append(tuple(p))
        arcs.append(pts)
    return arcs

def line(arcs, ids):
    out = []
    for i in ids:
        seg = arcs[i] if i >= 0 else arcs[~i][::-1]
        out.extend(seg if not out else seg[1:])
    return out

GEO = Path(__file__).resolve().parents[1] / "reference" / "geo"
world110, world50 = (json.load(open(GEO / n)) for n in ("world_110m.json", "countries-50m.json"))
a = decode(world110)
lon, lat = [], []
for g in world110["objects"]["coastlines"]["geometries"]:
    parts = [g["arcs"]] if g["type"] == "LineString" else g["arcs"]
    for part in parts:
        for x, y in line(a, part):
            lon.append(round(x, 2)); lat.append(round(y, 2))
        lon.append(None); lat.append(None)
a50 = decode(world50)
pk_lon, pk_lat = [], []
for g in world50["objects"]["countries"]["geometries"]:
    if str(g.get("id")) == "586":
        polys = [g["arcs"]] if g["type"] == "Polygon" else g["arcs"]
        for poly in polys:
            for ring in poly:
                for x, y in line(a50, ring):
                    pk_lon.append(round(x, 3)); pk_lat.append(round(y, 3))
                pk_lon.append(None); pk_lat.append(None)
out = Path(__file__).resolve().parents[1] / "data" / "processed" / "geo.json"
json.dump({"coast": {"lon": lon, "lat": lat}, "pakistan": {"lon": pk_lon, "lat": pk_lat}}, open(out, "w"), separators=(",", ":"))
print("wrote", out, out.stat().st_size // 1024, "KB", len(lon), "coast points", len(pk_lon), "border points")
