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

from .figures import BIVARIATE, data, fleet, forecast_numbers, n, ordinal
from . import theme as T


# The question each card answers, shown above its title. The title is the answer.
QUESTIONS = {
    "globe": "Where is every working satellite right now?",
    "sat_types": "What are working satellites used for?",
    "owners": "Which countries own them?",
    "orbits": "How high above Earth are they?",
    "cable_map": "Where does the internet's backbone run?",
    "internet_split": "How many satellites provide internet?",
    "traffic": "Cable or satellite: which carries the traffic?",
    "pk_map": "Where are Pakistan's satellites right now?",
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
    "alumina_year": "What do re-entries leave in the air?",
    "starlink_share": "Whose satellites are burning up?",
    "forecast": "How many objects will be in orbit by 2041?",
    "capacity_gauge": "How does climate change affect safe space in orbit?",
    "tiles": "What would make launching safer?",
    "then_now": "How fast has the number grown?",
    "consequences": "Why does it matter?",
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

    then_v = next(r["Payload"] for r in d["population"] if r["year"] == 2019)
    fcn = forecast_numbers()

    # At most three headline numbers per screen, so the charts, not the number cards, hold the eye.
    screens = [
        dict(id="global", title="Global satellites", layout="grid4 tall",
             question="How many satellites are up there, and what are they for?",
             insight="Most working satellites are for communications. Does the internet really travel through them?",
             chips=[dict(v=n(working), l="working satellites"), dict(v=f"{comms_pct:.0f}%", l="for communications"),
                    dict(v=f"×{pop['Payload'] / then_v:.1f}", l="more satellites in orbit than in 2019")],
             cards=[
                 card("globe", "Every working satellite, moving live", "c1-6 r1", hero=True, kind="globe",
                      tip=f"{n(working)} satellites from CelesTrak's active element sets, positioned with SGP4 and coloured by purpose. "
                          "Pick a purpose above the globe, or a dot on the purpose chart, to show only those satellites. Drag to rotate, scroll to zoom.",
                      legend=[dict(label=p, colour=T.PURPOSE_COLOUR[p], count=purpose_n[p]) for p in T.PURPOSES]),
                 card("owners", f"The US leads; Pakistan has {O['pakistan']['v']} in orbit", "c7-12 r1",
                      tip=f"Payloads in orbit by owner country (CelesTrak SATCAT), working or not. International organisations and companies registered "
                          f"without a country are left out. Pakistan ranks {ordinal(O['pakistan']['rank'])} of {O['countries']} countries. Log scale."),
                 card("then_now", f"From {n(then_v)} in 2019 to {n(pop['Payload'])} today", "c1-6 r2",
                      tip="Satellites (payloads, working or not) in orbit at the end of each year, CelesTrak SATCAT. Press play to watch the count grow."),
                 card("sat_types", f"{comms_pct:.0f}% are for communications", "c7-12 r2",
                      tip=f"All {n(working)} working satellites, every country and operator (CelesTrak active list, {d['as_of'][:10]}). "
                          "Purpose is assigned from each satellite's name; names that match no rule are 'Other or unknown'. Click a dot to filter the globe."),
             ]),
        dict(id="internet", title="Internet: cables or satellites",
             question="Does the world's internet travel through satellites or through cables?",
             insight="Cables do the heavy lifting; satellites reach the places cables cannot.",
             chips=[dict(v=n(d["cables"]["n"]), l="submarine cables"), dict(v="≈ 99%", l="of traffic by cable"),
                    dict(v=n(constellations), l="internet satellites")],
             cards=[
                 card("internet_split", f"{n(constellations)} internet satellites, {n(groups['Starlink'])} of them Starlink", "c1-4 r1",
                      tip=f"The {n(comms)} communications satellites split into broadband internet constellations ({n(constellations)}) "
                          "and other communications satellites (TV, phone and data relay). Many satellites, but about 1% of the traffic."),
                 card("traffic", "99 of every 100 bytes cross borders by cable", "c1-4 r2",
                      tip="Share of international internet traffic carried by submarine cables and by satellites. UN News, 2026. Each square is 1%."),
                 card("cable_map", f"{n(d['cables']['n'])} cables on the sea floor carry the internet", "c5-12 r12", hero=True,
                      tip="Bright lines are submarine cables (TeleGeography). Countries are coloured by share of people online (World Bank) "
                          "and cable landing points.",
                      bivariate=[[BIVARIATE[row][col] for col in range(3)] for row in (2, 1, 0)],
                      views=[dict(label="World", layout={"geo.lonaxis.range": [-180, 180], "geo.lataxis.range": [-56, 82]}, visible=[True, True, True, False, False]),
                             dict(label="Pakistan", layout={"geo.lonaxis.range": [32, 100], "geo.lataxis.range": [6, 40]}, visible=[True, True, True, True, True],
                                  note=f"Pakistan: {len(pkc['names'])} cables land at {', '.join(p['name'] for p in pkc['landings'])}; "
                                       f"{pak['internet_pct']:.0f}% of people online")]),
             ]),
        dict(id="pakistan", title="Pakistan",
             question="What has Pakistan put in orbit, and where are its satellites now?",
             insight="Pakistan's own fleet is small but growing fast, and it still relies on foreign navigation.",
             chips=[dict(v=str(pk_active), l="confirmed working", pk=True), dict(v=str(pk_recent), l="launched since 2025", pk=True),
                    dict(v=n(fs["over_pk_track"]), l="foreign satellites cross daily")],
             cards=[
                 card("pk_map", f"Pakistan's {pk_active} working satellites, live", "c1-8 r12", hero=True, kind="pkmap",
                      tip=f"Positions and the next 100 minutes of ground track for Pakistan's {pk_active} satellites in CelesTrak's active list (SGP4), "
                          "on the same clock as the globe. The numbered list matches the numbered dots."),
                 card("pk_launches", f"{len(ref)} launched, {pk_active} confirmed working", "c9-12 r1",
                      tip="Every Pakistani satellite by launch date. Working: in CelesTrak's active list. Not confirmed: launched but not yet in the catalogue "
                          "(PRSC-HS1, PRSC-EO2) or outside Earth orbit (iCube-Qamar). Ended or inactive: re-entered, retired or reported inactive."),
                 card("nav", "All four navigation systems are foreign", "c9-12 r2", kind="rings",
                      tip="Average number of each system's satellites at least 10° above Islamabad over 24 hours (SGP4, 5 minute steps). A receiver needs four.",
                      rings=[dict(name=k, who=who, avg=d["nav"][k]["avg"], total=d["nav"][k]["total"])
                             for k, who in [("GPS", "United States"), ("BeiDou", "China"), ("Galileo", "EU"), ("GLONASS", "Russia")]]),
             ]),
        dict(id="crowding", title="Orbital crowding and debris", layout="grid4", question="How crowded has orbit become, and how much of it is debris?",
             insight="Satellites pack into a few narrow heights, a third of what is up there is debris, and every year adds more.",
             chips=[dict(v=n(pop["total"]), l="objects in orbit"), dict(v=n(pop["Debris"]), l="pieces of debris"),
                    dict(v="+" + n(flows25["net"]), l="net objects in 2025")],
             cards=[
                 card("orbit_rings", "Satellites crowd into a few heights", "c1-6 r1", hero=True, switch=True,
                      tip="Each ring is an altitude band seen from above the pole; brighter means more objects. Satellites: 25 km bands of working satellites, "
                          f"press play to watch them fill by launch year. Debris: 50 km bands of the {n(pop['Debris'])} tracked pieces (CelesTrak SATCAT).",
                      views=[dict(label="Working satellites", colour=T.BLUE, layout={"sliders[0].visible": True, "updatemenus[0].visible": True,
                                                                         "annotations[1].visible": True, "annotations[2].visible": False},
                                  visible=[True, False, True, False]),
                             dict(label="Debris", colour=T.TEAL, layout={"sliders[0].visible": False, "updatemenus[0].visible": False,
                                                              "annotations[1].visible": False, "annotations[2].visible": True},
                                  visible=[False, True, False, True])]),
                 card("object_types", "A third of everything up there is debris", "c7-12 r1",
                      tip="Everything tracked in orbit, by type. Payloads include satellites that no longer work."),
                 card("breakups", f"Ten breakups made {top10:.0f}% of today's debris", "c1-6 r2", tip="Area: fragments catalogued from each event. Colour: share still in orbit."),
                 card("net_growth", "Every year adds more than it removes", "c7-12 r2",
                      tip="Objects in orbit at the end of 2019, plus each year's launches minus re-entries, to today."),
             ]),
        dict(id="atmosphere", title="Atmosphere", question="What happens when satellites come back down?",
             insight="Re-entries are counted; what they leave in the air is estimated.",
             chips=[dict(v=n(re25["total"]), l="re-entries in 2025 · counted"),
                    dict(v=f"{al25['starlink_reentries'] / al25['payload_reentries'] * 100:.0f}%", l="of satellite re-entries are Starlink"),
                    dict(v=f"≈ {al25['al2o3_mid_t']:.0f} t", l="alumina in 2025 · estimate", est=True)],
             cards=[
                 card("reentry_heat", "Re-entries surged after 2019", "c1-8 r12", hero=True, badge="Counted",
                      tip="Objects re-entering the atmosphere each year, by type (CelesTrak decay dates). These are counts. 2026 runs to early December."),
                 card("starlink_share", "Starlink is now most of what burns up", "c9-12 r1", badge="Counted",
                      tip="Starlink's share of payload (satellite) re-entries each year, counted from CelesTrak decay dates."),
                 card("alumina_year", f"About {al25['al2o3_mid_t']:.0f} t of alumina in 2025", "c9-12 r2", badge="Estimate",
                      tip="Not measured. SATCAT has no mass, so tonnes are estimated from re-entry counts with published factors "
                          f"(about 30 kg per 250 kg satellite, Ferreira et al. 2024). Since 2000 the central estimate adds up to about {al_total:,.0f} t."),
             ]),
        dict(id="future", title="The future", question="How safely can we keep launching?",
             insight="Twice the objects by 2041, in a sky that warming makes smaller. The choices are ours.",
             chips=[dict(v=n(fcn["today"]), l="objects in orbit today"), dict(v="?", l="objects by 2041 · forecast", reveal=f"≈ {n(round(fc_last / 100) * 100)}")],
             cards=[
                 card("forecast", "Today vs 2041", "c1-8 r12", hero=True, kind="forecast", badge="Forecast",
                      tip="Holt's linear trend fitted to objects in orbit (best of six methods tested on 2017 to 2026), with its 95% prediction interval.",
                      compare=dict(today=fcn["today"], future=round(fcn["future"] / 100) * 100, low=round(fcn["low"] / 1000) * 1000,
                                   high=round(fcn["high"] / 1000) * 1000, year=fcn["year"])),
                 card("consequences", "What that could mean", "c9-12 r1", kind="consequences", items=[
                     dict(v=f"×{fc_last / pop['total']:.1f}", t="more objects to track and dodge", s="forecast for 2041"),
                     dict(v="50–66%", t="less safe room in low orbit", s="by 2100 as warming thins the upper air (MIT 2025)"),
                     dict(v=n(re25["total"]), t="re-entries in 2025 alone", s="each one adds to the upper atmosphere"),
                 ]),
                 card("tiles", "Four steps for safer launching", "c9-12 r2", kind="tiles", tiles=[
                     dict(title="Dispose at end of life", text="De-orbit within 5 years, not 25.", icon="M4 20h16M12 4v12M7 11l5 5 5-5"),
                     dict(title="Remove the worst debris", text="Big dead objects drive most risk.", icon="M4 7h16M9 7V4h6v3M6 7l1 13h10l1-13"),
                     dict(title="Coordinate the shells", text="Share orbit data, avoid the same heights.",
                          icon="M12 12m-3 0a3 3 0 1 0 6 0a3 3 0 1 0 -6 0M12 12m-8 0a8 4 0 1 0 16 0a8 4 0 1 0 -16 0"),
                     dict(title="Count the air too", text="Plan for a thinner, polluted upper air.", icon="M3 9h12a3 3 0 1 0-3-3M3 14h16a3 3 0 1 1-3 3"),
                 ]),
             ]),
    ]
    return dict(title="The Price of Connection", team="Team OrbitX · Malaika Salam, Hira Naseer, Malaika Noor", as_of=d["as_of"],
                group_colours=T.GROUP_COLOUR, screens=screens)


def pakistan_live() -> list[dict]:
    """Pakistan's working satellites with their catalogue number, for the live map."""
    return data()["pk_table"]
