"""
theme.py · the dark mission control look, and the encoding rules every chart follows.

Encoding rules
  1. The comparison that answers the card's question goes on position on a common scale.
  2. Hue only for identity, always in one fixed order: blue, orange, teal, amber, then grey for "other".
  3. One hue from dark to light for ordered amounts (heatmap, orbit rings, treemap colour).
  4. Focus and context: the thing the finding is about keeps its colour, the rest turns grey.
  5. Pakistan is always green, and nothing else on a chart is green.
  6. Cyan is for the interface and for highlights, never for a data category next to blue.
  7. 3D only where the third axis is real (the globe); animation only where time is the variable.
"""
from __future__ import annotations

import copy

# ---------------------------------------------------------------- palette
INK, INK2, INK3 = "#E7EEF8", "#A3B3CA", "#7487A3"
GRID, LINE, PANEL, BG = "#1B2A45", "#1F3050", "#101B30", "#070D1A"
ACCENT = "#3DD6F5"
PAKISTAN = "#3DDC84"
BLUE, ORANGE, TEAL, AMBER, GREY = "#338CED", "#E76624", "#00A888", "#D28E05", "#7D8796"
SERIES = [BLUE, ORANGE, TEAL, AMBER, GREY]

GROUPS = ["Starlink", "OneWeb", "Kuiper", "Chinese constellations", "Other"]
GROUP_COLOUR = dict(zip(GROUPS, SERIES))
PURPOSES = ["Communications", "Earth observation", "Navigation (GPS and others)", "Weather", "Other or unknown"]
PURPOSE_COLOUR = dict(zip(PURPOSES, SERIES))
TYPE_COLOUR = {"Payload": BLUE, "Rocket body": ORANGE, "Debris": TEAL, "Unknown": GREY}

# dark to light, one hue: used for every "how many" colour scale
SEQUENTIAL = [[0, "#0E1A30"], [0.08, "#123A63"], [0.3, "#1B64BE"], [0.6, "#338CED"], [0.85, "#7FD8F2"], [1, "#E7F9FF"]]


def rgba(hex_colour: str, alpha: float) -> str:
    h = hex_colour.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    return f"rgba({r},{g},{b},{alpha})"


AXIS = dict(gridcolor=GRID, zerolinecolor=LINE, linecolor=LINE, tickfont=dict(size=12, color=INK3),
            title=dict(font=dict(size=12, color=INK3), standoff=10), automargin=True)

BASE_LAYOUT = dict(
    template="none", paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
    font=dict(family="Inter, system-ui, sans-serif", color=INK2, size=13),
    margin=dict(l=0, r=8, t=8, b=0), xaxis=AXIS, yaxis=AXIS, showlegend=False,
    legend=dict(orientation="h", x=0, y=1.02, yanchor="bottom", font=dict(size=12, color=INK2), bgcolor="rgba(0,0,0,0)"),
    hoverlabel=dict(bgcolor="#0B1528", bordercolor="#2A3C5C", font=dict(color=INK, family="Inter", size=13)),
)

GEO_DARK = dict(bgcolor="rgba(0,0,0,0)", showframe=False, showland=True, landcolor="#16223A",
                showocean=True, oceancolor="rgba(0,0,0,0)", showcoastlines=False, showcountries=False)


def merge(a: dict, b: dict) -> dict:
    out = copy.deepcopy(a)
    for k, v in b.items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = merge(out[k], v)
        else:
            out[k] = copy.deepcopy(v)
    return out


def layout(**overrides) -> dict:
    return merge(BASE_LAYOUT, overrides)


def player(frame_ms: int, labels: list, prefix: str, play_label: str = "▶ Play") -> dict:
    """A play button and a year slider under the chart, for charts animated over time."""
    return dict(
        updatemenus=[dict(type="buttons", showactive=False, x=0, y=0, xanchor="left", yanchor="top", pad=dict(t=28), direction="left",
                          bgcolor="#0B1528", bordercolor=ACCENT, font=dict(color=INK, size=13),
                          buttons=[dict(label=play_label, method="animate",
                                        args=[None, dict(frame=dict(duration=frame_ms, redraw=True), transition=dict(duration=0),
                                                         fromcurrent=True, mode="immediate")])])],
        sliders=[dict(active=len(labels) - 1, x=0.16, len=0.84, y=0, yanchor="top", pad=dict(t=20), bgcolor=GRID, activebgcolor=ACCENT,
                      bordercolor=LINE, tickcolor="rgba(0,0,0,0)", ticklen=0, font=dict(size=1, color="rgba(0,0,0,0)"),
                      currentvalue=dict(prefix=prefix, xanchor="right", offset=6, font=dict(size=13, color=INK)),
                      steps=[dict(label=str(v), method="animate",
                                  args=[[str(v)], dict(mode="immediate", frame=dict(duration=0, redraw=True), transition=dict(duration=0))])
                             for v in labels])],
    )
