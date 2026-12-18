"""
export_static.py · writes every API response to web/public/api, so the dashboard also runs without
the Python server (presentation day backup, or a static host such as Vercel). Same paths as the API.

Run from the repo root:   python -m backend.export_static
"""
from __future__ import annotations

import json
import shutil
from pathlib import Path

from backend.viz import figures as FIG
from backend.viz.story import build_story, pakistan_live

OUT = Path(__file__).resolve().parents[1] / "web" / "public" / "api"


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    print(f"  {path.relative_to(OUT.parent.parent)}  {path.stat().st_size / 1024:,.0f} KB")


def main() -> None:
    if OUT.exists():
        shutil.rmtree(OUT)
    compact = lambda obj: json.dumps(obj, separators=(",", ":"), ensure_ascii=False)
    write(OUT / "story.json", compact(build_story()))
    write(OUT / "pakistan.json", compact(pakistan_live()))
    write(OUT / "fleet.json", compact(FIG.fleet()))
    for fid in FIG.FIGURES:
        write(OUT / "figures" / f"{fid}.json", FIG.build(fid).to_json())
    print(f"{len(FIG.FIGURES)} figures exported")


if __name__ == "__main__":
    main()
