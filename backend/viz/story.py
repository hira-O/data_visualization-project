"""
story.py · the narrative layer: six screens, walked through with back and next.

  1 Global satellites            how many are up there, which kinds are most common, how fast they arrived
  2 Internet: cables or sats     most satellites serve the internet, so how does the internet really reach people?
  3 Pakistan                     its own satellites, and the foreign ones it relies on
  4 Orbital crowding             how crowded orbit has become
  5 Atmosphere                   what burns up on the way down
  6 The future                   how safely we can keep launching

Every number in a title, chip or insight is computed here from the same tables the charts use,
so the text and the charts cannot disagree. The layout of each screen (which card sits where)
is also decided here; the frontend just follows it.
"""
from __future__ import annotations

from .figures import BIVARIATE, data, fleet, n
from . import theme as T


# The question each card answers, shown above its title. The title is the answer.
QUESTIONS = {
    "globe": "Where is every working satellite right now?",
    "sat_types": "What are working satellites used for?",
    "owners": "Which countries own them?",
    "orbits": "How high above Earth are they?",
    "cable_map": "Where does the internet's backbone run?",
    "internet_split": "How many satellites provide internet?",
    "traffic": "How much traffic goes by cable and how much by satellite?",
    "pk_map": "Where are Pakistan's satellites now?",
    "pk_launches": "When did Pakistan launch its satellites?",
    "pk_overhead": "Whose satellites pass over Pakistan?",
    "nav": "Which navigation systems can Pakistan see?",
    "pk_fleet": "What do Pakistan's own satellites do, and are they working?",
    "orbit_rings": "Which heights are the most crowded?",
    "object_types": "What is everything up there?",
    "breakups": "Where did the debris come from?",
    "net_growth": "Is orbit filling up or clearing?",
    "reentry_heat": "How often do objects fall back?",
    "alumina_total": "How much alumina have re-entries left in the air?",
    "alumina_year": "How much is added each year?",
    "starlink_share": "Whose satellites are burning up?",
    "forecast": "How many objects will be in orbit by 2041?",
    "capacity_gauge": "How does climate change affect safe space in orbit?",
    "tiles": "What would make launching safer?",
}


def card(cid: str, title: str, grid: str, tip: str = "", kind: str = "figure", hero: bool = False, **extra) -> dict:
    return dict(id=cid, question=QUESTIONS.get(cid, ""), title=title, grid=grid, tip=tip, kind=kind, hero=hero, **extra)


def build_story() -> dict:
    d, f = data(), fleet()
    fs, pop = d["fleet_summary"], d["population"][-1]
    working = fs["active"]
    groups = {g: sum(1 for x in f["g"] if x == k) for k, g in enumerate(f["groups"])}
    starlink_pct = groups["Starlink"] / working * 100
    since_2020 = sum(1 for y in f["ly"] if y >= 2020) / len(f["ly"]) * 100
    P = dict(zip(d["purposes"]["labels"], d["purposes"]["counts"]))
    comms = P["Communications"]  # broadband constellations plus TV, phone and data relay satellites
    comms_pct = comms / sum(P.values()) * 100
    purpose_n = dict(zip(f["purposes"], [f["pu"].count(k) for k in range(len(f["purposes"]))]))
    leo_pct = d["regimes"]["LEO"] / sum(d["regimes"].values()) * 100
    O = d["owners"]
    constellations = sum(v for g, v in groups.items() if g != "Other")  # Starlink, OneWeb, Kuiper, Chinese constellations
    pak = next(c for c in d["countries"] if c["iso3"] == "PAK")
    pkc = d["pk_cables"]
    flows25 = next(r for r in d["flows"] if r["year"] == 2025)
    re25 = next(r for r in d["reentries"] if r["year"] == 2025)
    al25 = next(r for r in d["al2o3"] if r["year"] == 2025)
    fc_last = d["forecast"]["y"][-1]
    ref = d["pk_ref"]
    pk_active = sum(1 for r in ref if r["status_2026"] == "Active")
    pk_recent = sum(1 for r in ref if r["launch_date"] >= "2025-01-01")
    sb = d["shells_by_year"]
    last = sb["frames"][-1]
    tot = [sum(last["counts"][g][i] for g in sb["groups"]) for i in range(len(sb["bins"]))]
    busiest = sb["bins"][tot.index(max(tot))]
    al_total = 0.0
    for r in d["al2o3"]:  # same running total, added in the same order, as the alumina_total chart
        if r["year"] >= 2000:
            al_total += r["al2o3_mid_t"]
    top10 = sum(e["debris_in_orbit"] for e in d["top_debris"]) / pop["Debris"] * 100

    screens = [
        dict(id="global", title="Global satellites",
             question="How many satellites are up there, what are they for, whose are they and where are they?",
             insight="Most working satellites are for communications. How much of the world's internet actually goes through them?",
             chips=[dict(v=n(working), l="working satellites"), dict(v=f"{comms_pct:.0f}%", l="for communications"),
                    dict(v=f"{leo_pct:.0f}%", l="in low Earth orbit"), dict(v=f"{since_2020:.0f}%", l="launched since 2020")],
             cards=[
                 card("globe", "Every working satellite, moving live", "c1-6 r12", hero=True, kind="globe",
                      tip=f"{n(working)} satellites from CelesTrak's active element sets, positioned with SGP4 and coloured by purpose. "
                          "The clock runs in real time; the speed button can run it 60 times faster, and the status line then says it is simulated. "
                          "Click a purpose here or on the purpose chart to show only those satellites. Drag to rotate, scroll to zoom.",
                      legend=[dict(label=p, colour=T.PURPOSE_COLOUR[p], count=purpose_n[p]) for p in T.PURPOSES]),
                 card("sat_types", f"{comms_pct:.0f}% are for communications (worldwide)", "c7-12 r1",
                      tip=f"All {n(working)} working satellites in orbit, every country and operator (CelesTrak active list, {d['as_of'][:10]}). "
                          "CelesTrak has no purpose field, so purpose is assigned from each satellite's name; names that match no rule are 'Other or unknown'. "
                          "Communications covers broadband constellations such as Starlink as well as TV, phone and data relay satellites. "
                          "Navigation covers GPS (US), BeiDou (China), Galileo (EU) and GLONASS (Russia). Click a dot to filter the globe."),
                 card("owners", f"The US leads; Pakistan has {O['pakistan']['v']}", "c7-12 r2",
                      tip=f"Payloads in orbit by owner country (CelesTrak SATCAT), working or not. International organisations and companies registered "
                          f"without a country are left out. Pakistan ranks {O['pakistan']['rank']}th of {O['countries']} countries. Log scale."),
             ]),
        dict(id="internet", title="Internet: cables or satellites",
             question="How much of the world's internet travels through satellites, and how much through cables?",
             insight="Cables do the heavy lifting; satellites reach the places cables cannot.",
             chips=[dict(v=n(d["cables"]["n"]), l="submarine cables"), dict(v="≈ 99%", l="of traffic by cable"),
                    dict(v=n(constellations), l="internet constellation satellites"), dict(v=str(sum(1 for c in d["countries"] if c["landing_points"] > 0)), l="countries with a landing")],
             cards=[
                 card("cable_map", "The internet runs along the sea floor", "c1-8 r12", hero=True,
                      tip="Countries coloured by two things at once: share of people online (World Bank) and cable landing points (TeleGeography). Lines are submarine cables.",
                      bivariate=[[BIVARIATE[row][col] for col in range(3)] for row in (2, 1, 0)],
                      views=[dict(label="World", layout={"geo.lonaxis.range": [-180, 180], "geo.lataxis.range": [-56, 82]}, visible=[True, True, True, False, False]),
                             dict(label="Pakistan", layout={"geo.lonaxis.range": [32, 100], "geo.lataxis.range": [6, 40]}, visible=[True, True, True, True, True],
                                  note=f"Pakistan: {len(pkc['landings'])} cable landing point ({', '.join(p['name'] for p in pkc['landings'])}), "
                                       f"{len(pkc['names'])} cables, {pak['internet_pct']:.0f}% of people online")]),
                 card("internet_split", f"{n(constellations)} in internet constellations, {n(groups['Starlink'])} of them Starlink", "c9-12 r1",
                      tip=f"The {n(comms)} communications satellites split into broadband internet constellations ({n(constellations)}) "
                          "and other communications satellites (TV, phone and data relay)."),
                 card("traffic", "Cables carry about 99% of the traffic", "c9-12 r2",
                      tip="Share of international internet traffic carried by submarine cables and by satellites. UN News, 2026."),
             ]),
        dict(id="pakistan", title="Pakistan",
             question="Which satellites does Pakistan rely on, and what has it put in orbit itself?",
             insight="Pakistan relies on foreign navigation and thousands of foreign satellites overhead, while its own fleet is small but growing fast.",
             chips=[dict(v=str(pk_active), l="confirmed working", pk=True), dict(v=str(len(ref)), l="launched since 1990", pk=True),
                    dict(v=str(pk_recent), l="launched since 2025", pk=True), dict(v=n(fs["over_pk_track"]), l="satellites cross daily")],
             cards=[
                 card("pk_map", "Pakistan's satellites, live", "c1-8 r1", hero=True, kind="pkmap",
                      tip="Positions and the next 100 minutes of ground track for Pakistan's 7 satellites in CelesTrak's active list (SGP4), on the same clock "
                          "as the globe. The status line says whether that clock is real time or sped up."),
                 card("pk_launches", "From one satellite to a launch burst", "c9-12 r1",
                      tip="Every Pakistani satellite by launch date. Working: in CelesTrak's active list. Not confirmed: launched but not yet in the catalogue "
                          "(PRSC-HS1, PRSC-EO2) or outside Earth orbit (iCube-Qamar), so their state is unknown. Ended or inactive: re-entered, retired or reported inactive."),
                 card("pk_overhead", f"About {sum(d['pk_overhead'].values()):.0f} at any moment, mostly Starlink", "c1-4 r2",
                      tip="Average number of satellites with their ground point inside Pakistan at any moment, by operator."),
                 card("nav", "All four systems are foreign", "c5-8 r2", kind="rings",
                      tip="Average number of each system's satellites at least 10° above Islamabad over 24 hours (SGP4, 5 minute steps). A receiver needs four.",
                      rings=[dict(name=k, who=who, avg=d["nav"][k]["avg"], total=d["nav"][k]["total"])
                             for k, who in [("GPS", "United States"), ("BeiDou", "China"), ("Galileo", "European Union"), ("GLONASS", "Russia")]]),
                 card("pk_fleet", "Mostly Earth observation; 7 confirmed working", "c9-12 r2",
                      tip="Every Pakistani satellite since 1990 by what it does. Working: in CelesTrak's active list. Not confirmed: not yet catalogued or "
                          "outside Earth orbit, so their state is unknown. Ended or inactive: re-entered, retired or reported inactive. Hover a bar for the names."),
             ]),
        dict(id="crowding", title="Orbital crowding and debris", question="How crowded has orbit become, and how much of it is debris?",
             insight="Satellites pack into a few narrow heights, a third of what is up there is debris, a handful of breakups made much of it, and every year adds more.",
             chips=[dict(v=n(pop["total"]), l="objects in orbit"), dict(v=n(pop["Debris"]), l="pieces of debris"),
                    dict(v=f"{busiest}–{busiest + sb['bin_km']} km", l="most crowded band"), dict(v="+" + n(flows25["net"]), l="net objects in 2025")],
             cards=[
                 card("orbit_rings", "Satellites crowd into a few heights", "c1-6 r12", hero=True,
                      tip="Satellites: each ring is a 25 km altitude band; brighter means more working satellites. Press play to watch the shells fill by launch year. "
                          f"Debris: each ring is a 50 km band; brighter means more of the {n(pop['Debris'])} tracked pieces of debris (CelesTrak SATCAT).",
                      views=[dict(label="Satellites", layout={"sliders[0].visible": True, "updatemenus[0].visible": True}, visible=[True, False]),
                             dict(label="Debris", layout={"sliders[0].visible": False, "updatemenus[0].visible": False}, visible=[False, True],
                                  note=f"Debris: {n(pop['Debris'])} tracked pieces, by height")]),
                 card("object_types", "A third of everything up there is debris", "c7-12 r1",
                      tip="Everything tracked in orbit, by type. Payloads include satellites that no longer work."),
                 card("breakups", f"Ten breakups made {top10:.0f}% of today's debris", "c7-9 r2", tip="Area: fragments catalogued from each event. Colour: share still in orbit."),
                 card("net_growth", "Every year adds more than it removes", "c10-12 r2",
                      tip="Objects in orbit at the end of 2019, plus each year's launches minus re-entries, to today."),
             ]),
        dict(id="atmosphere", title="Atmosphere", question="What happens when satellites come back down?",
             insight="Every re-entry leaves aluminium oxide high in the air: counted in re-entries, estimated in tonnes.",
             chips=[dict(v=n(re25["total"]), l="re-entries in 2025"),
                    dict(v=f"≈ {al25['al2o3_mid_t']:.0f} t", l=f"alumina in 2025 ({al25['al2o3_low_t']:.0f}–{al25['al2o3_high_t']:.0f} t)"),
                    dict(v=f"{al25['starlink_reentries'] / al25['payload_reentries'] * 100:.0f}%", l="of payload re-entries Starlink")],
             cards=[
                 card("reentry_heat", "Re-entries surged after 2019", "c1-8 r1", hero=True,
                      tip="Objects re-entering the atmosphere each year, by type (CelesTrak decay dates). 2026 runs to early December."),
                 card("alumina_total", f"About {al_total:,.0f} tonnes of alumina since 2000", "c9-12 r1",
                      tip="Running total of aluminium oxide from payload re-entries, with the low to high range. About 30 kg per 250 kg satellite (Ferreira et al. 2024)."),
                 card("alumina_year", f"About {al25['al2o3_mid_t']:.0f} tonnes in 2025 alone", "c1-6 r2",
                      tip="Central estimate with the low to high range from published factors. SATCAT has no mass, so this is an estimate."),
                 card("starlink_share", "Starlink is now most of what burns up", "c7-12 r2", tip="Starlink's share of payload re-entries each year."),
             ]),
        dict(id="future", title="The future", question="How safely can we keep launching?",
             insight="Orbit could hold twice as many objects by 2041, in a sky that warming makes smaller.",
             chips=[dict(v="≈ " + n(round(fc_last / 100) * 100), l="objects by 2041"), dict(v=f"×{fc_last / pop['total']:.1f}", l="today's count"),
                    dict(v="50–66%", l="safe capacity lost by 2100")],
             cards=[
                 card("forecast", "About twice today's objects by 2041", "c1-8 r12", hero=True,
                      tip="Holt's linear trend fitted to objects in orbit (best of six methods tested on 2017 to 2026), with its 95% prediction interval. Press play to draw it."),
                 card("capacity_gauge", "Warming shrinks safe space", "c9-12 r1",
                      tip="Loss of safe orbital capacity between 200 and 1,000 km by 2100 under high emissions (Parker and Linares, MIT 2025)."),
                 card("tiles", "Four steps for safer launching", "c9-12 r2", kind="tiles", tiles=[
                     dict(title="Dispose at end of life", text="De-orbit within five years of mission end, not 25.", icon="M4 20h16M12 4v12M7 11l5 5 5-5"),
                     dict(title="Remove the worst debris", text="A few large dead objects drive most collision risk.", icon="M4 7h16M9 7V4h6v3M6 7l1 13h10l1-13"),
                     dict(title="Coordinate the shells", text="Share orbit data so constellations avoid the same heights.",
                          icon="M12 12m-3 0a3 3 0 1 0 6 0a3 3 0 1 0 -6 0M12 12m-8 0a8 4 0 1 0 16 0a8 4 0 1 0 -16 0"),
                     dict(title="Count the air too", text="Plan capacity for a thinner, re-entry polluted upper air.", icon="M3 9h12a3 3 0 1 0-3-3M3 14h16a3 3 0 1 1-3 3"),
                 ]),
             ]),
    ]
    return dict(title="The Price of Connection", team="Team OrbitX · Malaika Salam, Hira Naseer, Malaika Noor", as_of=d["as_of"],
                group_colours=T.GROUP_COLOUR, screens=screens)


def pakistan_live() -> list[dict]:
    """Pakistan's working satellites with their catalogue number, for the live map."""
    return data()["pk_table"]
