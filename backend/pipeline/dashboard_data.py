"""
dashboard_data.py · stage 2b. Gathers every number the six screen dashboard draws into one table file,
backend/data/processed/dashboard.json.

Inputs
  backend/data/processed/dash.json, geo.json, fleet.json   from clean_validate.py and basemap.py
  backend/data/team/*.json                                  results from the team branch: satellite purpose,
                                                            constellations, Pakistan overhead and the Holt forecast
  backend/reference/pakistan_satellites.csv                 Pakistan's satellites, checked by hand

It also runs SGP4 for the four navigation systems to count how many satellites are above
10 degrees over Islamabad, every 5 minutes for 24 hours.

Run from the repo root:   python -m backend.pipeline.dashboard_data
"""
from __future__ import annotations

import json
import math
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np
from sgp4 import omm
from sgp4.api import Satrec, SatrecArray, jday

BACKEND = Path(__file__).resolve().parents[1]
TEAM = BACKEND / "data" / "team"
PROC = BACKEND / "data" / "processed"
OUT = PROC

fig = lambda name: json.loads((TEAM / f"{name}.json").read_text(encoding="utf-8"))
dash = json.loads((PROC / "dash.json").read_text(encoding="utf-8"))
fleet = json.loads((PROC / "fleet.json").read_text(encoding="utf-8"))
geo = json.loads((PROC / "geo.json").read_text(encoding="utf-8"))
pk_table = json.loads((TEAM / "pakistan_live.json").read_text(encoding="utf-8"))
ref_csv = (BACKEND / "reference" / "pakistan_satellites.csv").read_text(encoding="utf-8").splitlines()

# ---------------------------------------------------------------- purpose (from the review branch pipeline)
p = fig("con_purpose")["data"][0]
purpose = dict(zip(p["y"], p["x"]))
c = fig("con_constellations")["data"][0]
constellations = dict(zip(c["y"], c["x"]))

# ---------------------------------------------------------------- working satellites by launch year and group
ly = np.array(fleet["ly"])
g = np.array(fleet["g"])
years = list(range(1990, 2027))
by_year = {grp: [int(((ly == y) & (g == i)).sum()) for y in years] for i, grp in enumerate(fleet["groups"])}
before = {grp: int(((ly < 1990) & (ly > 0) & (g == i)).sum()) for i, grp in enumerate(fleet["groups"])}

# ---------------------------------------------------------------- navigation satellites visible from Islamabad
NAV = {"GPS": r"^(NAVSTAR|GPS)", "BeiDou": r"^BEIDOU", "Galileo": r"GALILEO", "GLONASS": r"\[GLONASS"}
KEYS = ["OBJECT_NAME", "OBJECT_ID", "EPOCH", "MEAN_MOTION", "ECCENTRICITY", "INCLINATION", "RA_OF_ASC_NODE",
        "ARG_OF_PERICENTER", "MEAN_ANOMALY", "EPHEMERIS_TYPE", "CLASSIFICATION_TYPE", "NORAD_CAT_ID", "ELEMENT_SET_NO",
        "REV_AT_EPOCH", "BSTAR", "MEAN_MOTION_DOT", "MEAN_MOTION_DDOT"]


def satrec(i: int) -> Satrec:
    vals = [fleet["name"][i], fleet["id"][i], fleet["epoch"][i], fleet["n"][i], fleet["e"][i], fleet["i"][i], fleet["raan"][i],
            fleet["argp"][i], fleet["m"][i], 0, "U", fleet["norad"][i], fleet["elset"][i], fleet["rev"][i], fleet["bstar"][i],
            fleet["ndot"][i], fleet["nddot"][i]]
    s = Satrec()
    omm.initialize(s, {k: str(v) for k, v in zip(KEYS, vals)})
    return s


def gmst(jd):
    t = (jd - 2451545.0) / 36525.0
    gs = -6.2e-6 * t**3 + 0.093104 * t**2 + (876600.0 * 3600 + 8640184.812866) * t + 67310.54841
    return np.mod(np.deg2rad(gs / 240.0), 2 * np.pi)


lat0, lon0, h0 = math.radians(33.6844), math.radians(73.0479), 0.54
a, f_ = 6378.137, 1 / 298.257223563
e2 = f_ * (2 - f_)
N = a / math.sqrt(1 - e2 * math.sin(lat0) ** 2)
site = np.array([(N + h0) * math.cos(lat0) * math.cos(lon0), (N + h0) * math.cos(lat0) * math.sin(lon0), (N * (1 - e2) + h0) * math.sin(lat0)])
up = np.array([math.cos(lat0) * math.cos(lon0), math.cos(lat0) * math.sin(lon0), math.sin(lat0)])
t0 = datetime.fromisoformat(fleet["as_of"]).astimezone(timezone.utc)
steps = [t0 + timedelta(minutes=5 * k) for k in range(288)]
jd = np.array([jday(t.year, t.month, t.day, t.hour, t.minute, t.second)[0] for t in steps])
fr = np.array([jday(t.year, t.month, t.day, t.hour, t.minute, t.second)[1] for t in steps])
gm = gmst(jd + fr)
nav = {}
for system, pat in NAV.items():
    idx = [i for i, n in enumerate(fleet["name"]) if re.search(pat, n)]
    e, r, _ = SatrecArray([satrec(i) for i in idx]).sgp4(jd, fr)
    c_, s_ = np.cos(gm), np.sin(gm)
    x = c_[None, :] * r[..., 0] + s_[None, :] * r[..., 1]
    y = -s_[None, :] * r[..., 0] + c_[None, :] * r[..., 1]
    d = np.stack([x, y, r[..., 2]], -1) - site
    el = np.degrees(np.arcsin((d @ up) / np.linalg.norm(d, axis=-1)))
    el[e != 0] = -90
    vis = (el >= 10).sum(axis=0)
    nav[system] = {"total": len(idx), "avg": round(float(vis.mean()), 1), "min": int(vis.min()), "max": int(vis.max())}
print("navigation visible from Islamabad (avg over 24 h, 5 min steps, >= 10 deg):", nav)

# ---------------------------------------------------------------- Pakistan fleet (reference table)
import csv
ref = list(csv.DictReader(ref_csv))

# ---------------------------------------------------------------- overhead by constellation (review branch donut)
pd_ = fig("pk_overhead_donut")["data"][0]
overhead = dict(zip(pd_["labels"], pd_["values"]))

# ---------------------------------------------------------------- forecast (review branch: Holt linear trend + 95% interval)
fc = fig("fut_forecast")["data"]
holt = next(t for t in fc if "Holt" in (t.get("name") or ""))
band = next(t for t in fc if "interval" in (t.get("name") or ""))
hist = next(t for t in fc if (t.get("name") or "").startswith("Observed"))
forecast = {"name": holt["name"], "x": holt["x"], "y": [round(v) for v in holt["y"]],
            "band_x": band["x"], "band_y": [round(v) for v in band["y"]],
            "obs_x": hist["x"], "obs_y": hist["y"]}
print("forecast trace names:", [t.get("name") for t in fc])

# ---------------------------------------------------------------- everything else from the processed tables
countries = [{k: r[k] for k in ("iso3", "country", "internet_pct", "landing_points", "payloads_ever", "income", "year")} for r in dash["countries"]]
data = {
    "as_of": dash["as_of"],
    "kpis": dash["kpis"],
    "fleet_summary": dash["fleet_summary"],
    "purpose": purpose,
    "constellations": constellations,
    "working_by_year": {"years": years, "before": before, "groups": by_year},
    "population": dash["population"],
    "flows": dash["flows"],
    "reentries": dash["reentries"],
    "al2o3": dash["al2o3"],
    "shells_by_year": dash["shells_by_year"],
    "top_debris": dash["top_debris"],
    "debris": dash["debris"],
    "countries": countries,
    "landing_groups": [{"group": g_["group"], "median": g_["median"], "points": g_["points"]} for g_ in dash["landing_groups"]],
    "landing_points": [{"lon": p_["lon"], "lat": p_["lat"], "name": p_["name"]} for p_ in dash["landing_points"]],
    "cables": dash["cables"],
    "corr": dash["corr"],
    "climate": dash["climate"],
    "pk_ref": ref,
    "pk_table": pk_table,
    "pk_overhead": overhead,
    "nav": nav,
    "forecast": forecast,
    "scenarios": dash["scenarios"],
    "geo": geo,
}
# ---------------------------------------------------------------- Pakistan's cables
EXPORTS = BACKEND.parent / "data" / "exports"
landings = [p for p in json.loads((EXPORTS / "landing_points.json").read_text(encoding="utf-8")) if p["iso3"] == "PAK"]
pk_cables = {"landings": [{"name": p["name"].split(",")[0], "lon": p["lon"], "lat": p["lat"]} for p in landings], "names": [], "lon": [], "lat": []}
for feat in json.loads((EXPORTS / "cables.geojson").read_text(encoding="utf-8"))["features"]:
    geom = feat["geometry"]
    parts = geom["coordinates"] if geom["type"] == "MultiLineString" else [geom["coordinates"]]
    near = min(math.hypot(x - p["lon"], y - p["lat"]) for p in landings for part in parts for x, y in part)
    if near < 0.5:
        pk_cables["names"].append(feat["properties"]["name"])
        for part in parts:
            pk_cables["lon"] += [round(x, 3) for x, _ in part] + [None]
            pk_cables["lat"] += [round(y, 3) for _, y in part] + [None]
pk_cables["names"].sort(key=str.lower)
data["pk_cables"] = pk_cables

# ---------------------------------------------------------------- purpose of every working satellite
# CelesTrak's active list has no purpose field, so purpose comes from the satellite's name with these rules,
# checked in order (the same rules as the team branch). Anything not matched stays "Other or unknown".
PURPOSES = ["Communications", "Earth observation", "Navigation (GPS and others)", "Weather", "Other or unknown"]
PURPOSE_RULES = [
    ("Navigation (GPS and others)", r"NAVSTAR|\bGPS\b|GLONASS|GSAT0|GALILEO|BEIDOU|IRNSS|NVS-|QZS|MICHIBIKI|SBAS|CENTISPACE"),
    ("Weather", r"NOAA|GOES|METEOSAT|METOP|FENGYUN|\bFY-|HIMAWARI|DMSP|ELEKTRO|METEOR|INSAT-3D|GK-2A|JPSS|SUOMI|ARKTIKA|MTG-|COSMIC|TIANMU|YUNHAI|WILDFIRE"),
    ("Communications", r"STARLINK|ONEWEB|KUIPER|QIANFAN|GUOWANG|HULIANWANG|IRIDIUM|ORBCOMM|GLOBALSTAR|INTELSAT|\bSES\b|SES-|EUTELSAT|ASTRA|TELSTAR|INMARSAT|VIASAT|ECHOSTAR|DIRECTV|SIRIUS|\bXM-|THURAYA|ARABSAT|NILESAT|TURKSAT|PAKSAT|APSTAR|ASIASAT|CHINASAT|ZHONGXING|TIANTONG|TIANLIAN|YAMAL|EXPRESS|LUCH|GONETS|RODNIK|MERIDIAN|\bGSAT|JCSAT|SUPERBIRD|BSAT|KOREASAT|MEASAT|THAICOM|OPTUS|AMAZONAS|HISPASAT|ANIK|NIMIQ|AMC-|GALAXY|HYLAS|O3B|SKYNET|\bWGS|MUOS|AEHF|MILSTAR|SICRAL|SYRACUSE|TDRS|SPACEBEE|SWARM|LYNK|BLUEBIRD|SPACEMOBILE|RASSVET|SDA-|CONNECTA|SATELIOT|KINEIS|MYRIOTA|ASTROCAST|TIANQI|YINHE|SXM|ES'HAIL|AZERSPACE|ALCOMSAT|ANGOSAT|BADR|YAHSAT|AL YAH|SPAINSAT|MOLNIYA|RADUGA|BLAGOVEST|SAUDICOMSAT|ABS-"),
    ("Earth observation", r"FLOCK|DOVE|SKYSAT|PELICAN|SENTINEL|LANDSAT|WORLDVIEW|GEOEYE|LEGION|ICEYE|CAPELLA|UMBRA|JILIN|GAOFEN|SUPERVIEW|YAOGAN|LEMUR|\bSPOT|PLEIADES|RADARSAT|TERRASAR|TANDEM|COSMO-SKYMED|KOMPSAT|CARTOSAT|RISAT|RESOURCESAT|OCEANSAT|ALOS|GCOM|KANOPUS|RESURS|OFEK|HUANJING|ZIYUAN|CBERS|HAIYANG|TIANHUI|NUSAT|BLACKSKY|GLOBAL-|PRSS|PRSC|PAKTES|\bAQUA\b|\bTERRA\b|\bAURA\b|SMAP|GRACE|ICESAT|SWOT|CRYOSAT|SMOS|NOVASAR|STRIX|\bQPS|\bSAR\b|GOKTURK|IMECE|GRUS|PIESAT|IRIDE|CO3D|NEONSAT|SITRO-AIS|HAWK"),
]
rules = [(lab, re.compile(rx)) for lab, rx in PURPOSE_RULES]
big = {"Starlink", "OneWeb", "Kuiper", "China mega", "Chinese constellations"}
pu = []
for name, g in zip(fleet["name"], fleet["g"]):
    lab = "Communications" if fleet["groups"][g] in big else next((l for l, r in rules if r.search(name.upper())), "Other or unknown")
    pu.append(PURPOSES.index(lab))
data["purposes"] = {"labels": PURPOSES, "counts": [pu.count(k) for k in range(len(PURPOSES))]}
fleet["purposes"], fleet["pu"] = PURPOSES, pu
fleet["groups"] = ["Chinese constellations" if g == "China mega" else g for g in fleet["groups"]]
(PROC / "fleet.json").write_text(json.dumps(fleet, separators=(",", ":")), encoding="utf-8")

# internet: which communications satellites are broadband constellations
gcount = {g: sum(1 for x in fleet["g"] if x == k) for k, g in enumerate(fleet["groups"])}
comms = data["purposes"]["counts"][0]
cons = ["Starlink", "OneWeb", "Chinese constellations", "Kuiper"]
data["internet_split"] = {"rows": [{"label": g, "v": gcount[g]} for g in cons] +
                          [{"label": "Other communications", "v": comms - sum(gcount[g] for g in cons)}]}

# where they are: orbit regime of every working satellite
data["regimes"] = {r: sum(1 for x in fleet["reg"] if x == r) for r in ["LEO", "MEO", "GEO", "GSO inclined", "HEO", "Other"]}

# debris by height for the orbit rings' debris view: every tracked piece of debris in orbit, per 50 km band (SATCAT, notebook 01)
data["debris_shells"] = [{"low": r["shell_low_km"], "n": r["Debris"]} for r in json.loads((EXPORTS / "altitude_shells.json").read_text(encoding="utf-8"))]

# whose they are: payloads in orbit by owner (SATCAT owner codes), countries only, Pakistan's rank among countries
ORGS = {"TBD", "ITSO", "ESA", "GLOB", "SES", "EUTE", "ORB", "O3B", "IM", "AB", "EUME", "ABS", "AC", "NATO", "ASRA", "RASC", "ESRO",
        "EUTA", "ISS", "SEAL", "AFR", "ARGN?", "NICO", "UNK", "INTL", "CHBZ", "ITSO", "FGER", "STCT", "SAFR", "SES"}
NAMES = {"US": "United States", "PRC": "China", "CIS": "Russia (incl. former USSR)", "UK": "United Kingdom", "JPN": "Japan", "FR": "France",
         "IND": "India", "IT": "Italy", "GER": "Germany", "SKOR": "South Korea", "CA": "Canada", "PAKI": "Pakistan"}
owners = [o for o in json.loads((EXPORTS / "owners_payloads.json").read_text(encoding="utf-8")) if o["OWNER"] not in ORGS]
pk_rank = next(k for k, o in enumerate(owners, 1) if o["OWNER"] == "PAKI")
data["owners"] = {"top": [{"label": NAMES.get(o["OWNER"], o["OWNER"]), "v": o["payloads_in_orbit"]} for o in owners[:8]],
                  "pakistan": {"label": "Pakistan", "v": owners[pk_rank - 1]["payloads_in_orbit"], "rank": pk_rank}, "countries": len(owners)}
print("purposes", dict(zip(PURPOSES, data["purposes"]["counts"])), "| pakistan rank", pk_rank, "of", len(owners))

print("cables landing in Pakistan:", len(pk_cables["names"]), "at", [p["name"] for p in pk_cables["landings"]])

(OUT / "dashboard.json").write_text(json.dumps(data, separators=(",", ":")), encoding="utf-8")
print("wrote dashboard.json", (OUT / "dashboard.json").stat().st_size // 1024, "KB")
