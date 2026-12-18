"""
05_clustering_and_quality.py
Lecture 5 techniques for the story, plus data quality checks. Run after 04_story_layer.py:
    pip install numpy scipy scikit-learn
    python notebooks/05_clustering_and_quality.py

Reads only files in data/exports. Outputs:
  orbit_clusters.json      K-means on orbital features: elbow, silhouette, chosen k, profiles, plotting sample
  pca_2d.json              PCA of the same orbital features: explained variance, loadings, 2D points with cluster
  country_clusters.json    Ward hierarchical clustering of countries: silhouette by k, truncated dendrogram,
                           profiles, members, crosstab with World Bank income groups, adjusted Rand index
  countries_story.json     (updated) adds each country's cluster
  outliers.json            IQR and z score checks on altitude by object type, and on internet use
  sankey.json              object type -> orbit zone -> altitude band flows for objects in orbit
  pakistan_satellites.json Pakistan's satellites in the active list, and what crosses Pakistan in 24 hours
"""
import json
import math
from collections import Counter
from pathlib import Path

import numpy as np
from scipy.cluster.hierarchy import fcluster, linkage, to_tree
from sklearn.cluster import KMeans
from sklearn.decomposition import PCA
from sklearn.metrics import adjusted_rand_score, silhouette_score
from sklearn.preprocessing import StandardScaler

DATA = Path(__file__).resolve().parents[1] / "app" / "public" / "data"
R_EARTH = 6378.137
SEED = 42
rng = np.random.default_rng(SEED)


def load(name):
    return json.loads((DATA / name).read_text())


def save(name, obj):
    (DATA / name).write_text(json.dumps(obj, separators=(",", ":")))
    print(f"  wrote {name} ({(DATA / name).stat().st_size / 1024:.0f} KB)")


TYPE = {"P": "Payload", "R": "Rocket body", "D": "Debris", "U": "Unknown"}

# ---------------------------------------------------------------- 1. Orbital features
print("1. Orbital features from the stratified in-orbit sample (notebook 01)")
sample = load("debris_cloud_sample.json")
apo = np.array([r["a"] for r in sample], float)
per = np.array([r["p"] for r in sample], float)
inc = np.array([r["i"] for r in sample], float)
types = [TYPE[r["t"]] for r in sample]
keep = (per > 80) & (apo >= per)            # error check: perigee below 80 km or above apogee is impossible
print(f"  {len(sample):,} objects in, {int((~keep).sum())} removed by the orbit validity check")
apo, per, inc = apo[keep], per[keep], inc[keep]
types = [t for t, k in zip(types, keep) if k]
mean_alt = (apo + per) / 2
ecc = (apo - per) / (apo + per + 2 * R_EARTH)
# Altitude spans 200 km to 36,000 km, so it is log scaled before standardising; otherwise GEO dominates every distance.
X_orbit = np.column_stack([np.log10(mean_alt), inc, ecc])
Z_orbit = StandardScaler().fit_transform(X_orbit)

# ---------------------------------------------------------------- 2. K-means with elbow and silhouette
print("2. K-means: choosing k")
ks = list(range(2, 11))
sil_idx = rng.choice(len(Z_orbit), size=min(4000, len(Z_orbit)), replace=False)
elbow, sil = [], []
for k in ks:
    km = KMeans(n_clusters=k, n_init=10, random_state=SEED).fit(Z_orbit)
    elbow.append(round(float(km.inertia_), 1))
    sil.append(round(float(silhouette_score(Z_orbit[sil_idx], km.labels_[sil_idx])), 3))
    print(f"  k={k:2d}  inertia={km.inertia_:9.1f}  silhouette={sil[-1]:.3f}")
# Pick the best silhouette among k >= 4: k = 2 or 3 only splits low orbit from high orbit, which says nothing new.
cand = [(s, k) for s, k in zip(sil, ks) if k >= 4]
best_k = max(cand)[1]
print(f"  chosen k = {best_k} (best silhouette with at least 4 groups)")
km = KMeans(n_clusters=best_k, n_init=20, random_state=SEED).fit(Z_orbit)
lab = km.labels_


def name_cluster(alt, incl, ecc_):
    if alt > 30000:
        return "Geostationary belt"
    if alt > 8000:
        return "Navigation and transfer orbits"
    if ecc_ > 0.25:
        return "Highly elliptical orbits"
    if alt > 2000:
        return "High low orbit and transfer"
    if incl >= 95:
        return "Sun synchronous and polar"
    if incl >= 80:
        return "Near polar low orbit"
    if incl < 60:
        return "Low inclination low orbit"
    return "Mid inclination low orbit (Starlink shells)"


profiles = []
for c in range(best_k):
    m = lab == c
    tc = Counter(t for t, mm in zip(types, m) if mm)
    p = {"cluster": c, "n": int(m.sum()), "share": round(float(m.mean()), 3),
         "median_alt_km": round(float(np.median(mean_alt[m]))), "median_incl": round(float(np.median(inc[m])), 1),
         "median_ecc": round(float(np.median(ecc[m])), 3), "types": {t: tc.get(t, 0) for t in TYPE.values()}}
    p["name"] = name_cluster(p["median_alt_km"], p["median_incl"], p["median_ecc"])
    profiles.append(p)
# order clusters by altitude so colours and legend read low to high
order = sorted(range(best_k), key=lambda c: profiles[c]["median_alt_km"])
remap = {old: new for new, old in enumerate(order)}
lab = np.array([remap[l] for l in lab])
profiles = sorted([dict(p, cluster=remap[p["cluster"]]) for p in profiles], key=lambda p: p["cluster"])
seen = Counter()
for p in profiles:                               # make names unique if two clusters land in the same family
    seen[p["name"]] += 1
    if seen[p["name"]] > 1:
        p["name"] += f" ({seen[p['name']]})"
for p in profiles:
    print(f"  cluster {p['cluster']}: {p['name']:45s} n={p['n']:5d} alt={p['median_alt_km']:6d} km incl={p['median_incl']:5.1f}")
plot_idx = rng.choice(len(lab), size=min(3500, len(lab)), replace=False)
save("orbit_clusters.json", {
    "features": ["log10 mean altitude", "inclination", "eccentricity"], "ks": ks, "inertia": elbow, "silhouette": sil, "k": best_k,
    "profiles": profiles, "n": int(len(lab)),
    "points": [{"alt": round(float(mean_alt[j])), "incl": round(float(inc[j]), 1), "c": int(lab[j]), "t": types[j][0]} for j in plot_idx],
})

# ---------------------------------------------------------------- 3. PCA
print("3. PCA on five orbital features")
feat = ["log apogee", "log perigee", "log mean altitude", "inclination", "eccentricity"]
X_pca = np.column_stack([np.log10(apo), np.log10(per), np.log10(mean_alt), inc, ecc])
Zp = StandardScaler().fit_transform(X_pca)
pca = PCA(n_components=5, random_state=SEED).fit(Zp)
pcs = pca.transform(Zp)
ev = [round(float(v), 4) for v in pca.explained_variance_ratio_]
print("  explained variance: " + ", ".join(f"PC{i + 1} {v:.1%}" for i, v in enumerate(ev)))
save("pca_2d.json", {
    "features": feat, "explained_variance": ev,
    "loadings": [[round(float(pca.components_[j, i]), 3) for j in range(2)] for i in range(len(feat))],
    "points": [{"x": round(float(pcs[j, 0]), 3), "y": round(float(pcs[j, 1]), 3), "c": int(lab[j])} for j in plot_idx],
})

# ---------------------------------------------------------------- 4. Hierarchical clustering of countries
print("4. Ward hierarchical clustering of countries")
countries = load("countries_story.json")
INCOME = {"Low income": 1, "Lower middle income": 2, "Upper middle income": 3, "High income": 4}
rows = [c for c in countries if c["internet_pct"] is not None and c.get("income") in INCOME]
Xc = np.array([[c["internet_pct"], INCOME[c["income"]], math.log10(1 + c["landing_points"]), math.log10(1 + c["payloads_ever"])] for c in rows])
cfeat = ["% online", "income group (1 to 4)", "log cable landings", "log satellites launched"]
Zc = StandardScaler().fit_transform(Xc)
L = linkage(Zc, method="ward")
csil = {}
for k in range(2, 9):
    lk = fcluster(L, k, criterion="maxclust")
    csil[k] = round(float(silhouette_score(Zc, lk)), 3)
    print(f"  k={k}  silhouette={csil[k]:.3f}")
ck = max((s, k) for k, s in csil.items() if k >= 3)[1]
print(f"  chosen k = {ck} (best silhouette with at least 3 groups)")
clab = fcluster(L, ck, criterion="maxclust") - 1
cut_height = float((L[-ck, 2] + L[-ck + 1, 2]) / 2)

# Cluster names from their profiles (relative to the overall medians)
med = np.median(Xc, axis=0)
cprof = []
for c in range(ck):
    m = clab == c
    v = Xc[m]
    prof = {"cluster": c, "n": int(m.sum()), "median_online": round(float(np.median(v[:, 0])), 1),
            "median_income": round(float(np.median(v[:, 1])), 1), "median_landings": int(round(float(np.median(10 ** v[:, 2] - 1)))),
            "median_satellites": int(round(float(np.median(10 ** v[:, 3] - 1)))),
            "share_with_satellites": round(float((v[:, 3] > 0).mean()), 2),
            "members": sorted(r["country"] for r, mm in zip(rows, m) if mm)}
    cprof.append(prof)
# order by median online, low to high
order = sorted(range(ck), key=lambda c: (cprof[c]["median_online"], cprof[c]["median_satellites"]))
remap = {old: new for new, old in enumerate(order)}
clab = np.array([remap[l] for l in clab])
cprof = sorted([dict(p, cluster=remap[p["cluster"]]) for p in cprof], key=lambda p: p["cluster"])


def name_country_cluster(p, all_p):
    sats = p["median_satellites"]
    if sats >= 50:
        return "Space powers"
    if p["median_online"] < 40:
        return "Least connected"
    if p["median_online"] < 70:
        return "Connecting"
    if p["share_with_satellites"] >= 0.6:
        return "Connected, with some satellites"
    return "Connected, without satellites"


used = Counter()
for p in cprof:
    p["name"] = name_country_cluster(p, cprof)
    used[p["name"]] += 1
    if used[p["name"]] > 1:
        p["name"] += f" ({used[p['name']]})"
    print(f"  cluster {p['cluster']}: {p['name']:34s} n={p['n']:3d} online={p['median_online']:5.1f}% sats={p['median_satellites']}")

# Truncated dendrogram: the top merges down to a fixed number of leaves, each leaf a group of countries
root, nodes = to_tree(L, rd=True)
TOP_LEAVES = 24
frontier = [root]
while len(frontier) < TOP_LEAVES:
    frontier.sort(key=lambda n: n.dist, reverse=True)
    n = frontier.pop(0)
    if n.is_leaf():
        frontier.append(n)
        break
    frontier += [n.get_left(), n.get_right()]
frontier_ids = {n.id for n in frontier}
pak_idx = next((i for i, r in enumerate(rows) if r["iso3"] == "PAK"), None)


def leaves_of(n):
    return n.pre_order(lambda x: x.id)


def export(n):
    if n.id in frontier_ids or n.is_leaf():
        ids = leaves_of(n)
        names = sorted(rows[i]["country"] for i in ids)
        return {"height": 0, "size": len(ids), "cluster": int(Counter(clab[i] for i in ids).most_common(1)[0][0]),
                "label": names[0] if len(names) == 1 else f"{len(names)} countries", "examples": names[:6],
                "has_pak": pak_idx in ids}
    return {"height": round(float(n.dist), 3), "children": [export(n.get_left()), export(n.get_right())]}


tree = export(root)
income_lab = [INCOME[r["income"]] for r in rows]
ari = round(float(adjusted_rand_score(income_lab, clab)), 3)
cross = {p["name"]: {g: int(sum(1 for r, l in zip(rows, clab) if l == p["cluster"] and r["income"] == g)) for g in INCOME} for p in cprof}
print(f"  adjusted Rand index vs World Bank income groups: {ari}")
pak_cluster = int(clab[pak_idx]) if pak_idx is not None else None
save("country_clusters.json", {
    "features": cfeat, "method": "Ward linkage on standardised features", "silhouette": csil, "k": ck,
    "cut_height": round(cut_height, 3), "max_height": round(float(L[-1, 2]), 3), "tree": tree, "profiles": cprof,
    "ari_vs_income": ari, "crosstab": cross, "pakistan_cluster": pak_cluster,
    "points": [{"iso3": r["iso3"], "country": r["country"], "c": int(l), "online": r["internet_pct"], "sats": r["payloads_ever"], "income": r["income"]} for r, l in zip(rows, clab)],
})
by_iso = {r["iso3"]: int(l) for r, l in zip(rows, clab)}
for c in countries:
    c["cluster"] = by_iso.get(c["iso3"])
save("countries_story.json", countries)

# ---------------------------------------------------------------- 5. Outliers
print("5. Outlier checks (IQR and z score)")
out = {"altitude": [], "internet": None}
for t in TYPE.values():
    v = np.array([a for a, tt in zip(mean_alt, types) if tt == t])
    if len(v) < 5:
        continue
    q1, q2, q3 = np.percentile(v, [25, 50, 75])
    iqr = q3 - q1
    lo, hi = q1 - 1.5 * iqr, q3 + 1.5 * iqr
    z = (v - v.mean()) / v.std()
    n_iqr = int(((v < lo) | (v > hi)).sum())
    n_z = int((np.abs(z) > 3).sum())
    n_geo = int((v > 30000).sum())
    out["altitude"].append({"type": t, "n": int(len(v)), "min": round(float(v.min())), "q1": round(float(q1)), "median": round(float(q2)),
                            "q3": round(float(q3)), "max": round(float(v.max())), "fence_low": round(float(max(lo, v.min()))), "fence_high": round(float(hi)),
                            "iqr_outliers": n_iqr, "z_outliers": n_z, "geo_objects": n_geo,
                            "outlier_sample": [round(float(x)) for x in np.sort(v[(v > hi)])[:: max(1, n_iqr // 60)][:60]]})
    print(f"  {t:12s} n={len(v):5d} IQR outliers={n_iqr:5d} z>3={n_z:4d} (of which above 30,000 km: {n_geo})")
web = np.array([c["internet_pct"] for c in countries if c["internet_pct"] is not None])
q1, q2, q3 = np.percentile(web, [25, 50, 75])
iqr = q3 - q1
z = (web - web.mean()) / web.std()
out["internet"] = {"n": int(len(web)), "q1": round(float(q1), 1), "median": round(float(q2), 1), "q3": round(float(q3), 1),
                   "fence_low": round(float(q1 - 1.5 * iqr), 1), "iqr_outliers": int((web < q1 - 1.5 * iqr).sum()), "z_outliers": int((np.abs(z) > 3).sum())}
out["decision"] = ("Altitude outliers are real: geostationary and elliptical orbits sit far above the low orbit crowd, so they are kept. "
                   "Internet values older than 2010 were the only true errors and were set to missing (see data_issues.json).")
print(f"  internet use: IQR outliers={out['internet']['iqr_outliers']} z>3={out['internet']['z_outliers']}")
save("outliers.json", out)

# ---------------------------------------------------------------- 6. Sankey
print("6. Sankey: object type -> orbit zone -> altitude band")
chi = load("chi_square.json")[0]["observed"]          # full in-orbit counts, type x zone, from notebook 01
links_tz = [{"source": t, "target": z, "value": int(v)} for t, zs in chi.items() for z, v in zs.items() if v > 0]
# Zone -> band uses the sample's proportions scaled to the full zone totals
def band(a):
    if a < 600: return "Below 600 km"
    if a < 1200: return "600 to 1,200 km"
    if a < 2000: return "1,200 to 2,000 km"
    if a < 30000: return "2,000 to 30,000 km"
    return "Above 30,000 km"
def zone(a, p):
    if (apo_ := a) > 30000 and p > 30000: return "GEO"
    e = (a - p) / (a + p + 2 * R_EARTH)
    if e > 0.25: return "HEO"
    m = (a + p) / 2
    if m < 2000: return "LEO"
    if m < 30000: return "MEO"
    return "GEO"
zb = Counter((zone(a, p), band((a + p) / 2)) for a, p in zip(apo, per))
zone_tot_sample = Counter()
for (z_, b_), n in zb.items():
    zone_tot_sample[z_] += n
zone_tot_full = Counter()
for t, zs in chi.items():
    for z_, v in zs.items():
        zone_tot_full[z_] += v
links_zb = []
for (z_, b_), n in sorted(zb.items()):
    if zone_tot_sample[z_] and zone_tot_full[z_]:
        links_zb.append({"source": z_, "target": b_, "value": int(round(n / zone_tot_sample[z_] * zone_tot_full[z_]))})
save("sankey.json", {"links": links_tz + links_zb,
                     "note": f"Type to zone: exact counts for the {sum(v for zs in chi.values() for v in zs.values()):,} in-orbit objects with a known orbit zone (the chi-square base table). Zone to altitude band: shares from the stratified sample, scaled to each zone's total."})

# ---------------------------------------------------------------- 7. Pakistan's satellites
print("7. Pakistan's satellites and what crosses Pakistan")
omm = load("satellites_omm.json")
owners = {o["OWNER"]: o for o in load("owners_payloads.json")}
PK_PREFIX = ("PRSS", "PRSC", "PAKSAT", "PAKTES")       # name prefixes of Pakistani satellites; checked by hand
MU = 398600.4418


def alt(n):
    w = n * 2 * math.pi / 86400
    return (MU / w ** 2) ** (1 / 3) - R_EARTH


pk = []
for r in omm:
    if str(r["OBJECT_NAME"]).upper().startswith(PK_PREFIX):
        a = alt(float(r["MEAN_MOTION"]))
        pk.append({"name": r["OBJECT_NAME"], "norad": r["NORAD_CAT_ID"], "launch_year": int(str(r["OBJECT_ID"])[:4]),
                   "intl_id": r["OBJECT_ID"], "alt_km": round(a), "incl": round(float(r["INCLINATION"]), 1),
                   "orbit": "Geostationary" if a > 30000 else ("Sun synchronous low orbit" if float(r["INCLINATION"]) > 95 else "Low orbit"),
                   "over_pakistan_24h": bool(r["over_pakistan"])})
pk.sort(key=lambda x: (x["launch_year"], x["intl_id"]))
for s in pk:
    print(f"  {s['name']:12s} launched {s['launch_year']}  {s['alt_km']:6d} km  {s['orbit']}")
crossing = Counter(r["constellation"] for r in omm if r["over_pakistan"])
save("pakistan_satellites.json", {
    "satellites": pk, "owner_code": "PAKI",
    "payloads_in_orbit": owners.get("PAKI", {}).get("payloads_in_orbit"), "payloads_ever": owners.get("PAKI", {}).get("payloads_ever"),
    "crossing_24h": {"total": int(sum(crossing.values())), "active_total": len(omm),
                     "by_constellation": [{"constellation": k, "satellites": v} for k, v in crossing.most_common()]},
    "note": "Names matched by prefix in the current GP element sets; SATCAT counts all payloads with owner code PAKI.",
})
print("done")
