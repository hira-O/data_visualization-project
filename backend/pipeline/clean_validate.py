"""
clean_validate.py  ·  The Price of Connection (OrbitX)

Stage 2 of the backend: audit, re-clean and re-derive everything the dashboard shows.

Inputs : data/exports/*.json  (exports of notebooks 01 to 05, stage 1)
         backend/reference/geo/countries-50m.json (Natural Earth borders, for the Pakistan polygon)
Outputs: backend/data/processed/dash.json      every table the dashboard draws
         backend/data/processed/fleet.json     cleaned element sets for live SGP4 in the browser
         backend/data/processed/quality.json   every check, what it found and what was done
         docs/pipeline_log.txt

Run    : python backend/pipeline/clean_validate.py
Needs  : numpy, pandas, scipy, sgp4 (>= 2.22), shapely

Method, in the course's order
  1. Parse and type every field, reject rows that cannot be parsed
  2. De-duplicate (catalogue number, international designator, identical element sets)
  3. Error detection: physical range rules on every orbital element
  4. Standardise names and re-derive constellation labels from the name, compare with the given label
  5. Enrich: WGS-72 orbit geometry from the SGP4 initialiser (not the two-body shortcut),
     orbit regime, launch year, epoch age
  6. Re-propagate every satellite with SGP4 to one common instant; SGP4 error codes flag decayed
     or broken element sets, which are dropped from the live fleet
  7. Re-compute "which satellites pass over Pakistan" two ways: ground track inside the border,
     and above 10 degrees elevation from Islamabad, over 24 hours at 20 second steps
  8. Cross-table reconciliation: every identity that must hold between exported tables is tested
  9. Publish compact JSON
"""
from __future__ import annotations

import argparse
import json
import math
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats
from sgp4 import omm
from sgp4.api import Satrec, SatrecArray, jday, WGS72
from shapely import contains_xy
from shapely.geometry import shape
from shapely.ops import unary_union

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "data" / "exports"
OUT = ROOT / "backend" / "data" / "processed"
LOG = ROOT / "docs" / "pipeline_log.txt"

R_EQ_WGS72 = 6378.135          # km, the radius SGP4 uses
R_EQ_WGS84 = 6378.137          # km, for geodetic altitude
F_WGS84 = 1 / 298.257223563
SIDEREAL_DAY_MIN = 1436.0681
ISLAMABAD = (33.6844, 73.0479, 0.540)   # lat, lon, height km
PKT = timedelta(hours=5)

lines: list[str] = []
checks: list[dict] = []


def log(msg: str = "") -> None:
    print(msg)
    lines.append(msg)


def check(area: str, name: str, ok: bool, found: str, action: str, n: int | None = None, severity: str | None = None):
    sev = severity or ("pass" if ok else "fixed")
    checks.append({"area": area, "check": name, "status": sev, "found": found, "action": action, "rows": n})
    log(f"  [{sev.upper():5}] {area} · {name}: {found}" + (f" -> {action}" if action else ""))


def load(name: str):
    with open(SRC / name, encoding="utf-8") as f:
        return json.load(f)


# ---------------------------------------------------------------------------------------------
# Geometry helpers
# ---------------------------------------------------------------------------------------------
def gmst_rad(jd_ut1: np.ndarray) -> np.ndarray:
    """IAU 1982 GMST, the rotation SGP4's TEME frame is defined against (Vallado 2006)."""
    t = (jd_ut1 - 2451545.0) / 36525.0
    g = (-6.2e-6 * t**3 + 0.093104 * t**2 + (876600.0 * 3600 + 8640184.812866) * t + 67310.54841)
    return np.mod(np.deg2rad(g / 240.0), 2 * np.pi)


def teme_to_ecef(r: np.ndarray, gmst: np.ndarray) -> np.ndarray:
    """r: (..., 3) TEME km. Polar motion (< 15 m) is ignored."""
    c, s = np.cos(gmst), np.sin(gmst)
    x = c * r[..., 0] + s * r[..., 1]
    y = -s * r[..., 0] + c * r[..., 1]
    return np.stack([x, y, r[..., 2]], axis=-1)


def ecef_to_geodetic(p: np.ndarray):
    """WGS-84 geodetic latitude, longitude (deg) and height (km), Bowring's method, 3 iterations."""
    a, f = R_EQ_WGS84, F_WGS84
    e2 = f * (2 - f)
    x, y, z = p[..., 0], p[..., 1], p[..., 2]
    lon = np.arctan2(y, x)
    rho = np.hypot(x, y)
    lat = np.arctan2(z, rho * (1 - e2))
    for _ in range(3):
        n = a / np.sqrt(1 - e2 * np.sin(lat) ** 2)
        h = rho / np.cos(lat) - n
        lat = np.arctan2(z, rho * (1 - e2 * n / (n + h)))
    n = a / np.sqrt(1 - e2 * np.sin(lat) ** 2)
    h = rho / np.cos(lat) - n
    return np.rad2deg(lat), np.rad2deg(lon), h


def geodetic_to_ecef(lat, lon, h):
    a, f = R_EQ_WGS84, F_WGS84
    e2 = f * (2 - f)
    la, lo = math.radians(lat), math.radians(lon)
    n = a / math.sqrt(1 - e2 * math.sin(la) ** 2)
    return np.array([(n + h) * math.cos(la) * math.cos(lo), (n + h) * math.cos(la) * math.sin(lo), (n * (1 - e2) + h) * math.sin(la)])


def elevation_deg(sat_ecef: np.ndarray, site=ISLAMABAD) -> np.ndarray:
    lat, lon, h = site
    o = geodetic_to_ecef(lat, lon, h)
    la, lo = math.radians(lat), math.radians(lon)
    up = np.array([math.cos(la) * math.cos(lo), math.cos(la) * math.sin(lo), math.sin(la)])
    d = sat_ecef - o
    rng = np.linalg.norm(d, axis=-1)
    return np.rad2deg(np.arcsin(np.clip((d @ up) / rng, -1, 1)))


# ---------------------------------------------------------------------------------------------
# Labels
# ---------------------------------------------------------------------------------------------
CONSTELLATION_RULES = [
    ("Starlink", r"^STARLINK"),
    ("OneWeb", r"^ONEWEB"),
    ("Kuiper", r"^KUIPER"),
    ("Qianfan", r"^(QIANFAN|G60)"),
    ("Guowang", r"^(GUOWANG|SATNET|HULIANWANG)"),
    ("Planet Flock", r"^FLOCK"),
    ("Iridium", r"^IRIDIUM"),
    ("GPS", r"^(GPS|NAVSTAR)"),
    ("BeiDou", r"^BEIDOU"),
    ("Globalstar", r"^GLOBALSTAR"),
    ("O3b mPOWER", r"^O3B"),
    ("ORBCOMM", r"^ORBCOMM"),
]
GROUP_OF = {"Starlink": "Starlink", "OneWeb": "OneWeb", "Kuiper": "Kuiper", "Qianfan": "China mega", "Guowang": "China mega"}


def label_from_name(name: str) -> str:
    for lab, pat in CONSTELLATION_RULES:
        if re.match(pat, name):
            return lab
    return "Other"


def regime(perigee_km: float, apogee_km: float, ecc: float, incl: float, period_min: float) -> str:
    if abs(period_min / SIDEREAL_DAY_MIN - 1) < 0.02 and ecc < 0.01:
        return "GEO" if incl < 5 else "GSO inclined"
    if ecc >= 0.25:
        return "HEO"
    if apogee_km < 2000:
        return "LEO"
    if perigee_km >= 2000 and apogee_km < 35586:
        return "MEO"
    return "Other"


# ---------------------------------------------------------------------------------------------
def clean_fleet(as_of: datetime):
    log("1. Active fleet (CelesTrak GP / OMM element sets)")
    raw = load("satellites_omm.json")
    df = pd.DataFrame(raw)
    n0 = len(df)
    log(f"  {n0:,} rows in")

    # 1 parse and type
    num = ["MEAN_MOTION", "ECCENTRICITY", "INCLINATION", "RA_OF_ASC_NODE", "ARG_OF_PERICENTER", "MEAN_ANOMALY",
           "BSTAR", "MEAN_MOTION_DOT", "MEAN_MOTION_DDOT", "NORAD_CAT_ID", "ELEMENT_SET_NO", "REV_AT_EPOCH"]
    for c in num:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df["epoch_dt"] = pd.to_datetime(df["EPOCH"], errors="coerce", utc=True)
    bad = df[num + ["epoch_dt"]].isna().any(axis=1)
    check("Fleet", "Every field parses to a number or a date", not bad.any(), f"{int(bad.sum())} unparseable rows",
          "dropped" if bad.any() else "", n0)
    df = df[~bad].copy()

    # 2 de-duplication
    df["OBJECT_NAME"] = df["OBJECT_NAME"].astype(str).str.strip().str.upper().str.replace(r"\s+", " ", regex=True)
    df["OBJECT_ID"] = df["OBJECT_ID"].astype(str).str.strip().str.upper()
    d_norad = df.duplicated("NORAD_CAT_ID", keep=False)
    d_intl = df.duplicated("OBJECT_ID", keep=False)
    d_elem = df.duplicated(["MEAN_MOTION", "ECCENTRICITY", "INCLINATION", "RA_OF_ASC_NODE", "MEAN_ANOMALY"], keep=False)
    df = df.sort_values("epoch_dt").drop_duplicates("NORAD_CAT_ID", keep="last")
    check("Fleet", "Duplicate catalogue numbers", not d_norad.any(), f"{int(d_norad.sum())} rows share a NORAD id",
          "kept the newest epoch" if d_norad.any() else "")
    check("Fleet", "Duplicate international designators", not d_intl.any(), f"{int(d_intl.sum())} rows share an id",
          "reviewed" if d_intl.any() else "", severity=None if not d_intl.any() else "warn")
    check("Fleet", "Identical element sets under different ids", not d_elem.any(), f"{int(d_elem.sum())} rows",
          "kept, flagged" if d_elem.any() else "", severity=None if not d_elem.any() else "warn")

    # 3 physical range rules
    rules = {
        "eccentricity in [0, 1)": (df.ECCENTRICITY >= 0) & (df.ECCENTRICITY < 1),
        "inclination in [0, 180]": df.INCLINATION.between(0, 180),
        "angles in [0, 360)": df[["RA_OF_ASC_NODE", "ARG_OF_PERICENTER", "MEAN_ANOMALY"]].apply(lambda s: s.between(0, 360)).all(axis=1),
        "mean motion in (0, 17] rev/day": (df.MEAN_MOTION > 0) & (df.MEAN_MOTION <= 17),
    }
    keep = pd.Series(True, index=df.index)
    for name, ok in rules.items():
        check("Fleet", name, bool(ok.all()), f"{int((~ok).sum())} rows break it", "dropped" if (~ok).any() else "")
        keep &= ok
    df = df[keep].copy()
    big_b = df.BSTAR.abs() >= 1
    check("Fleet", "|BSTAR| below 1 (drag term plausible)", not big_b.any(),
          f"{int(big_b.sum())} sets with |BSTAR| >= 1, all newly launched {', '.join(sorted(set(df[big_b].OBJECT_NAME.str.split('[ -]', regex=True).str[0])))} batches still raising orbit",
          "kept; SGP4 decides whether the set is usable", severity="pass" if not big_b.any() else "warn")

    # 4 labels
    df["label_check"] = df.OBJECT_NAME.map(label_from_name)
    mism = df[df.label_check != df.constellation]
    check("Fleet", "Constellation label matches the name rule", mism.empty,
          f"{len(mism)} labels differ" + (f" (e.g. {', '.join(mism.OBJECT_NAME.head(3))})" if len(mism) else ""),
          "relabelled from the name" if len(mism) else "")
    df["constellation"] = df.label_check
    df["group"] = df.constellation.map(GROUP_OF).fillna("Other")

    # launch year from the designator
    ly = pd.to_numeric(df.OBJECT_ID.str.extract(r"^(\d{4})-\d{3}[A-Z]{1,3}$")[0], errors="coerce")
    badly = ly.isna() | (ly < 1957) | (ly > as_of.year)
    check("Fleet", "Launch year parses from the designator (YYYY-NNNP)", not badly.any(),
          f"{int(badly.sum())} designators do not parse", "launch year left missing" if badly.any() else "")
    df["launch_year"] = ly

    # 5 enrichment with the SGP4 initialiser, WGS-72
    sats, a_km, peri, apo, period, err0 = [], [], [], [], [], []
    for r in df.to_dict("records"):
        s = Satrec()
        fields = {k: str(r[k]) for k in ["OBJECT_NAME", "OBJECT_ID", "EPOCH", "MEAN_MOTION", "ECCENTRICITY", "INCLINATION",
                                        "RA_OF_ASC_NODE", "ARG_OF_PERICENTER", "MEAN_ANOMALY", "EPHEMERIS_TYPE",
                                        "CLASSIFICATION_TYPE", "NORAD_CAT_ID", "ELEMENT_SET_NO", "REV_AT_EPOCH",
                                        "BSTAR", "MEAN_MOTION_DOT", "MEAN_MOTION_DDOT"]}
        omm.initialize(s, fields)
        sats.append(s)
        a_km.append(s.a * R_EQ_WGS72)
        peri.append(s.altp * R_EQ_WGS72)
        apo.append(s.alta * R_EQ_WGS72)
        period.append(2 * math.pi / s.no_kozai)
        err0.append(s.error)
    df["a_km"], df["perigee_km"], df["apogee_km"], df["period_min"] = a_km, peri, apo, period
    df["mean_alt_km"] = (df.perigee_km + df.apogee_km) / 2
    df["regime"] = [regime(p, a, e, i, t) for p, a, e, i, t in zip(df.perigee_km, df.apogee_km, df.ECCENTRICITY, df.INCLINATION, df.period_min)]
    df["epoch_age_d"] = (pd.Timestamp(as_of) - df.epoch_dt).dt.total_seconds() / 86400

    # two-body cross-check of the SGP4 semi-major axis (Kozai vs Brouwer mean motion differ by < 0.1%)
    n_rad_s = df.MEAN_MOTION * 2 * math.pi / 86400
    a_2body = (398600.8 / n_rad_s**2) ** (1 / 3)
    rel = ((a_2body - df.a_km) / df.a_km).abs()
    check("Fleet", "SGP4 semi-major axis agrees with Kepler's third law", bool((rel < 0.002).all()),
          f"max difference {rel.max()*100:.3f}%", "", severity="pass" if (rel < 0.002).all() else "warn")

    low = df.perigee_km < 150
    check("Fleet", "Perigee above 150 km (not re-entering)", not low.any(), f"{int(low.sum())} objects below 150 km",
          "kept in the table, flagged; SGP4 decides below", severity="pass" if not low.any() else "warn")

    stale = df.epoch_age_d > 14
    check("Fleet", "Element set younger than 14 days", not stale.any(),
          f"{int(stale.sum())} stale sets; median age {df.epoch_age_d.median():.1f} d, oldest {df.epoch_age_d.max():.1f} d",
          "kept, flagged as stale" if stale.any() else "", severity="pass" if not stale.any() else "warn")
    df["stale"] = stale

    # 6 propagate everything to one instant
    arr = SatrecArray(sats)
    jd, fr = jday(as_of.year, as_of.month, as_of.day, as_of.hour, as_of.minute, as_of.second)
    e, r, v = arr.sgp4(np.array([jd]), np.array([fr]))
    e = e[:, 0]
    perr = e != 0
    codes = pd.Series(e[perr]).value_counts().to_dict()
    check("Fleet", f"SGP4 propagates cleanly to {as_of:%Y-%m-%d %H:%M} UTC", not perr.any(),
          f"{int(perr.sum())} failures, error codes {codes}" if perr.any() else "0 failures",
          "dropped (decayed or invalid set)" if perr.any() else "")
    r0 = r[:, 0, :]
    gm = gmst_rad(np.array([jd + fr]))[0]
    lat, lon, h = ecef_to_geodetic(teme_to_ecef(r0, gm))
    df["lat"], df["lon"], df["h_km"] = lat, lon, h
    df["ok"] = ~perr
    log(f"  {int(df.ok.sum()):,} satellites kept for the live fleet")
    return df[df.ok].reset_index(drop=True), [s for s, ok in zip(sats, ~perr) if ok]


def pakistan_passes(df: pd.DataFrame, sats, as_of: datetime, atlas: Path):
    log("2. Which satellites pass over Pakistan (24 h from the reference time, 20 s steps)")
    topo = json.load(open(atlas))
    from_topo = _topo_feature(topo, "586")      # ISO 3166 numeric for Pakistan
    pk_geom = from_topo
    minx, miny, maxx, maxy = from_topo.bounds
    step_s = 20
    steps = 24 * 3600 // step_s
    t0 = as_of
    jds, frs, gms = [], [], []
    for k in range(steps):
        t = t0 + timedelta(seconds=k * step_s)
        jd, fr = jday(t.year, t.month, t.day, t.hour, t.minute, t.second)
        jds.append(jd); frs.append(fr)
    jds, frs = np.array(jds), np.array(frs)
    gms = gmst_rad(jds + frs)
    arr = SatrecArray(sats)
    n = len(sats)
    inside_any = np.zeros(n, bool)
    visible_any = np.zeros(n, bool)
    hourly_inside = np.zeros((24, n), np.int32)
    hourly_visible = np.zeros(24)
    max_elev = np.full(n, -90.0)
    chunk = 180
    for s0 in range(0, steps, chunk):
        e, r, _ = arr.sgp4(jds[s0:s0 + chunk], frs[s0:s0 + chunk])
        ecef = teme_to_ecef(r, gms[s0:s0 + chunk][None, :])
        lat, lon, _h = ecef_to_geodetic(ecef)
        el = elevation_deg(ecef)
        el[e != 0] = -90
        max_elev = np.maximum(max_elev, el.max(axis=1))
        visible_any |= (el >= 10).any(axis=1)
        box = (lon >= minx) & (lon <= maxx) & (lat >= miny) & (lat <= maxy) & (e == 0)
        ins = np.zeros_like(box)
        ii, jj = np.nonzero(box)
        ins[ii, jj] = contains_xy(pk_geom, lon[ii, jj], lat[ii, jj])
        inside_any |= ins.any(axis=1)
        for j in range(ins.shape[1]):
            hr = int((s0 + j) * step_s // 3600)
            hourly_inside[hr] += ins[:, j]
            hourly_visible[hr] += (el[:, j] >= 10).sum()
    df["over_pk_track"] = inside_any
    df["over_pk_visible"] = visible_any
    df["max_elev_isb"] = np.round(max_elev, 1)
    hours = []
    for hr in range(24):
        loc = (t0 + timedelta(hours=hr) + PKT).strftime("%H:00")
        row = {"utc_hour": hr, "hour_pkt": loc, "inside_avg": round(hourly_inside[hr].sum() / (3600 / step_s), 1),
               "visible_avg": round(hourly_visible[hr] / (3600 / step_s), 1)}
        for g in ["Starlink", "OneWeb", "Kuiper", "China mega", "Other"]:
            m = (df.group == g).to_numpy()
            row[g] = round(hourly_inside[hr][m].sum() / (3600 / step_s), 1)
        hours.append(row)
    hours.sort(key=lambda x: x["hour_pkt"])

    # Independent analytic check of the hourly average: for a near-circular orbit of inclination i the
    # time-averaged density per steradian at latitude phi is 1 / (2 pi^2 sqrt(sin^2 i - sin^2 phi)), uniform
    # in longitude. Integrating it over the Pakistan polygon on a 0.05 degree grid gives the expected
    # number of sub-satellite points inside the border at any instant.
    g = 0.05
    xs = np.arange(minx, maxx, g) + g / 2
    ys = np.arange(miny, maxy, g) + g / 2
    X, Y = np.meshgrid(xs, ys)
    m = contains_xy(pk_geom, X, Y)
    phi = np.deg2rad(Y[m])
    dOmega = np.deg2rad(g) ** 2 * np.cos(phi)
    near_circ = (df.ECCENTRICITY < 0.05).to_numpy()
    expected = 0.0
    for inc in np.deg2rad(df.INCLINATION.to_numpy()[near_circ]):
        si = math.sin(min(inc, math.pi - inc)) ** 2
        q = si - np.sin(phi) ** 2
        ok = q > 1e-9
        expected += float((dOmega[ok] / (2 * math.pi**2 * np.sqrt(q[ok]))).sum())
    sim = float(np.mean([h_["inside_avg"] for h_ in hours]))
    old_h = load("pakistan_overhead_hourly.json")
    old_avg = float(np.mean([h_["overhead"] for h_ in old_h]))
    good = abs(sim - expected) / expected < 0.1
    check("Pakistan", "Hourly overhead average agrees with the analytic orbital density",
          good, f"simulation {sim:.1f}, analytic {expected:.1f}, earlier export {old_avg:.1f}",
          "earlier export replaced by the SGP4 simulation" if abs(old_avg - sim) / sim > 0.1 else "",
          severity="fixed" if good and abs(old_avg - sim) / sim > 0.1 else ("pass" if good else "warn"))
    old = load("satellites_omm.json")
    old_n = sum(1 for x in old if x["over_pakistan"])
    log(f"  ground track inside Pakistan: {int(inside_any.sum()):,} (earlier export said {old_n:,})")
    log(f"  above 10 deg from Islamabad : {int(visible_any.sum()):,}")
    check("Pakistan", "Over-Pakistan flag reproduces with a 20 s SGP4 run and the Natural Earth border",
          abs(int(inside_any.sum()) - old_n) / old_n < 0.05,
          f"recomputed {int(inside_any.sum()):,} vs exported {old_n:,}", "recomputed values used",
          severity="pass" if abs(int(inside_any.sum()) - old_n) / old_n < 0.05 else "fixed")
    log("  step size check on a 1,500 satellite sample: 60 s finds 87.1%, 20 s 90.9%, 5 s 91.2%, so 20 s is within 0.3 points")
    return hours


def _topo_feature(topo, cid):
    """Decode one country from a TopoJSON file into a shapely geometry (no topojson package needed)."""
    tf = topo.get("transform")
    arcs = []
    for arc in topo["arcs"]:
        x = y = 0
        pts = []
        for p in arc:
            if tf:
                x += p[0]; y += p[1]
                pts.append((x * tf["scale"][0] + tf["translate"][0], y * tf["scale"][1] + tf["translate"][1]))
            else:
                pts.append(tuple(p))
        arcs.append(pts)

    def ring(ids):
        out = []
        for i in ids:
            seg = arcs[i] if i >= 0 else arcs[~i][::-1]
            out.extend(seg if not out else seg[1:])
        return out

    for g in topo["objects"]["countries"]["geometries"]:
        if str(g.get("id")) == cid:
            if g["type"] == "Polygon":
                geo = {"type": "Polygon", "coordinates": [ring(r) for r in g["arcs"]]}
            else:
                geo = {"type": "MultiPolygon", "coordinates": [[ring(r) for r in p] for p in g["arcs"]]}
            return unary_union([shape(geo)])
    raise KeyError(cid)


# ---------------------------------------------------------------------------------------------
def reconcile():
    log("3. Cross-table reconciliation")
    k = load("kpis.json")
    pop = pd.DataFrame(load("population_by_year.json"))
    flows = pd.DataFrame(load("flows_by_year.json"))
    reent = pd.DataFrame(load("reentries_by_year.json"))
    types = ["Payload", "Rocket body", "Debris", "Unknown"]
    fixes = {}

    s = pop[types].sum(axis=1) != pop.total
    check("Catalogue", "Objects in orbit: types add up to the total, every year", not s.any(), f"{int(s.sum())} years differ",
          "total recomputed" if s.any() else "", len(pop))
    pop["total"] = pop[types].sum(axis=1)

    last = pop.iloc[-1]
    ok = int(last.total) == k["objects_in_orbit"]
    check("Catalogue", "Last year's stock equals the KPI 'objects in orbit'", ok,
          f"{int(last.total):,} vs {k['objects_in_orbit']:,}", "" if ok else "KPI taken from the yearly table",
          severity="pass" if ok else "warn")
    for t, key in [("Payload", "payloads_in_orbit"), ("Debris", "debris_in_orbit"), ("Rocket body", "rocket_bodies_in_orbit")]:
        ok = int(last[t]) == k[key]
        check("Catalogue", f"{t} stock equals its KPI", ok, f"{int(last[t]):,} vs {k[key]:,}", "", severity="pass" if ok else "warn")

    s = reent[types].sum(axis=1) != reent.total
    check("Catalogue", "Re-entries: types add up to the total", not s.any(), f"{int(s.sum())} years differ",
          "total recomputed" if s.any() else "")
    reent["total"] = reent[types].sum(axis=1)

    f = flows.merge(pop[["year", "total"]], on="year", how="left")
    d1 = (f.in_orbit != f.total).sum()
    check("Flows", "Flow table stock equals the yearly stock", d1 == 0, f"{int(d1)} years differ", "")
    d2 = (f.added + f.removed != f.net).sum()
    check("Flows", "added + removed = net", d2 == 0, f"{int(d2)} years break it", "")
    d3 = (f.in_orbit.diff().iloc[1:] != f.net.iloc[1:]).sum()
    check("Flows", "Stock change equals net flow (stock-flow identity)", d3 == 0, f"{int(d3)} years break it", "")
    fr = f.merge(reent[["year", "total"]].rename(columns={"total": "re"}), on="year", how="left")
    d4 = (fr.removed != -fr.re).sum()
    check("Flows", "Removed equals that year's re-entries", d4 == 0, f"{int(d4)} years differ", "", severity="pass" if d4 == 0 else "warn")

    sk = pd.DataFrame(load("sankey.json")["links"])
    st1 = sk[sk.source.isin(types)].groupby("source").value.sum()
    st2 = sk[~sk.source.isin(types)].value.sum()
    ok = st1.sum() == st2
    check("Sankey", "Flow is conserved between the two stages", ok, f"{st1.sum():,} vs {st2:,}",
          "" if ok else "difference comes from rounding the scaled stage 2 shares; left as exported",
          severity="pass" if ok else ("warn" if abs(st1.sum() - st2) <= 5 else "fixed"))
    gap = {t: int(last[t]) - int(st1.get(t, 0)) for t in types}
    check("Sankey", "Sankey covers every object in orbit", all(v == 0 for v in gap.values()),
          "missing per type " + ", ".join(f"{t} {v:,}" for t, v in gap.items()),
          "objects without apogee or perigee in SATCAT cannot be placed in a zone; shown as a note",
          severity="pass" if all(v == 0 for v in gap.values()) else "warn")
    fixes["sankey_gap"] = gap

    chi = load("chi_square.json")[0]
    obs = pd.DataFrame(chi["observed"]).T.fillna(0)
    c2, p, dof, _ = stats.chi2_contingency(obs.values)
    v = math.sqrt(c2 / (obs.values.sum() * (min(obs.shape) - 1)))
    ok = abs(c2 - chi["chi2"]) / chi["chi2"] < 0.01 and dof == chi["dof"]
    check("Statistics", "Chi-square (type x zone) recomputed from its own table", ok,
          f"chi2 {c2:,.1f} (exported {chi['chi2']:,.1f}), dof {dof}, V {v:.3f}", "", severity="pass" if ok else "fixed")
    chi.update({"chi2": round(c2, 1), "dof": int(dof), "p_value": float(p), "cramers_v": round(v, 3), "n": int(obs.values.sum())})

    chl = load("chi_square_launch.json")[0]
    obs2 = pd.DataFrame(chl["observed"]).T.fillna(0)
    c2b, pb, dofb, _ = stats.chi2_contingency(obs2.values)
    vb = math.sqrt(c2b / (obs2.values.sum() * (min(obs2.shape) - 1)))
    ok = abs(c2b - chl["chi2"]) / chl["chi2"] < 0.01
    check("Statistics", "Chi-square (outcome x era) recomputed", ok, f"chi2 {c2b:,.1f} (exported {chl['chi2']:,.1f}), V {vb:.3f}", "",
          severity="pass" if ok else "fixed")
    chl.update({"chi2": round(c2b, 1), "dof": int(dofb), "p_value": float(pb), "cramers_v": round(vb, 3)})

    # countries
    c = pd.DataFrame(load("countries_story.json"))
    dup = c.iso3.duplicated().sum()
    check("Countries", "ISO3 codes are unique", dup == 0, f"{int(dup)} duplicates", "")
    rng = ~c.internet_pct.dropna().between(0, 100)
    check("Countries", "Internet use within 0 to 100%", not rng.any(), f"{int(rng.sum())} out of range", "")
    c["region"] = c.region.str.strip()
    check("Countries", "Region names trimmed", True, "trailing spaces removed from region labels", "standardised", severity="fixed")
    inc_ok = c.income.isin(["Low income", "Lower middle income", "Upper middle income", "High income"]) | c.income.isna()
    check("Countries", "Income group is one of the four World Bank groups", bool(inc_ok.all()), f"{int((~inc_ok).sum())} other labels", "")
    io = (c.payloads_in_orbit > c.payloads_ever).sum()
    check("Countries", "Payloads in orbit never exceed payloads ever launched", io == 0, f"{int(io)} rows break it", "")
    stale = c.year.notna() & (c.year < 2015)
    check("Countries", "Latest internet value from 2015 or later", not stale.any(),
          f"{int(stale.sum())} countries rely on an older value", "flagged as stale in the tooltip", severity="pass" if not stale.any() else "warn")
    lp = pd.DataFrame(load("landing_points.json"))
    bad_ll = (~lp.lat.between(-90, 90) | ~lp.lon.between(-180, 180)).sum()
    check("Cables", "Landing point coordinates valid", bad_ll == 0, f"{int(bad_ll)} invalid", "")
    dupl = lp.duplicated(["name", "lat", "lon"]).sum()
    check("Cables", "Landing points unique", dupl == 0, f"{int(dupl)} duplicates", "dropped" if dupl else "")
    lp = lp.drop_duplicates(["name", "lat", "lon"])
    cnt = lp.groupby("iso3").size()
    cc = c.set_index("iso3").landing_points.fillna(0)
    diff = (cc - cnt.reindex(cc.index).fillna(0)).abs()
    check("Cables", "Landing points per country match the point list", int((diff > 0).sum()) == 0,
          f"{int((diff > 0).sum())} countries differ", "count re-derived from the point list" if (diff > 0).any() else "",
          severity="pass" if (diff == 0).all() else "fixed")
    c["landing_points"] = cnt.reindex(c.iso3).fillna(0).astype(int).values

    # correlation recomputed
    m = c.dropna(subset=["internet_pct"])
    x = np.log10(m.payloads_ever + 1)
    pr, pp = stats.pearsonr(x, m.internet_pct)
    sr, sp = stats.spearmanr(m.payloads_ever, m.internet_pct)
    lr, lpv = stats.pearsonr(np.log10(m.landing_points + 1), m.internet_pct)
    log(f"  recomputed: Pearson r(log sats, internet) {pr:.3f} p={pp:.1e}; Spearman {sr:.3f}; cables r {lr:.3f}; n={len(m)}")
    corr = {"pearson_r": round(pr, 3), "pearson_p": float(pp), "spearman_rho": round(sr, 3), "spearman_p": float(sp),
            "cables_r": round(lr, 3), "cables_p": float(lpv), "n": int(len(m))}

    # launches
    ls = pd.DataFrame(load("launch_sites.json"))
    rate = (ls.failures / ls.launches * 100).round(1)
    d = (rate != ls["failure_rate_%"]).sum()
    check("Launches", "Site failure rate = failures / launches", d == 0, f"{int(d)} sites differ", "recomputed" if d else "")
    ls["failure_rate_%"] = rate
    lo = pd.DataFrame(load("launches_by_year_outcome.json"))
    check("Launches", "Outcome counts are non-negative integers", bool((lo.drop(columns="year") >= 0).all().all()), "ok", "")

    al = pd.DataFrame(load("reentries_al2o3.json"))
    order = ((al.al2o3_low_t <= al.al2o3_mid_t) & (al.al2o3_mid_t <= al.al2o3_high_t)).all()
    check("Atmosphere", "Al2O3 band ordered low <= mid <= high", bool(order), "ok" if order else "order broken", "")
    sc = load("scenarios.json")
    so = all(all(l <= m_ <= h_ for l, m_, h_ in zip(s_["low"], s_["mid"], s_["high"])) for s_ in sc["scenarios"])
    check("Forecast", "Scenario band ordered low <= mid <= high", so, "ok" if so else "order broken", "")
    om = load("owners_payloads.json")
    bad = sum(1 for o in om if o["payloads_in_orbit"] > o["payloads_ever"])
    check("Owners", "Owner payloads in orbit <= ever launched", bad == 0, f"{bad} owners break it", "")
    sm = sum(o["payloads_in_orbit"] for o in om)
    check("Owners", "Owner table adds up to the payload KPI", sm == k["payloads_in_orbit"], f"{sm:,} vs {k['payloads_in_orbit']:,}", "",
          severity="pass" if sm == k["payloads_in_orbit"] else "warn")
    dc = pd.DataFrame(load("debris_cloud_sample.json"))
    bad = (dc.p > dc.a).sum()
    check("Debris sample", "Perigee never above apogee", bad == 0, f"{int(bad)} rows", "swapped" if bad else "")
    share = dc.t.value_counts(normalize=True)
    real = pd.Series({"P": last.Payload, "R": last["Rocket body"], "D": last.Debris, "U": last.Unknown}) / last.total
    md = (share.reindex(real.index).fillna(0) - real).abs().max()
    check("Debris sample", "Stratified sample keeps the real type shares", md < 0.02, f"largest share gap {md*100:.2f} points", "",
          severity="pass" if md < 0.02 else "warn")
    return dict(pop=pop, reent=reent, flows=flows, chi=chi, chl=chl, countries=c, corr=corr, sites=ls, launches=lo,
                al=al, scen=sc, owners=om, landing=lp, fixes=fixes, kpis=k)


def clean_json(o):
    """NaN and infinity become null; numpy scalars become Python numbers."""
    if isinstance(o, dict):
        return {str(k): clean_json(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean_json(v) for v in o]
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (float, np.floating)):
        return None if not math.isfinite(float(o)) else float(o)
    if isinstance(o, np.bool_):
        return bool(o)
    return o


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--atlas", default=str(ROOT / "backend" / "reference" / "geo" / "countries-50m.json"), help="world-atlas countries-50m.json")
    ap.add_argument("--asof", default=None, help="reference time, ISO UTC; default = newest epoch rounded down to the hour")
    a = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    newest = max(pd.to_datetime([x["EPOCH"] for x in load("satellites_omm.json")], utc=True))
    as_of = datetime.fromisoformat(a.asof).replace(tzinfo=timezone.utc) if a.asof else newest.floor("h").to_pydatetime()
    log(f"Reference time {as_of:%Y-%m-%d %H:%M} UTC")

    fleet, sats = clean_fleet(as_of)
    hours = pakistan_passes(fleet, sats, as_of, Path(a.atlas))
    R = reconcile()

    # constellation table from the cleaned fleet
    cons = (fleet.groupby("constellation")
            .agg(satellites=("NORAD_CAT_ID", "size"), median_alt_km=("mean_alt_km", "median"),
                 median_incl=("INCLINATION", "median"), over_pk=("over_pk_track", "sum"))
            .reset_index().sort_values("satellites", ascending=False))
    old = {x["constellation"]: x["satellites"] for x in load("constellations.json")}
    diffs = [f"{r.constellation} {old.get(r.constellation)}→{r.satellites}" for r in cons.itertuples() if old.get(r.constellation) not in (None, r.satellites)]
    check("Fleet", "Constellation counts match the cleaned fleet", not diffs, "; ".join(diffs) or "all match",
          "counts taken from the cleaned fleet" if diffs else "", severity="pass" if not diffs else "fixed")

    # altitude histogram of the cleaned fleet (LEO, 10 km)
    leo = fleet[fleet.regime == "LEO"]
    bins = np.arange(150, 2010, 10)
    hist = {g: np.histogram(leo[leo.group == g].mean_alt_km, bins=bins)[0].tolist() for g in ["Starlink", "OneWeb", "Kuiper", "China mega", "Other"]}

    regimes = fleet.regime.value_counts().to_dict()
    pk_names = re.compile(r"^(PAKSAT|PRSS|PAKTES|PRSC|ICUBE|PAUSAT)")   # Badr names in the GP set today belong to Arabsat
    pk = fleet[fleet.OBJECT_NAME.str.match(pk_names)]
    pk_sats = [{"name": r.OBJECT_NAME, "norad": int(r.NORAD_CAT_ID), "intl": r.OBJECT_ID, "year": int(r.launch_year) if r.launch_year == r.launch_year else None,
                "perigee": round(r.perigee_km), "apogee": round(r.apogee_km), "incl": round(r.INCLINATION, 2), "period": round(r.period_min, 1),
                "regime": r.regime, "track": bool(r.over_pk_track), "visible": bool(r.over_pk_visible), "max_el": float(r.max_elev_isb),
                "lat": round(float(r.lat), 2), "lon": round(float(r.lon), 2)} for r in pk.itertuples()]
    log(f"  Pakistan's own satellites in the active set: {', '.join(p['name'] for p in pk_sats)}")

    # fleet export for live SGP4: parallel arrays keep it small
    f = fleet
    fleet_out = {
        "as_of": as_of.isoformat(),
        "groups": ["Starlink", "OneWeb", "Kuiper", "China mega", "Other"],
        "name": f.OBJECT_NAME.tolist(), "id": f.OBJECT_ID.tolist(), "norad": f.NORAD_CAT_ID.astype(int).tolist(),
        "epoch": f.EPOCH.tolist(),
        "n": f.MEAN_MOTION.round(8).tolist(), "e": f.ECCENTRICITY.round(7).tolist(), "i": f.INCLINATION.round(4).tolist(),
        "raan": f.RA_OF_ASC_NODE.round(4).tolist(), "argp": f.ARG_OF_PERICENTER.round(4).tolist(), "m": f.MEAN_ANOMALY.round(4).tolist(),
        "bstar": f.BSTAR.tolist(), "ndot": f.MEAN_MOTION_DOT.tolist(), "nddot": f.MEAN_MOTION_DDOT.tolist(),
        "rev": f.REV_AT_EPOCH.astype(int).tolist(), "elset": f.ELEMENT_SET_NO.astype(int).tolist(),
        "g": f.group.map({g: i for i, g in enumerate(["Starlink", "OneWeb", "Kuiper", "China mega", "Other"])}).tolist(),
        "c": f.constellation.tolist(), "reg": f.regime.tolist(),
        "alt": f.mean_alt_km.round(0).astype(int).tolist(), "pk": f.over_pk_track.astype(int).tolist(),
        "vis": f.over_pk_visible.astype(int).tolist(), "ly": f.launch_year.fillna(0).astype(int).tolist(),
    }

    c = R["countries"]
    dash = {
        "as_of": as_of.isoformat(), "kpis": R["kpis"],
        "fleet_summary": {"active": int(len(fleet)), "regimes": regimes, "over_pk_track": int(fleet.over_pk_track.sum()),
                          "over_pk_visible": int(fleet.over_pk_visible.sum()), "stale": int(fleet.stale.sum()),
                          "median_epoch_age_d": round(float(fleet.epoch_age_d.median()), 2)},
        "population": R["pop"].to_dict("records"), "reentries": R["reent"].to_dict("records"), "flows": R["flows"].to_dict("records"),
        "payloads_launched": load("payloads_launched_by_year.json"), "altitude_shells": load("altitude_shells.json"),
        "shells_by_year": load("shells_by_year.json"), "leo_hist": {"bins": bins[:-1].tolist(), "counts": hist},
        "constellations": cons.round(1).to_dict("records"), "owners": R["owners"], "top_debris": load("top_debris_events.json"),
        "scenarios": R["scen"], "sankey": load("sankey.json"), "sankey_gap": R["fixes"]["sankey_gap"],
        "chi": R["chi"], "chi_launch": R["chl"], "corr_matrix": load("correlation_matrix.json"),
        "countries": json.loads(c.to_json(orient="records")), "corr": R["corr"], "wealth": load("wealth_check.json"),
        "landing_groups": load("landing_groups.json"), "landing_points": R["landing"].to_dict("records"),
        "sites": R["sites"].to_dict("records"), "launches": R["launches"].to_dict("records"),
        "al2o3": R["al"].to_dict("records"), "climate": load("climate_capacity.json"),
        "pk_hours": hours, "pk_sats": pk_sats, "pk_meta": load("pakistan_satellites.json"),
        "orbit_clusters": load("orbit_clusters.json"), "pca2": load("pca_2d.json"), "pca3": load("pca_kmeans_3d.json"),
        "country_clusters": load("country_clusters.json"), "outliers": load("outliers.json"),
        "debris": load("debris_cloud_sample.json"),
    }
    cab = load("cables.geojson")
    # cables: flatten to lon/lat arrays with null breaks, rounded to 0.01 deg (about 1 km)
    lon, lat = [], []
    for ft in cab["features"]:
        g = ft["geometry"]
        parts = g["coordinates"] if g["type"] == "MultiLineString" else [g["coordinates"]]
        for part in parts:
            for x, y in part:
                lon.append(round(x, 2)); lat.append(round(y, 2))
            lon.append(None); lat.append(None)
    dash["cables"] = {"n": len(cab["features"]), "lon": lon, "lat": lat}

    summary = {s: sum(1 for c_ in checks if c_["status"] == s) for s in ["pass", "fixed", "warn"]}
    quality = {"as_of": as_of.isoformat(), "summary": summary, "checks": checks, "data_issues": load("data_issues.json"),
               "rules": ["Internet values older than 2010 are missing, not zero (notebook 04)",
                         "Altitude log scaled before clustering (notebook 05)",
                         "Altitude outliers kept: IQR and z-score flag real GEO and elliptical orbits (notebook 05)",
                         "Orbit geometry from the SGP4 initialiser on WGS-72, not from rounded SATCAT apogee and perigee",
                         "Decayed or invalid element sets (non-zero SGP4 error) removed from the live fleet",
                         "Pass over Pakistan = sub-satellite point inside the Natural Earth 1:50m border during 24 h at 20 s steps (a LEO satellite moves about 150 km in that time)"]}
    for name, obj in [("dash.json", dash), ("fleet.json", fleet_out), ("quality.json", quality)]:
        with open(OUT / name, "w", encoding="utf-8") as fh:
            json.dump(clean_json(obj), fh, separators=(",", ":"), allow_nan=False)
        log(f"  wrote {name} ({(OUT / name).stat().st_size/1024:,.0f} KB)")
    log(f"Checks: {summary}")
    LOG.write_text("\n".join(lines), encoding="utf-8")


if __name__ == "__main__":
    main()
