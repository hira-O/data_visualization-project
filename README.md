# The Price of Connection

A data visualization project on satellites, submarine cables and what a connected world costs: a crowded orbit, a polluted upper atmosphere, and a gap between the countries that build satellites and the countries that watch them pass overhead.

**Team OrbitX:** Malaika Salam, Hira Naseer, Malaika Noor
**Course:** DS 360 Data Visualization, BSDS-F-24-A, Air University Islamabad

Python does all the data work and builds every chart. Next.js and React only place the charts on screen, in a dark mission control dashboard.

## The story: six screens, walked through with back and next

| # | Screen | Question | Finding |
| --- | --- | --- | --- |
| 1 | Global satellites | How many are up there, and which kinds are most common? | 16,927 working satellites; four in five serve internet and phone |
| 2 | Internet: cables or satellites | Does the internet mostly travel through satellites? | No: submarine cables carry about 99% of international traffic |
| 3 | Pakistan | What has Pakistan put in orbit, and what does it rely on? | 7 working satellites, 6 launched since 2025; navigation and overhead fleets are foreign |
| 4 | Orbital crowding | How crowded has orbit become? | 35,320 tracked objects, a third of them debris, packed into a few narrow heights |
| 5 | Atmosphere | What happens when satellites come back down? | 1,903 re-entries in 2025, about 73 tonnes of alumina, most of it Starlink |
| 6 | The future | How safely can we keep launching? | About 68,700 objects by 2041; warming could cut safe space by 50 to 66% |

There is no navbar. Each screen ends with back and next buttons that name the neighbouring sections, plus dots and the arrow keys.

Animations: a live 3D globe of every working satellite (SGP4), live ground tracks of Pakistan's satellites on the same clock, and play buttons on the launch history, the orbit shells and the 2041 forecast.

## Repository layout

```
notebooks/              stage 1   collect and clean the raw sources (Colab), write data/exports/
data/exports/           stage 1 output: cleaned tables as JSON
backend/pipeline/       stage 2   clean_validate.py (49 checks, SGP4 orbits), basemap.py,
                                  dashboard_data.py (gathers every number the six screens draw)
backend/data/team/      results from the team branch: satellite purpose, constellations,
                        Pakistan overhead and the Holt forecast
backend/viz/            stage 3   theme.py (dark theme and encoding rules), figures.py (every Plotly chart),
                                  story.py (screens, card layout, titles, KPI chips, insights)
backend/api/            stage 4   FastAPI service
backend/export_static.py          writes every API response to web/public/api
web/                    stage 5   Next.js + React dashboard
docs/                   pipeline log, data dictionary
```

## Run it

You need Python 3.10 or newer and Node.js 20 or newer.

**Quickest: the dashboard only.** Every chart is already exported into `web/public/api`.

```
cd web
npm install
npm run dev
```

Open http://localhost:3000.

**Full version, with the Python backend live** (two terminals, from the repo root):

```
pip install -r backend/requirements.txt
python -m backend.pipeline.dashboard_data
uvicorn backend.api.main:app --reload --port 8000
```

```
cd web
npm install
NEXT_PUBLIC_API_URL=http://localhost:8000/api npm run dev
```

On Windows PowerShell, start the frontend with `$env:NEXT_PUBLIC_API_URL="http://localhost:8000/api"; npm run dev`.

To rebuild everything from the cleaned tables: `python backend/pipeline/basemap.py`, `python backend/pipeline/clean_validate.py`, `python -m backend.pipeline.dashboard_data`, then `python -m backend.export_static`.

After changing a chart in `backend/viz/`, run `python -m backend.export_static` to refresh the copy in `web/public/api`.

**Static site** (for Vercel or any static host): `cd web && npm run export` writes the site to `web/out`.

## Chart design rules (backend/viz/theme.py)

1. The comparison that answers the card's question goes on position on a common scale.
2. Hue only for identity, in one fixed order: blue, orange, teal, amber, then grey for "other".
3. One hue from dark to light for ordered amounts (heatmap, orbit rings, treemap colour).
4. Focus and context: what the finding is about keeps its colour, the rest turns grey.
5. Pakistan is always green, and nothing else on a chart is green.
6. Cyan is for the interface and for highlights only.
7. 3D only where the third axis is real (the globe); animation only where time is the variable.

## Data sources

CelesTrak (active element sets and SATCAT), TeleGeography submarine cable map, World Bank internet use, UN News (share of traffic by cable), Ferreira et al. 2024 (alumina per re-entry), Parker and Linares, MIT 2025 (orbital capacity under warming), and a hand checked table of Pakistan's satellites in `backend/reference/pakistan_satellites.csv`.

