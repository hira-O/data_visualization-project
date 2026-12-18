"""
api/main.py · FastAPI service for the dashboard.

Run from the repo root:   uvicorn backend.api.main:app --reload --port 8000
Then start the frontend:  cd web && NEXT_PUBLIC_API_URL=http://localhost:8000/api npm run dev

Every response is built by Python: the figures by backend/viz/figures.py, the screens, text and KPIs by backend/viz/story.py.
"""
from __future__ import annotations

import json

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response

from backend.viz import figures as FIG
from backend.viz.story import build_story, pakistan_live

app = FastAPI(title="The Price of Connection API", version="2.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["GET"], allow_headers=["*"])

_cache: dict[str, str] = {}


def _json(payload) -> Response:
    return Response(content=payload if isinstance(payload, str) else json.dumps(payload, separators=(",", ":")), media_type="application/json")


@app.get("/api/story")
def story():
    return _json(build_story())


@app.get("/api/figures/{fid}")
def figure(fid: str):
    if fid not in FIG.FIGURES:
        raise HTTPException(404, f"unknown figure {fid}")
    if fid not in _cache:
        _cache[fid] = FIG.build(fid).to_json()
    return _json(_cache[fid])


@app.get("/api/fleet")
def fleet():
    return _json(FIG.fleet())


@app.get("/api/pakistan")
def pakistan():
    return _json(pakistan_live())


@app.get("/api/quality")
def quality():
    return _json((FIG.PROCESSED / "quality.json").read_text(encoding="utf-8"))


@app.get("/api/health")
def health():
    return {"ok": True, "figures": len(FIG.FIGURES)}
