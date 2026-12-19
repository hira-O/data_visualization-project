"""
figures.py · every chart on the dashboard, built in Python with Plotly.

Each builder returns a plotly Figure. The frontend only places the JSON on the page.
Two charts move with the real clock (the globe and the Pakistan map), so Python builds their
base figure (Earth, coastlines, Pakistan) and the browser adds satellite positions with SGP4.

Screens and their figures
  1 global      globe_base, sat_types, arrivals
  2 internet    cable_map, traffic, landings
  3 pakistan    pk_map_base, pk_launches, pk_fleet, pk_overhead
  4 crowding    orbit_rings, object_types, net_growth
  5 atmosphere  reentry_heat, alumina_total, alumina_year, starlink_share
  6 future      forecast, capacity_gauge, breakups
"""
from __future__ import annotations

import json
import math
from functools import lru_cache
from pathlib import Path

import plotly.graph_objects as go

from . import theme as T

PROCESSED = Path(__file__).resolve().parents[1] / "data" / "processed"


@lru_cache(maxsize=1)
def data() -> dict:
    return json.loads((PROCESSED / "dashboard.json").read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def fleet() -> dict:
    return json.loads((PROCESSED / "fleet.json").read_text(encoding="utf-8"))


def n(x: float, d: int = 0) -> str:
    return f"{x:,.{d}f}"


def ordinal(k: int) -> str:
    """34 -> 34th, 31 -> 31st, 12 -> 12th."""
    suffix = "th" if 10 <= k % 100 <= 20 else {1: "st", 2: "nd", 3: "rd"}.get(k % 10, "th")
    return f"{k}{suffix}"


def fig(traces, frames=None, **lay) -> go.Figure:
    return go.Figure(data=traces, layout=T.layout(**lay), frames=frames or None)


# ============================================================ 1 GLOBAL

def globe_base() -> go.Figure:
    """Earth, coastlines and Pakistan's border on a sphere, in kilometres (the frame SGP4 positions use)."""
    d, R = data(), 6371.0
    xs, ys, zs = [], [], []
    for a in range(37):
        la = -math.pi / 2 + a * math.pi / 36
        xs.append([R * math.cos(la) * math.cos(b * math.pi / 36) for b in range(73)])
        ys.append([R * math.cos(la) * math.sin(b * math.pi / 36) for b in range(73)])
        zs.append([R * math.sin(la)] * 73)
    earth = go.Surface(x=xs, y=ys, z=zs, surfacecolor=zs, colorscale=[[0, "#0B2141"], [1, "#123565"]], showscale=False, hoverinfo="skip",
                       lighting=dict(ambient=0.85, diffuse=0.4, specular=0.15, roughness=0.6))

    def line(g: dict, r: float) -> dict:
        x, y, z, p = [], [], [], math.pi / 180
        for lo, la in zip(g["lon"], g["lat"]):
            if lo is None:
                x.append(None); y.append(None); z.append(None)
                continue
            x.append(round(r * math.cos(la * p) * math.cos(lo * p), 1))
            y.append(round(r * math.cos(la * p) * math.sin(lo * p), 1))
            z.append(round(r * math.sin(la * p), 1))
        return dict(x=x, y=y, z=z)

    coast = go.Scatter3d(mode="lines", **line(d["geo"]["coast"], 6380), line=dict(color="#3E6FA8", width=1.6), hoverinfo="skip")
    pak = go.Scatter3d(mode="lines", **line(d["geo"]["pakistan"], 6392), line=dict(color=T.PAKISTAN, width=5), hoverinfo="skip")
    ax = dict(visible=False, range=[-9400, 9400])
    # camera a little closer than before, so the Earth fills its (now larger) card; centred near Pakistan
    return fig([earth, coast, pak], margin=dict(l=0, r=0, t=0, b=0), uirevision="globe",
               scene=dict(xaxis=ax, yaxis=ax, zaxis=ax, aspectmode="cube", bgcolor="rgba(0,0,0,0)",
                          camera=dict(eye=dict(x=0.5, y=0.9, z=0.42)), uirevision="globe"))


def lollipop(labels, vals, colours, xtitle: str, ytitle: str, log: bool = False, unit: str = "working satellites", texts=None) -> go.Figure:
    """Ranked dots on stems: one shared scale, value labels, both axes titled. Rows are listed top to bottom as given."""
    labels, vals = labels[::-1], vals[::-1]
    colours = colours[::-1] if isinstance(colours, list) else [colours] * len(vals)
    texts = (texts[::-1] if texts else [f"  {n(v)}" for v in vals])
    lo = 1 if log else 0
    stems = go.Scatter(x=sum(([lo, v, None] for v in vals), []), y=sum(([l, l, None] for l in labels), []), mode="lines",
                       line=dict(color="#2A3C5C", width=2), hoverinfo="skip")
    dots = go.Scatter(x=vals, y=labels, mode="markers+text", marker=dict(size=13, color=colours, line=dict(color=T.PANEL, width=2)),
                      text=texts, textposition="middle right", textfont=dict(size=12, color=T.INK), cliponaxis=False,
                      hovertemplate=f"<b>%{{y}}</b><br>%{{x:,}} {unit}<extra></extra>")
    hi = max(vals)
    xaxis = dict(title=dict(text=xtitle), showgrid=True, zeroline=False, tickformat="~s")
    xaxis.update(type="log", range=[0, math.log10(hi) + 0.85], dtick=1) if log else xaxis.update(range=[0, hi * 1.22])
    return fig([stems, dots], margin=dict(l=30, r=72, t=4, b=0), xaxis=xaxis,
               yaxis=dict(title=dict(text=ytitle, standoff=6), showgrid=False, tickfont=dict(size=12, color=T.INK2), ticksuffix="  "))


def sat_types() -> go.Figure:
    """What every working satellite worldwide is used for. Each purpose keeps its own colour, the same as on the globe."""
    P = data()["purposes"]
    rows = sorted(zip(P["labels"], P["counts"]), key=lambda r: -r[1])
    total = sum(P["counts"])
    pct = lambda v: f"{v / total * 100:.0f}%" if v / total >= 0.01 else f"{v / total * 100:.1f}%"
    f = lollipop([r[0] for r in rows], [r[1] for r in rows], [T.PURPOSE_COLOUR[r[0]] for r in rows], "Number of working satellites", "Purpose",
                 texts=[f"  {n(v)} · {pct(v)}" for _, v in rows])
    f.update_layout(margin=dict(r=96))
    return f


def owners() -> go.Figure:
    """Whose satellites: payloads in orbit by owner country (log scale), the top eight and Pakistan."""
    O = data()["owners"]
    rows = O["top"] + [O["pakistan"]]
    labels = [r["label"] for r in rows[:-1]] + [f"Pakistan ({ordinal(O['pakistan']['rank'])} of {O['countries']})"]
    labels = [l.replace(" (incl. former USSR)", " (incl. USSR)") for l in labels]
    f = lollipop(labels, [r["v"] for r in rows], [T.BLUE] * (len(rows) - 1) + [T.PAKISTAN],
                 "Payloads in orbit, working or not (log scale)", "Owner country", log=True, unit="payloads in orbit")
    # nine rows in a compact card: smaller dots and text so every country keeps its label
    f.update_traces(marker_size=10, textfont_size=11, selector=dict(mode="markers+text"))
    f.update_yaxes(tickfont_size=11, tickmode="array", tickvals=labels[::-1], ticktext=labels[::-1])
    return f


def then_now() -> go.Figure:
    """Then vs now: satellites (payloads, working or not) in orbit each year since 1990. Press play to watch the count grow;
    the 2019 bar and today's bar are labelled so the jump reads at a glance."""
    pop = [r for r in data()["population"] if r["year"] >= 1990]
    yrs, vals = [r["year"] for r in pop], [r["Payload"] for r in pop]
    then_y = 2019
    then_v, now_v = vals[yrs.index(then_y)], vals[-1]
    top = now_v * 1.42  # headroom so the "Today" label never clips on short screens

    def colours(upto: int):
        return [T.ACCENT if y in (then_y, upto) else T.rgba(T.BLUE, 0.55 if y < 2020 else 0.9) for y in yrs]

    def notes(upto: int):
        k = yrs.index(upto)
        out = []
        if upto > then_y:
            out.append(dict(x=then_y, y=then_v, text=f"<b>2019</b><br>{n(then_v)}", showarrow=False, yanchor="bottom", yshift=4,
                            font=dict(size=13, color=T.INK)))
        label = f"<b>{'Today' if upto == yrs[-1] else upto}</b><br>{n(vals[k])}"
        if upto == yrs[-1]:
            label += f"  <span style='color:{T.ACCENT}'>×{now_v / then_v:.1f}</span>"
        out.append(dict(x=upto, y=vals[k], text=label, showarrow=False, yanchor="bottom", yshift=4, xanchor="right" if upto > 2015 else "center",
                        font=dict(size=13, color=T.INK)))
        return out

    def bars(upto: int):
        return [go.Bar(x=yrs, y=[v if y <= upto else None for y, v in zip(yrs, vals)], marker=dict(color=colours(upto), cornerradius=2),
                       hovertemplate="%{x}: %{y:,} satellites in orbit<extra></extra>")]

    return fig(bars(yrs[-1]), frames=[go.Frame(name=str(y), data=bars(y), layout=dict(annotations=notes(y))) for y in yrs],
               bargap=0.18, margin=dict(l=8, r=8, t=8, b=56), annotations=notes(yrs[-1]),
               xaxis=dict(range=[1989.4, yrs[-1] + 0.6], dtick=5, showgrid=False, title=dict(text="Year")),
               yaxis=dict(range=[0, top], tickformat="~s", title=dict(text="Satellites in orbit")),
               **T.player(160, yrs, "Year "))


def orbits() -> go.Figure:
    """Where they are: how many working satellites sit at each height above Earth (log altitude axis), with the orbit bands shaded."""
    alt = [a for a in fleet()["alt"] if a > 0]
    lo, hi, k = math.log10(150), math.log10(100_000), 110
    edges = [10 ** (lo + (hi - lo) * i / k) for i in range(k + 1)]
    counts = [0] * k
    for a in alt:
        i = min(k - 1, max(0, int((math.log10(a) - lo) / (hi - lo) * k)))
        counts[i] += 1
    R, total = data()["regimes"], len(alt)
    bands = [(150, 2000, "Low orbit", R["LEO"]), (2000, 35586, "Medium orbit", R["MEO"]), (35586, 35986, "Geostationary", R["GEO"] + R["GSO inclined"])]
    top = max(counts) * 1.32
    shapes = [dict(type="rect", x0=a, x1=b, y0=0, y1=top, fillcolor=T.rgba(T.ACCENT, 0.05 if i % 2 == 0 else 0.0), line=dict(width=0), layer="below")
              for i, (a, b, _, _) in enumerate(bands)]
    shapes.append(dict(type="line", x0=35786, x1=35786, y0=0, y1=top, line=dict(color=T.ACCENT, width=1, dash="dot")))
    notes = [dict(x=math.log10(x), y=y, yanchor="top", xanchor=anchor, showarrow=False, align=anchor,
                  text=f"<b>{name}</b><br>{n(v)} · {v / total * 100:.1f}%", font=dict(size=11, color=T.INK))
             for x, y, anchor, name, v in [(1900, top, "right", *bands[0][2:]), (2300, top * 0.62, "left", *bands[1][2:]),
                                            (34000, top, "right", *bands[2][2:])]]
    return fig([go.Scatter(x=edges, y=counts + [counts[-1]], mode="lines", line=dict(shape="hv", color=T.BLUE, width=1.6), fill="tozeroy",
                           fillcolor=T.rgba(T.BLUE, 0.55), customdata=[[edges[i], edges[i + 1]] for i in range(k)] + [[edges[-1], edges[-1]]],
                           hovertemplate="%{customdata[0]:,.0f}–%{customdata[1]:,.0f} km: %{y:,} satellites<extra></extra>")],
               margin=dict(l=8, r=8, t=4, b=0), shapes=shapes, annotations=notes,
               xaxis=dict(type="log", range=[lo, hi], tickvals=[200, 500, 2000, 10000, 35786], tickangle=0,
                          ticktext=["200", "500", "2,000", "10,000", "35,786"], showgrid=False,
                          title=dict(text="Average altitude above Earth, km (log scale)")),
               yaxis=dict(range=[0, top], title=dict(text="Working satellites"), tickformat="~s"))


def arrivals() -> go.Figure:
    """Working satellites today by the year they launched, stacked by constellation, animated by year."""
    W = data()["working_by_year"]
    yrs = W["years"]
    cum = {}
    for g in T.GROUPS:
        s, out = W["before"].get(g, 0), []
        for v in W["groups"][g]:
            s += v
            out.append(s)
        cum[g] = out

    def traces(upto: int):
        keep = [k for k, y in enumerate(yrs) if y <= upto]
        return [go.Scatter(x=[yrs[k] for k in keep], y=[cum[g][k] for k in keep], mode="lines", stackgroup="a", name=g,
                           line=dict(width=0.8, color=T.GROUP_COLOUR[g]), fillcolor=T.rgba(T.GROUP_COLOUR[g], 0.8),
                           hovertemplate=f"{g}: %{{y:,}}<extra>by %{{x}}</extra>") for g in reversed(T.GROUPS)]

    top = sum(cum[g][-1] for g in T.GROUPS) * 1.05
    return fig(traces(yrs[-1]), frames=[go.Frame(name=str(y), data=traces(y)) for y in yrs],
               margin=dict(l=8, r=8, t=16, b=56), hovermode="x unified", xaxis=dict(range=[1990, yrs[-1]], showgrid=False),
               yaxis=dict(range=[0, top], title=dict(text="Working today")),
               shapes=[dict(type="line", x0=2020, x1=2020, yref="paper", y0=0, y1=1, line=dict(color=T.ACCENT, width=1, dash="dot"))],
               annotations=[dict(x=2020, y=1, yref="paper", text="2020", showarrow=False, xanchor="right", yanchor="top", xshift=-4,
                                 font=dict(color=T.ACCENT, size=11))],
               **T.player(90, yrs, "Launched by "))


# ============================================================ 2 INTERNET

BIVARIATE = [["#2A3550", "#2E6E86", "#2BB3C9"],   # rows: share online low, mid, high
             ["#6A3F80", "#5E6E99", "#5BB0D6"],   # columns: cable landings none, 1 to 5, more than 5
             ["#B04A9E", "#A27CC0", "#E2E6F4"]]


def cable_map() -> go.Figure:
    d = data()
    c = [r for r in d["countries"] if r["internet_pct"] is not None]
    v = sorted(r["internet_pct"] for r in c)
    q1, q2 = v[len(v) // 3], v[2 * len(v) // 3]
    i_cls = lambda x: 0 if x < q1 else 1 if x < q2 else 2
    l_cls = lambda k: 0 if k == 0 else 1 if k <= 5 else 2
    scale = []
    for k in range(9):
        col = BIVARIATE[k // 3][k % 3]
        scale += [[k / 9, col], [(k + 1) / 9, col]]
    return fig([
        go.Choropleth(locationmode="ISO-3", locations=[r["iso3"] for r in c], z=[i_cls(r["internet_pct"]) * 3 + l_cls(r["landing_points"]) for r in c],
                      zmin=0, zmax=9, colorscale=scale, showscale=False, marker=dict(line=dict(color=T.BG, width=0.4), opacity=0.7),
                      text=[f"<b>{r['country']}</b><br>{r['internet_pct']:.1f}% online<br>{r['landing_points']} cable landing points" for r in c],
                      hovertemplate="%{text}<extra></extra>"),
        go.Scattergeo(mode="lines", lon=d["cables"]["lon"], lat=d["cables"]["lat"], line=dict(color=T.rgba(T.ACCENT, 0.85), width=1.1), hoverinfo="skip"),  # the cables are the story: bright, on top of the countries
        go.Scattergeo(mode="lines", lon=d["geo"]["pakistan"]["lon"], lat=d["geo"]["pakistan"]["lat"], line=dict(color=T.PAKISTAN, width=2), hoverinfo="skip"),
        # Pakistan view only (the World / Pakistan switch turns these on): the cables that land in Pakistan, and where they land
        go.Scattergeo(mode="lines", lon=d["pk_cables"]["lon"], lat=d["pk_cables"]["lat"], line=dict(color=T.ACCENT, width=2.2), hoverinfo="skip", visible=False),
        go.Scattergeo(mode="markers+text", lon=[p["lon"] for p in d["pk_cables"]["landings"]], lat=[p["lat"] for p in d["pk_cables"]["landings"]],
                      text=[p["name"] for p in d["pk_cables"]["landings"]], textposition="bottom right", textfont=dict(color=T.INK, size=13),
                      marker=dict(size=11, color=T.PAKISTAN, line=dict(color="#fff", width=1.5)), visible=False,
                      hovertemplate="<b>%{text}</b><br>" + "<br>".join(d["pk_cables"]["names"]) + "<extra>cables landing here</extra>"),
    ], margin=dict(l=0, r=0, t=0, b=0), geo=dict(T.GEO_DARK, projection=dict(type="natural earth"), lataxis=dict(range=[-56, 82]),
                                                 lonaxis=dict(range=[-180, 180])))


def internet_split() -> go.Figure:
    """How many satellites provide internet: the broadband constellations, and the rest of the communications satellites."""
    rows = data()["internet_split"]["rows"]
    colours = [T.GROUP_COLOUR.get(r["label"], T.GREY) for r in rows]
    f = lollipop([r["label"] for r in rows], [r["v"] for r in rows], colours, "Number of working satellites", "Operator")
    return f


def traffic() -> go.Figure:
    """International traffic as 100 squares: 99 go by submarine cable, 1 by satellite (UN News, 2026).
    Counting squares makes "99%" concrete in a way a nearly full bar does not."""
    cab_x, cab_y, sat_x, sat_y = [], [], [], []
    for k in range(100):
        col, row = k % 10, 9 - k // 10          # filled left to right, top to bottom; the last square is the satellite one
        (sat_x if k == 99 else cab_x).append(col)
        (sat_y if k == 99 else cab_y).append(row)
    sq = dict(symbol="square", size=17, line=dict(width=0))
    return fig([
        go.Scatter(x=cab_x, y=cab_y, mode="markers", marker=dict(color=T.ACCENT, **sq), name="Submarine cables",
                   hovertemplate="Submarine cables: about 99 of every 100<extra>UN News, 2026</extra>"),
        go.Scatter(x=sat_x, y=sat_y, mode="markers", marker=dict(color=T.ORANGE, **dict(sq, size=19), ), name="Satellites",
                   hovertemplate="Satellites and other links: about 1 of every 100<extra>UN News, 2026</extra>"),
    ], margin=dict(l=4, r=4, t=4, b=4),
        xaxis=dict(visible=False, range=[-0.7, 23], fixedrange=True), yaxis=dict(visible=False, range=[-0.8, 9.8], fixedrange=True),
        annotations=[
            dict(x=10.6, y=9.4, xanchor="left", yanchor="top", align="left", showarrow=False, font=dict(size=13, color=T.INK2),
                 text=f"<span style='font-size:30px;color:{T.ACCENT}'><b>99%</b></span>  <b style='color:{T.INK};font-size:15px'>Cables</b>"
                      "<br>Huge capacity, fixed routes<br>along the sea floor"),
            dict(x=10.6, y=3.2, xanchor="left", yanchor="top", align="left", showarrow=False, font=dict(size=13, color=T.INK2),
                 text=f"<span style='font-size:30px;color:{T.ORANGE}'><b>1%</b></span>  <b style='color:{T.INK};font-size:15px'>Satellites</b>"
                      "<br>Reaches ships, planes and<br>places cables cannot"),
            dict(x=9.4, y=0, ax=10.5, ay=0.4, axref="x", ayref="y", xref="x", yref="y", showarrow=True, arrowhead=0, arrowcolor=T.ORANGE,
                 arrowwidth=1.4, text=""),
        ])


def landings() -> go.Figure:
    """Every country as a dot, grouped by cable landing points, share online on y; Pakistan in green."""
    G = data()["landing_groups"]
    names = [g["group"].replace(" (landlocked or unconnected)", "") for g in G]
    tr = []
    for g, name in zip(G, names):
        pts = [p for p in g["points"] if p["iso3"] != "PAK"]
        tr.append(go.Box(name=name, y=[p["v"] for p in pts], boxpoints="all", jitter=0.6, pointpos=0, fillcolor="rgba(0,0,0,0)",
                         line=dict(width=0), marker=dict(color=T.BLUE, size=5, opacity=0.75), text=[p["country"] for p in pts],
                         hovertemplate="%{text}: %{y:.1f}% online<extra></extra>", hoveron="points"))
    tr.append(go.Scatter(x=names, y=[g["median"] for g in G], mode="markers",
                         marker=dict(symbol="line-ew", size=34, color=T.INK, line=dict(width=2.5, color=T.INK)), hovertemplate="median %{y:.0f}%<extra></extra>"))
    for g, name in zip(G, names):
        for p in (p for p in g["points"] if p["iso3"] == "PAK"):
            tr.append(go.Scatter(x=[name], y=[p["v"]], mode="markers+text", text=["Pakistan"], textposition="middle right",
                                 textfont=dict(color=T.PAKISTAN, size=11), marker=dict(color=T.PAKISTAN, size=10, line=dict(color="#fff", width=1)),
                                 hovertemplate=f"Pakistan: {p['v']:.1f}%<extra></extra>"))
    return fig(tr, margin=dict(l=8, r=8, t=8, b=0), yaxis=dict(range=[0, 104], ticksuffix="%", title=dict(text="People online")),
               xaxis=dict(title=dict(text="Cable landing points"), showgrid=False))


# ============================================================ 3 PAKISTAN

def pk_map_base() -> go.Figure:
    """World map centred on Pakistan, with Pakistan filled and named so it reads from the back of a room."""
    d = data()
    lon, lat = d["geo"]["pakistan"]["lon"], d["geo"]["pakistan"]["lat"]
    return fig([go.Scattergeo(mode="lines", lon=lon, lat=lat, fill="toself",
                              fillcolor=T.rgba(T.PAKISTAN, 0.42), line=dict(color=T.PAKISTAN, width=3), hoverinfo="skip"),
                go.Scattergeo(mode="text", lon=[69.5], lat=[19.0], text=["<b>PAKISTAN</b>"], textfont=dict(color=T.PAKISTAN, size=14),
                              hoverinfo="skip")],
               margin=dict(l=0, r=0, t=0, b=0), uirevision="pk",
               geo=dict(T.GEO_DARK, projection=dict(type="natural earth", rotation=dict(lon=68)), showcoastlines=True, coastlinecolor="#2A3C5C",
                        # the whole world, so all seven satellites stay in view; the poles are kept for the sun-synchronous orbits
                        showcountries=True, countrycolor=T.LINE, lataxis=dict(range=[-82, 84])))


def _pk_ref() -> list[dict]:
    return sorted(data()["pk_ref"], key=lambda r: r["launch_date"])


STATUS_ORDER = ["Working", "Not confirmed", "Ended or inactive"]
STATUS_COLOUR = {"Working": T.PAKISTAN, "Not confirmed": "#8A97AD", "Ended or inactive": "#3A4B68"}


def pk_status(r: dict) -> str:
    """Working: in CelesTrak's active list. Not confirmed: not tracked there yet (new) or outside Earth orbit, so its state is unknown.
    Ended or inactive: re-entered, retired or reported inactive."""
    if r["status_2026"] == "Active":
        return "Working"
    if r["status_2026"] in ("Not yet in catalogue", "Lunar orbit"):
        return "Not confirmed"
    return "Ended or inactive"


def pk_launches() -> go.Figure:
    """Every Pakistani satellite by launch date, marked by status."""
    ref = _pk_ref()
    names = [r["name"] for r in ref]
    style = {"Working": dict(symbol="circle", color=T.PAKISTAN, line=dict(color=T.PAKISTAN, width=2)),
             "Not confirmed": dict(symbol="circle-open-dot", color="#8A97AD", line=dict(color="#8A97AD", width=2)),
             "Ended or inactive": dict(symbol="circle-open", color=T.PAKISTAN, line=dict(color=T.PAKISTAN, width=2))}
    tr = []
    for st in STATUS_ORDER:
        rr = [r for r in ref if pk_status(r) == st]
        tr.append(go.Scatter(x=[r["launch_date"] for r in rr], y=[r["name"] for r in rr], mode="markers", name=st, marker=dict(size=10, **style[st]),
                             customdata=[[r["mission"], r["status_2026"], r["rocket"]] for r in rr],
                             hovertemplate="<b>%{y}</b> · %{x|%b %Y}<br>%{customdata[0]}<br>%{customdata[2]}<br>Status: %{customdata[1]}<extra></extra>"))
    return fig(tr, showlegend=True, legend=dict(x=0, y=1.02, yanchor="bottom", font=dict(size=11)),
               margin=dict(l=8, r=8, t=28, b=0),
               xaxis=dict(type="date", range=["1988-01-01", "2026-12-31"], dtick="M60", tickformat="%Y", showgrid=False, title=dict(text="Launch year")),
               yaxis=dict(categoryorder="array", categoryarray=names[::-1], tickfont=dict(size=10, color=T.INK2), gridcolor="#14223A", title=dict(text="Satellite")),
               shapes=[dict(type="rect", x0="2024-12-15", x1="2026-06-01", yref="paper", y0=0, y1=1, fillcolor=T.rgba(T.PAKISTAN, 0.08), line=dict(width=0), layer="below")],
               annotations=[dict(x="2024-12-15", y=1, yref="paper", xanchor="right", yanchor="bottom", text="6 since 2025 ▸", showarrow=False,
                                 font=dict(size=11, color=T.PAKISTAN))])


def pk_fleet() -> go.Figure:
    """Pakistan's own satellites by role, split by status: working, not confirmed, ended or inactive."""
    ref = _pk_ref()
    roles = ["Earth observation", "Communications", "Technology", "Student", "Science"]
    tr = []
    for st in STATUS_ORDER:
        cnt = [sum(1 for r in ref if r["role"] == ro and pk_status(r) == st) for ro in roles]
        who = ["<br>".join(f"{r['name']} ({r['status_2026'].lower()})" for r in ref if r["role"] == ro and pk_status(r) == st) for ro in roles]
        tr.append(go.Bar(orientation="h", y=roles, x=cnt, name=st, marker=dict(color=STATUS_COLOUR[st], line=dict(color=T.PANEL, width=1)),
                         text=[v or "" for v in cnt], textposition="inside", textfont=dict(color="#07202A" if st != "Ended or inactive" else T.INK, size=12),
                         customdata=who, hovertemplate=f"<b>%{{y}}</b>, {st.lower()}: %{{x}}<br>%{{customdata}}<extra></extra>"))
    return fig(tr,
               barmode="stack", bargap=0.35, showlegend=True, legend=dict(x=1, xanchor="right", y=1.02, yanchor="bottom", traceorder="normal", font=dict(size=11)),
        margin=dict(l=8, r=8, t=26, b=0), xaxis=dict(title=dict(text="Number of satellites"), dtick=1, range=[0, 6.4]),
        yaxis=dict(title=dict(text="Role"), autorange="reversed", showgrid=False))


def pk_overhead() -> go.Figure:
    O = data()["pk_overhead"]
    labels = [k.replace("China (Guowang, Qianfan)", "China").replace("All other operators", "Others") for k in O]
    total = sum(O.values())
    return fig([go.Pie(hole=0.66, domain=dict(x=[0.02, 0.6], y=[0.02, 0.98]), labels=labels, values=list(O.values()), sort=False, direction="clockwise",
                       marker=dict(colors=T.SERIES, line=dict(color=T.PANEL, width=2)), textinfo="none",
                       hovertemplate="%{label}: %{value:.1f} on average (%{percent})<extra></extra>")],
               showlegend=True, legend=dict(orientation="v", x=0.68, xanchor="left", y=0.5, yanchor="middle", font=dict(size=12)),
               margin=dict(l=0, r=0, t=0, b=0),
               annotations=[dict(text=f"<b style='font-size:22px'>{total:.1f}</b><br><span style='font-size:10px'>overhead now</span>", x=0.3, y=0.5,
                                 xref="paper", yref="paper", showarrow=False, font=dict(color=T.INK, family="Space Grotesk"))])


# ============================================================ 4 CROWDING

def orbit_rings() -> go.Figure:
    """Each ring is a 25 km altitude band; brighter means more working satellites. Animated by launch year.
    A second trace (hidden until the card's Debris switch) shows tracked debris per 50 km band, in the debris colour."""
    sb = data()["shells_by_year"]
    bins = [b for b in sb["bins"] if b < 1300]
    totals = lambda fr: [sum(fr["counts"][g][k] for g in sb["groups"]) for k in range(len(bins))]
    mx = max(totals(sb["frames"][-1]))
    scale = [[0, "#101B30"], [0.02, "#123A63"], [0.15, "#1B64BE"], [0.45, T.BLUE], [0.75, "#7FD8F2"], [1, "#E7F9FF"]]

    def ring(fr):
        tot = totals(fr)
        return [go.Barpolar(theta=[180] * len(bins), width=[360] * len(bins), base=bins, r=[sb["bin_km"] * 0.92] * len(bins),
                            marker=dict(color=tot, cmin=0, cmax=mx, colorscale=scale, line=dict(width=0), showscale=False),
                            customdata=[[b, b + sb["bin_km"], t] for b, t in zip(bins, tot)],
                            hovertemplate="%{customdata[0]}–%{customdata[1]} km<br>%{customdata[2]:,} working satellites<extra></extra>")]

    ds = [r for r in data()["debris_shells"] if r["low"] < 1300]
    dmax = max(r["n"] for r in ds)
    dscale = [[0, "#101B30"], [0.02, "#0D3B3A"], [0.15, "#0B6B5E"], [0.45, T.TEAL], [0.75, "#6FE3C8"], [1, "#E6FFF8"]]
    debris = go.Barpolar(theta=[180] * len(ds), width=[360] * len(ds), base=[r["low"] for r in ds], r=[50 * 0.92] * len(ds), visible=False,
                         marker=dict(color=[r["n"] for r in ds], cmin=0, cmax=dmax, colorscale=dscale, line=dict(width=0), showscale=False),
                         customdata=[[r["low"], r["low"] + 50, r["n"]] for r in ds],
                         hovertemplate="%{customdata[0]}–%{customdata[1]} km<br>%{customdata[2]:,} pieces of debris<extra></extra>")
    years = [f["year"] for f in sb["frames"]]
    sat_hl = crowded_band(bins, totals(sb["frames"][-1]), sb["bin_km"])
    deb_hl = crowded_band([r["low"] for r in ds], [r["n"] for r in ds], 50)
    hl = _band_marks(sat_hl, "working satellites", T.ACCENT, True) + _band_marks(deb_hl, "pieces of debris", "#6FE3C8", False)
    return fig(ring(sb["frames"][-1]) + [debris] + hl,
               frames=[go.Frame(name=str(f["year"]), data=ring(f), traces=[0]) for f in sb["frames"]],
               margin=dict(l=8, r=8, t=6, b=6, autoexpand=False),
               polar=dict(bgcolor="rgba(0,0,0,0)", hole=0.22, domain=dict(x=[0.3, 1], y=[0, 1]),
                          radialaxis=dict(range=[150, 1250], tickvals=[550, 800, 1200], ticktext=["550 km", "800 km", "1,200 km altitude"],
                                          tickfont=dict(size=10, color=T.INK3),
                                          gridcolor="#16243D", linecolor="rgba(0,0,0,0)", angle=90, tickangle=90),
                          angularaxis=dict(visible=False)),
               annotations=[dict(text="Earth", x=0.65, y=0.5, xref="paper", yref="paper", showarrow=False, font=dict(size=12, color=T.INK3)),
                            _band_note(sat_hl, "working satellites", T.ACCENT, True), _band_note(deb_hl, "pieces of debris", "#6FE3C8", False)],
               **_corner_player(T.player(320, years, "Launched by ")))


def _corner_player(pl: dict) -> dict:
    """Play button and year slider in the empty bottom-left corner, so the rings can use the card's full height."""
    pl["updatemenus"][0].update(y=0, yanchor="bottom", pad=dict(t=0, b=0))
    pl["sliders"][0].update(x=0.1, len=0.24, y=0, yanchor="bottom", pad=dict(t=0, b=4))
    return pl


def crowded_band(lows: list, counts: list, width: int) -> dict:
    """The busiest band, widened to its neighbours while they hold at least half as many: the heights the audience should look at."""
    k = counts.index(max(counts))
    a = b = k
    while a > 0 and counts[a - 1] >= counts[k] / 2:
        a -= 1
    while b < len(counts) - 1 and counts[b + 1] >= counts[k] / 2:
        b += 1
    v = sum(counts[a:b + 1])
    return dict(low=lows[a], high=lows[b] + width, n=v, share=v / sum(counts))


def _band_marks(band: dict, unit: str, colour: str, visible: bool) -> list:
    """Two bright circles around the crowded band, and a label beside it (one trace each, so the Satellites / Debris switch can show them)."""
    th = list(range(0, 361, 3))
    edge = go.Scatterpolar(r=[band["low"]] * len(th) + [None] + [band["high"]] * len(th), theta=th + [None] + th, mode="lines",
                           line=dict(color=colour, width=2, dash="dot"), hoverinfo="skip", visible=visible)
    return [edge]


def _band_note(band: dict, unit: str, colour: str, visible: bool) -> dict:
    """The label for the crowded band, in the chart's top-left corner, clear of the rings and the altitude labels."""
    return dict(x=0, y=1, xref="paper", yref="paper", xanchor="left", yanchor="top", align="left", showarrow=False, visible=visible,
                text=f"<span style='color:{colour}'>┅</span> <b>Most crowded: {band['low']}–{band['high']} km</b>"
                     f"<br>{n(band['n'])} {unit}, {band['share'] * 100:.0f}% of all",
                font=dict(size=14, color=T.INK), bgcolor=T.rgba(T.BG, 0.8), bordercolor=colour, borderwidth=1, borderpad=6)


def object_types() -> go.Figure:
    p = data()["population"][-1]
    order = ["Unknown", "Rocket body", "Debris", "Payload"]
    return fig([go.Bar(orientation="h", y=[t], x=[p[t]], name=t, marker=dict(color=T.TYPE_COLOUR[t], cornerradius=4),
                       text=[f"{n(p[t])}  ·  {p[t] / p['total'] * 100:.1f}%"], textposition="outside", cliponaxis=False,
                       textfont=dict(color=T.INK, size=12), hovertemplate=f"{t}: %{{x:,}} objects<extra></extra>") for t in order],
               barmode="relative", bargap=0.35, margin=dict(l=0, r=110, t=4, b=4),
               xaxis=dict(range=[0, p["Payload"] * 1.02], tickformat="~s", title=dict(text="Number of objects in orbit")),
               yaxis=dict(tickfont=dict(size=12, color=T.INK), title=dict(text="Object type")))


def net_growth() -> go.Figure:
    d = data()
    fl = [r for r in d["flows"] if r["year"] >= 2020]
    base = next(r for r in d["flows"] if r["year"] == 2019)["in_orbit"]
    total = d["population"][-1]["total"]
    return fig([go.Waterfall(orientation="v", measure=["absolute"] + ["relative"] * len(fl) + ["total"],
                             x=["End 2019"] + [str(r["year"]) for r in fl] + ["Now"], y=[base] + [r["net"] for r in fl] + [0],
                             connector=dict(line=dict(color="#2A3C5C", width=1)), increasing=dict(marker=dict(color=T.ORANGE)),
                             totals=dict(marker=dict(color=T.BLUE)), text=[""] + [f"+{n(r['net'])}" for r in fl] + [n(total)],
                             textposition="outside", textfont=dict(size=10, color=T.INK2), cliponaxis=False,
                             hovertemplate="%{x}: %{y:,}<extra></extra>")],
               margin=dict(l=8, r=0, t=22, b=0), yaxis=dict(range=[20000, 37500], tickformat="~s", title=dict(text="Objects in orbit")),
               xaxis=dict(type="category", tickfont=dict(size=10), title=dict(text="Year")))


# ============================================================ 5 ATMOSPHERE

def reentry_heat() -> go.Figure:
    """Counted re-entries each year by object type (CelesTrak decay dates), stacked, in the same type colours as the crowding page.
    These are counts, not estimates. 2026 is part of a year, so it is drawn lighter."""
    re_ = [r for r in data()["reentries"] if r["year"] >= 1990]
    types = ["Payload", "Rocket body", "Debris", "Unknown"]
    last = re_[-1]["year"]
    tr = [go.Bar(x=[r["year"] for r in re_], y=[r[t] for r in re_], name=t,
                 marker=dict(color=T.TYPE_COLOUR[t], opacity=[0.45 if r["year"] == last else 1 for r in re_], line=dict(width=0)),
                 hovertemplate=f"{t}, %{{x}}: %{{y:,}} re-entries<extra>counted</extra>") for t in types]
    y25 = next(r for r in re_ if r["year"] == 2025)
    top = max(r["total"] for r in re_) * 1.18
    return fig(tr, barmode="stack", bargap=0.2, showlegend=True, legend=dict(traceorder="normal"), margin=dict(l=8, r=8, t=30, b=0),
               xaxis=dict(dtick=5, showgrid=False, title=dict(text="Year")),
               yaxis=dict(range=[0, top], tickformat="~s", title=dict(text="Objects re-entering per year (counted)")),
               shapes=[dict(type="line", x0=2018.5, x1=2018.5, yref="paper", y0=0, y1=1, line=dict(color=T.ACCENT, width=1.2, dash="dot"))],
               annotations=[dict(x=2018.5, y=0.97, yref="paper", text="Starlink era ▸", showarrow=False, xanchor="right", yanchor="top", xshift=-4,
                                 font=dict(size=12, color=T.ACCENT)),
                            dict(x=2025, y=y25["total"], text=f"<b>{n(y25['total'])}</b> in 2025", showarrow=True, arrowhead=0, arrowcolor=T.INK3,
                                 ax=0, ay=-110, font=dict(size=14, color=T.INK), bgcolor=T.rgba(T.BG, 0.75))])


def _band(x, lo, hi, colour) -> go.Scatter:
    return go.Scatter(x=list(x) + list(x)[::-1], y=list(hi) + list(lo)[::-1], mode="lines", fill="toself", fillcolor=T.rgba(colour, 0.18),
                      line=dict(width=0), hoverinfo="skip")


def alumina_total() -> go.Figure:
    al = [r for r in data()["al2o3"] if r["year"] >= 2000]
    xs = [r["year"] for r in al]

    def run(k):
        t, out = 0.0, []
        for r in al:
            t += r[k]
            out.append(t)
        return out

    lo, mid, hi = run("al2o3_low_t"), run("al2o3_mid_t"), run("al2o3_high_t")
    return fig([_band(xs, lo, hi, T.ORANGE),
                go.Scatter(x=xs, y=mid, mode="lines", line=dict(color=T.ORANGE, width=2.4), customdata=[[a, b] for a, b in zip(lo, hi)],
                           hovertemplate="By %{x}: %{y:,.0f} t (%{customdata[0]:,.0f}–%{customdata[1]:,.0f})<extra></extra>")],
               margin=dict(l=8, r=8, t=8, b=0), xaxis=dict(dtick=5, showgrid=False, title=dict(text="Year")), yaxis=dict(rangemode="tozero", title=dict(text="Tonnes since 2000")),
               annotations=[dict(x=xs[-1], y=mid[-1], text=f"≈ {n(mid[-1])} t", showarrow=False, xanchor="right", yanchor="bottom",
                                 font=dict(size=13, color=T.INK))])


def alumina_year() -> go.Figure:
    al = data()["al2o3"]
    x = [r["year"] for r in al]
    return fig([_band(x, [r["al2o3_low_t"] for r in al], [r["al2o3_high_t"] for r in al], T.ORANGE),
                go.Scatter(x=x, y=[r["al2o3_mid_t"] for r in al], mode="lines", line=dict(color=T.ORANGE, width=2.4, shape="spline", dash="dash"),
                           customdata=[[r["al2o3_low_t"], r["al2o3_high_t"]] for r in al], name="Central estimate",
                           hovertemplate="%{x}: about %{y:.0f} t (range %{customdata[0]:.0f}–%{customdata[1]:.0f})<extra>estimate</extra>")],
               margin=dict(l=8, r=8, t=8, b=0), hovermode="x", xaxis=dict(range=[2000, x[-1]], dtick=5, showgrid=False, title=dict(text="Year")),
               yaxis=dict(rangemode="tozero", title=dict(text="Estimated tonnes per year")),
               annotations=[dict(x=0.02, y=0.98, xref="paper", yref="paper", xanchor="left", yanchor="top", align="left", showarrow=False,
                                 text="ESTIMATE, not a measurement<br><span style='font-size:11px'>dashed line: central value · band: low to high</span>",
                                 font=dict(size=12, color=T.ORANGE), bgcolor=T.rgba(T.BG, 0.7))])


def starlink_share() -> go.Figure:
    sl = [r for r in data()["al2o3"] if r["year"] >= 2019]
    sh = [r["starlink_reentries"] / r["payload_reentries"] * 100 if r["payload_reentries"] else 0 for r in sl]
    return fig([go.Scatter(x=[r["year"] for r in sl], y=sh, mode="lines+markers+text", line=dict(color=T.BLUE, width=2.4), marker=dict(size=7),
                           text=[f"{v:.0f}%" for v in sh], textposition="top center", textfont=dict(size=11, color=T.INK),
                           customdata=[[r["starlink_reentries"], r["payload_reentries"]] for r in sl],
                           hovertemplate="%{x}: %{customdata[0]:,} of %{customdata[1]:,} payload re-entries<extra></extra>")],
               margin=dict(l=8, r=8, t=16, b=0), xaxis=dict(dtick=1, showgrid=False, title=dict(text="Year")),
               yaxis=dict(range=[0, 100], ticksuffix="%", title=dict(text="Share of payload re-entries")))


# ============================================================ 6 FUTURE

def forecast() -> go.Figure:
    """Observed objects in orbit, then the Holt forecast to 2041 with its 95% range.
    The figure opens at today (forecast hidden); the card's Reveal button plays the frames, which draw the forecast year by year."""
    fc = data()["forecast"]
    half = len(fc["band_x"]) // 2
    upper_x, upper_y = fc["band_x"][:half], fc["band_y"][:half]
    lower_x, lower_y = fc["band_x"][half:], fc["band_y"][half:]
    today_x, today_y = fc["obs_x"][-1], fc["obs_y"][-1]

    def traces(k: int):
        return [go.Scatter(x=fc["obs_x"], y=fc["obs_y"], mode="lines", line=dict(color=T.INK, width=2.6), name="Observed",
                           hovertemplate="%{x}: %{y:,}<extra>observed</extra>"),
                go.Scatter(x=upper_x[:k] + lower_x[half - k:], y=upper_y[:k] + lower_y[half - k:], mode="lines", fill="toself",
                           fillcolor=T.rgba(T.ACCENT, 0.16), line=dict(width=0), name="95% range", hoverinfo="skip"),
                go.Scatter(x=fc["x"][:k], y=fc["y"][:k], mode="lines", line=dict(color=T.ACCENT, width=3, dash="dash"), name="Forecast",
                           hovertemplate="%{x}: %{y:,}<extra>forecast</extra>")]

    last = fc["y"][-1]
    today = dict(x=today_x, y=today_y, text=f"<b>Today</b><br>{n(today_y)}", showarrow=True, arrowhead=0, arrowcolor=T.INK3, ax=-46, ay=-46,
                 font=dict(size=14, color=T.INK), align="right")
    future = dict(x=fc["x"][-1], y=last, text=f"<b>2041</b><br>≈ {n(round(last / 100) * 100)}", showarrow=False, xanchor="left", xshift=8,
                  font=dict(size=14, color=T.ACCENT), align="left")
    frames = [go.Frame(name=str(x), data=traces(k + 1), layout=dict(annotations=[today] + ([future] if k == len(fc["x"]) - 1 else [])))
              for k, x in enumerate(fc["x"])]
    return fig(traces(1), frames=frames,
               showlegend=True, margin=dict(l=0, r=84, t=28, b=0), hovermode="x unified",
               xaxis=dict(range=[1990, 2041.5], showgrid=False, title=dict(text="Year")),
               yaxis=dict(range=[0, max(fc["band_y"]) * 1.05], tickformat="~s", title=dict(text="Objects in orbit")),
               shapes=[dict(type="line", x0=today_x, x1=today_x, yref="paper", y0=0, y1=1, line=dict(color=T.INK3, width=1, dash="dot"))],
               annotations=[today])


def forecast_numbers() -> dict:
    """The numbers the Reveal panel shows next to the forecast: today, 2041 and the 95% range in 2041."""
    fc = data()["forecast"]
    half = len(fc["band_x"]) // 2
    return dict(today=fc["obs_y"][-1], future=fc["y"][-1], high=fc["band_y"][half - 1], low=fc["band_y"][half], year=fc["x"][-1])


def capacity_gauge() -> go.Figure:
    """Loss of safe orbital capacity, 200 to 1,000 km, by 2100 under high emissions (Parker and Linares, MIT 2025)."""
    return fig([go.Indicator(mode="gauge", value=66,
                             gauge=dict(shape="angular", axis=dict(range=[0, 100], ticksuffix="%", tickfont=dict(size=10, color=T.INK3), tickcolor=T.LINE),
                                        bar=dict(color="rgba(0,0,0,0)"), bgcolor="#1E2D47", borderwidth=0,
                                        steps=[dict(range=[0, 50], color=T.ORANGE), dict(range=[50, 66], color=T.rgba(T.ORANGE, 0.45))],
                                        threshold=dict(line=dict(color=T.INK, width=2), thickness=0.8, value=50)))],
               margin=dict(l=32, r=40, t=16, b=8),
               annotations=[dict(text="<b style='font-size:28px'>50–66%</b><br>of safe capacity lost by 2100", x=0.5, y=0.12, xref="paper", yref="paper",
                                 showarrow=False, font=dict(color=T.INK, family="Space Grotesk", size=12))])


def breakups() -> go.Figure:
    ev = data()["top_debris"]
    return fig([go.Treemap(labels=[e["parent_name"] for e in ev], parents=[""] * len(ev), values=[e["debris_pieces"] for e in ev], branchvalues="remainder",
                           marker=dict(colors=[e["debris_in_orbit"] / e["debris_pieces"] for e in ev], colorscale=[[0, "#123A63"], [1, T.TEAL]], cmin=0, cmax=1,
                                       line=dict(color=T.PANEL, width=2), pad=dict(t=0, l=0, r=0, b=0), showscale=True,
                                       colorbar=dict(thickness=8, len=0.72, y=0.42, yanchor="middle", outlinewidth=0, tickformat=".0%", tickfont=dict(size=10, color=T.INK3),
                                                     title=dict(text="still up", side="top", font=dict(size=10, color=T.INK3)))),
                           customdata=[[e["debris_in_orbit"], e["parent_owner"]] for e in ev], texttemplate="<b>%{label}</b><br>%{value:,}",
                           textfont=dict(color=T.INK, size=11), pathbar=dict(visible=False), root=dict(color="rgba(0,0,0,0)"),
                           hovertemplate="<b>%{label}</b> (%{customdata[1]})<br>%{value:,} fragments · %{customdata[0]:,} still in orbit<extra></extra>")],
               margin=dict(l=0, r=0, t=0, b=0))


FIGURES = {f.__name__: f for f in [
    globe_base, sat_types, owners, then_now,
    cable_map, internet_split, traffic,
    pk_map_base, pk_launches, pk_fleet, pk_overhead,
    orbit_rings, object_types, net_growth,
    reentry_heat, alumina_total, alumina_year, starlink_share,
    forecast, capacity_gauge, breakups,
]}


def build(fid: str) -> go.Figure:
    return FIGURES[fid]()
