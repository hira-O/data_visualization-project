"""
04_story_layer.py
Builds the extra JSON files used by the storytelling version of the dashboard.

It reads only files already exported by notebooks 01, 02 and 03 (data/exports),
so it runs anywhere in a second:  python notebooks/04_story_layer.py

Outputs (all in data/exports):
  fleet_compact.json       active satellites with launch year, altitude, orbit angles (3D assembly animation)
  shells_by_year.json      active satellites per 25 km LEO shell, cumulative by launch year (animated histogram)
  flows_by_year.json       objects added to orbit vs objects re-entered, per year (stock and flow)
  scenarios.json           simple stock and flow scenarios for 2027 to 2041 (slow, current, fast)
  wealth_check.json        satellites vs internet use, overall and inside each World Bank income group
  landing_groups.json      internet use by number of cable landing points
Every step prints a short log line so the method can be shown in the report.
"""
import json
import math
from pathlib import Path
from statistics import mean, median

DATA = Path(__file__).resolve().parents[1] / "app" / "public" / "data"
MU = 398600.4418          # km^3/s^2, Earth's gravitational parameter
R_EARTH = 6378.137        # km


def load(name):
    return json.loads((DATA / name).read_text())


def save(name, obj):
    (DATA / name).write_text(json.dumps(obj, separators=(",", ":")))
    print(f"  wrote {name} ({(DATA / name).stat().st_size / 1024:.0f} KB)")


def mean_altitude_km(mean_motion_rev_day):
    """Kepler's third law: a = (mu / n^2)^(1/3), n in rad/s."""
    n = mean_motion_rev_day * 2 * math.pi / 86400
    return (MU / n ** 2) ** (1 / 3) - R_EARTH


def ranks(v):
    order = sorted(range(len(v)), key=lambda i: v[i])
    r = [0.0] * len(v)
    i = 0
    while i < len(v):
        j = i
        while j + 1 < len(v) and v[order[j + 1]] == v[order[i]]:
            j += 1
        for k in range(i, j + 1):
            r[order[k]] = (i + j) / 2 + 1
        i = j + 1
    return r


def pearson(x, y):
    mx, my = mean(x), mean(y)
    sx = math.sqrt(sum((a - mx) ** 2 for a in x))
    sy = math.sqrt(sum((b - my) ** 2 for b in y))
    return sum((a - mx) * (b - my) for a, b in zip(x, y)) / (sx * sy) if sx and sy else 0.0


def spearman(x, y):
    return pearson(ranks(x), ranks(y))


# ---------------------------------------------------------------- 1. Fleet by launch year
print("1. Active fleet by launch year")
omm = load("satellites_omm.json")
GROUPS = ["Starlink", "OneWeb", "Kuiper", "China megaconstellations", "Other"]


def group_of(c):
    if c in ("Qianfan", "Guowang"):
        return "China megaconstellations"
    return c if c in GROUPS else "Other"


fleet = {"groups": GROUPS, "y": [], "h": [], "i": [], "o": [], "u": [], "g": []}
dropped = 0
for r in omm:
    try:
        year = int(str(r["OBJECT_ID"])[:4])
        alt = mean_altitude_km(float(r["MEAN_MOTION"]))
    except (ValueError, TypeError, ZeroDivisionError):
        dropped += 1
        continue
    fleet["y"].append(year)
    fleet["h"].append(round(alt))
    fleet["i"].append(round(float(r["INCLINATION"]), 1))
    fleet["o"].append(round(float(r["RA_OF_ASC_NODE"]), 1))
    fleet["u"].append(round((float(r["ARG_OF_PERICENTER"]) + float(r["MEAN_ANOMALY"])) % 360, 1))
    fleet["g"].append(GROUPS.index(group_of(r.get("constellation"))))
print(f"  {len(omm):,} element sets in, {len(fleet['y']):,} kept, {dropped} dropped (unparseable launch id or motion)")
save("fleet_compact.json", fleet)

# ---------------------------------------------------------------- 2. Shells by launch year
print("2. LEO shells (25 km) filled by launch year")
BIN, LO, HI = 25, 200, 2000
bins = list(range(LO, HI, BIN))
years = list(range(2000, max(fleet["y"]) + 1))
frames = []
for yr in years:
    counts = {g: [0] * len(bins) for g in GROUPS}
    for y, h, g in zip(fleet["y"], fleet["h"], fleet["g"]):
        if y <= yr and LO <= h < HI:
            counts[GROUPS[g]][(h - LO) // BIN] += 1
    frames.append({"year": yr, "counts": counts})
leo_share = sum(1 for h in fleet["h"] if LO <= h < HI) / len(fleet["h"])
print(f"  {len(bins)} bins x {len(years)} years; {leo_share:.0%} of active satellites sit between {LO} and {HI} km")
save("shells_by_year.json", {"bin_km": BIN, "bins": bins, "groups": GROUPS, "frames": frames,
                             "note": "Satellites working today, counted by the year they were launched. Satellites that have already re-entered are not included."})

# ---------------------------------------------------------------- 3. Stock and flow
print("3. Objects added to orbit vs re-entered")
pop = {r["year"]: r for r in load("population_by_year.json")}
re = {r["year"]: r for r in load("reentries_by_year.json")}
flows = []
for y in sorted(pop):
    if y - 1 not in pop:
        continue
    removed = re.get(y, {}).get("total", 0)
    added = pop[y]["total"] - pop[y - 1]["total"] + removed
    flows.append({"year": y, "added": added, "removed": -removed, "net": added - removed, "in_orbit": pop[y]["total"]})
save("flows_by_year.json", flows)

# ---------------------------------------------------------------- 4. Scenarios
print("4. Stock and flow scenarios to 2041")
fy = {f["year"]: f for f in flows}
exit_rates = [-fy[y]["removed"] / pop[y - 1]["total"] for y in range(2021, 2026)]
exit_mid = mean(exit_rates)
added_slow = mean(fy[y]["added"] for y in range(2015, 2020))
added_now = mean(fy[y]["added"] for y in range(2023, 2026))
start_year = max(pop)
start = pop[start_year]["total"]
print(f"  exit rate 2021 to 2025: {min(exit_rates):.3f} to {max(exit_rates):.3f} (mean {exit_mid:.3f}) of last year's stock")
print(f"  objects added per year: {added_slow:,.0f} (2015 to 2019), {added_now:,.0f} (2023 to 2025)")


def run(inflow, rate):
    s, out = start, []
    for k, y in enumerate(range(start_year + 1, start_year + 16), start=1):
        s = s + inflow(k) - rate * s
        out.append(round(s))
    return out


sc_def = {
    "slow": ("Launches fall back to the 2015 to 2019 pace", lambda k: added_slow),
    "current": ("Launches stay at the 2023 to 2025 pace", lambda k: added_now),
    "fast": ("Launches keep growing 10% a year", lambda k: added_now * 1.10 ** k),
}
future_years = list(range(start_year + 1, start_year + 16))
scen = {"history": [{"year": y, "in_orbit": pop[y]["total"]} for y in sorted(pop) if y >= 1990],
        "years": future_years,
        "assumptions": {"exit_rate_low": round(min(exit_rates), 4), "exit_rate_mid": round(exit_mid, 4),
                        "exit_rate_high": round(max(exit_rates), 4), "added_per_year_slow": round(added_slow),
                        "added_per_year_current": round(added_now), "start_year": start_year, "start_stock": start},
        "scenarios": []}
for key, (label, f) in sc_def.items():
    mid = run(f, exit_mid)
    # fewer re-entries (low exit rate) means a bigger stock, so it gives the upper edge of the band
    scen["scenarios"].append({"key": key, "label": label, "mid": mid, "high": run(f, min(exit_rates)), "low": run(f, max(exit_rates))})
    print(f"  {key:8s} -> {mid[-1]:,} objects in {future_years[-1]}")
save("scenarios.json", scen)

# ---------------------------------------------------------------- 5. Wealth check
print("5. Satellites vs internet use, inside each income group")
# Error detection: notebook 02 keeps each country's latest World Bank value, but for a few territories
# that value is decades old (e.g. 0% in 1990). A 1990 reading is not "internet use today", so values
# older than STALE_BEFORE are treated as missing rather than as zero.
STALE_BEFORE = 2010
raw_countries = load("countries_connectivity.json")
stale = [c for c in raw_countries if c["internet_pct"] is not None and (c["year"] or 0) < STALE_BEFORE]
for c in stale:
    print(f"  stale value set to missing: {c['country']} ({c['internet_pct']}% in {int(c['year'])})")
clean = [dict(c, internet_pct=None if c in stale else c["internet_pct"], stale=c in stale) for c in raw_countries]
save("countries_story.json", clean)
save("data_issues.json", [{"country": c["country"], "iso3": c["iso3"], "value": c["internet_pct"], "year": int(c["year"]),
                           "rule": f"latest value older than {STALE_BEFORE}", "action": "set to missing"} for c in stale])
countries = [c for c in clean if c["internet_pct"] is not None]
INCOME = ["Low income", "Lower middle income", "Upper middle income", "High income"]


def corr_block(rows):
    x = [math.log10(1 + r["payloads_ever"]) for r in rows]
    y = [r["internet_pct"] for r in rows]
    return {"n": len(rows), "spearman": round(spearman(x, y), 2), "median_internet": round(median(y), 1),
            "share_with_satellites": round(sum(1 for r in rows if r["payloads_ever"] > 0) / len(rows), 2)}


wealth = {"overall": corr_block(countries), "groups": []}
for g in INCOME:
    rows = [c for c in countries if c.get("income") == g]
    if len(rows) >= 5:
        b = corr_block(rows)
        b["income"] = g
        wealth["groups"].append(b)
        print(f"  {g:22s} n={b['n']:3d}  rho={b['spearman']:+.2f}  median online {b['median_internet']}%")
pak = next((c for c in countries if c["iso3"] == "PAK"), None)
if pak:
    peers = [c for c in countries if c.get("income") == pak["income"]]
    wealth["pakistan"] = {"income": pak["income"], "internet_pct": round(pak["internet_pct"], 1), "payloads_ever": pak["payloads_ever"],
                          "peer_median_internet": round(median(c["internet_pct"] for c in peers), 1)}
save("wealth_check.json", wealth)

# ---------------------------------------------------------------- 6. Landing point groups
print("6. Internet use by cable landing points")
LBINS = [("None (landlocked or unconnected)", 0, 0), ("1", 1, 1), ("2 to 5", 2, 5), ("6 to 20", 6, 20), ("More than 20", 21, 10 ** 6)]
lg = []
for label, lo, hi in LBINS:
    rows = [c for c in countries if lo <= c["landing_points"] <= hi]
    vals = sorted(c["internet_pct"] for c in rows)
    if not vals:
        continue
    q = lambda p: vals[min(len(vals) - 1, int(p * (len(vals) - 1) + 0.5))]
    lg.append({"group": label, "n": len(vals), "q1": round(q(0.25), 1), "median": round(q(0.5), 1), "q3": round(q(0.75), 1),
               "points": [{"iso3": c["iso3"], "country": c["country"], "v": round(c["internet_pct"], 1), "income": c.get("income")} for c in rows]})
    print(f"  {label:34s} n={len(vals):3d} median {q(0.5):.0f}%")
save("landing_groups.json", lg)
print("done")
