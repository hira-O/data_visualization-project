"use client";
import { useCallback, useEffect, useMemo, useState } from "react";
import { getJSON } from "@/lib/api";
import type { Card as CardT, Screen, Story } from "@/lib/types";
import ActionTiles from "./ActionTiles";
import Consequences from "./Consequences";
import ForecastReveal from "./ForecastReveal";
import BivariateKey from "./BivariateKey";
import Card from "./Card";
import LiveGlobe from "./LiveGlobe";
import NavRings from "./NavRings";
import PakistanLive from "./PakistanLive";
import PlotlyFigure from "./PlotlyFigure";
import { setTheme, useTheme } from "@/lib/theme";

type Pick = { only: string | null; toggle: (label: string) => void };

function CardBody({ c, pick, onReveal }: { c: CardT; pick: Pick; onReveal: (on: boolean) => void }) {
  // memoised: a new object on every render restarted the globe (and its 17,000 orbit records) on each filter click
  const colours = useMemo(() => Object.fromEntries((c.legend ?? []).map((g) => [g.label, g.colour])), [c.legend]);
  const shown = c.legend?.find((g) => g.label === pick.only);
  switch (c.kind) {
    case "globe": return (
      <>
        <LiveGlobe colours={colours} only={pick.only} />
        {shown && (
          <div className="pick-note" style={{ "--c": shown.colour } as React.CSSProperties}>
            <i />Showing only <b>{shown.label}</b>: {shown.count.toLocaleString("en-US")} satellites
          </div>
        )}
      </>
    );
    case "pkmap": return <PakistanLive />;
    case "rings": return <NavRings rings={c.rings ?? []} />;
    case "tiles": return <ActionTiles tiles={c.tiles ?? []} />;
    case "forecast": return <ForecastReveal id={c.id} compare={c.compare!} onReveal={onReveal} />;
    case "consequences": return <Consequences items={c.items ?? []} />;
    default:
      return (
        <>
          <PlotlyFigure id={c.id} views={c.views} big={c.switch} onPick={c.id === "sat_types" ? pick.toggle : undefined}
            selected={c.id === "sat_types" ? pick.only : undefined} />
          {c.bivariate && <BivariateKey grid={c.bivariate} />}
        </>
      );
  }
}

/** The globe's filter: one button per purpose, in the purpose colours. The chosen one fills with its colour; the rest fade. */
function Legend({ items, pick }: { items: NonNullable<CardT["legend"]>; pick: Pick }) {
  return (
    <div className="legend" role="group" aria-label="Show one purpose on the globe">
      <span className="legend-l">Filter</span>
      <button className="lg all" aria-pressed={!pick.only} onClick={() => pick.only && pick.toggle(pick.only)}>All</button>
      {items.map((g) => (
        <button key={g.label} className="lg" aria-pressed={pick.only === g.label} data-dim={!!pick.only && pick.only !== g.label}
          style={{ "--c": g.colour } as React.CSSProperties} onClick={() => pick.toggle(g.label)}>
          <i />{g.label.replace(" (GPS and others)", "")}
        </button>
      ))}
    </div>
  );
}

/** Six screens walked through like a briefing: back and next buttons name the sections, arrow keys work too. */
export default function Dashboard() {
  const [story, setStory] = useState<Story | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [cur, setCur] = useState(0);
  const [only, setOnly] = useState<string | null>(null);
  const [revealed, setRevealed] = useState(false);
  const theme = useTheme();
  const pick: Pick = { only, toggle: (label) => setOnly((o) => (o === label ? null : label)) };

  useEffect(() => {
    getJSON<Story>("story").then((s) => {
      setStory(s);
      const k = s.screens.findIndex((x) => x.id === location.hash.slice(1));
      if (k >= 0) setCur(k);
    }).catch((e) => setErr(String(e?.message || e)));
  }, []);

  const go = useCallback((i: number) => {
    if (!story) return;
    const k = Math.max(0, Math.min(story.screens.length - 1, i));
    setCur(k);
    history.replaceState(null, "", "#" + story.screens[k].id);
  }, [story]);

  useEffect(() => {
    const key = (e: KeyboardEvent) => {
      if ((e.target as HTMLElement)?.closest?.("input, textarea, select")) return;
      if (e.key === "ArrowRight") go(cur + 1);
      if (e.key === "ArrowLeft") go(cur - 1);
    };
    const hash = () => { const k = story?.screens.findIndex((x) => x.id === location.hash.slice(1)) ?? -1; if (k >= 0) setCur(k); };
    addEventListener("keydown", key);
    addEventListener("hashchange", hash);
    return () => { removeEventListener("keydown", key); removeEventListener("hashchange", hash); };
  }, [cur, go, story]);

  if (!story) {
    return <div className="loading"><div><b>Loading the briefing</b><p>{err ? `Could not load: ${err}` : "Orbital data, maps and charts"}</p></div></div>;
  }

  const s: Screen = story.screens[cur];
  const prev = story.screens[cur - 1], next = story.screens[cur + 1];

  return (
    <div className="app">
      <header className="head">
        <div className="ttl">
          <div className="step">Section {cur + 1} of {story.screens.length}</div>
          <h1>{s.title}</h1>
          <p>{s.question}</p>
        </div>
        <div className="chips">
          {s.chips.map((c) => (
            <div key={c.l} className={`chip${c.pk ? " pk" : ""}${c.est ? " est" : ""}${c.reveal ? (revealed ? " revealed" : " hidden-v") : ""}`}>
              <b className="num">{c.reveal && revealed ? c.reveal : c.v}</b><span>{c.l}</span>
            </div>
          ))}
        </div>
        <button className="theme" onClick={() => setTheme(theme === "dark" ? "light" : "dark")} aria-label={`Switch to ${theme === "dark" ? "light" : "dark"} mode`}>
          {theme === "dark"
            ? <svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="4" /><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4" /></svg>
            : <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M20 14.5A8 8 0 0 1 9.5 4a8 8 0 1 0 10.5 10.5z" /></svg>}
          {theme === "dark" ? "Light mode" : "Dark mode"}
        </button>
      </header>

      <main className={s.layout ? `screen ${s.layout}` : "screen"} key={s.id}>
        {s.cards.map((c) => (
          <Card key={c.id} question={c.question} title={c.title} tip={c.tip} grid={c.grid} hero={c.hero} badge={c.badge}
            bleed={c.kind === "globe" || c.kind === "pkmap" || !!c.bivariate}
            head={c.legend && <Legend items={c.legend} pick={pick} />}>
            <CardBody c={c} pick={pick} onReveal={setRevealed} />
          </Card>
        ))}
      </main>

      <footer className="foot">
        <div className="side">
          <button className="nav" hidden={!prev} onClick={() => go(cur - 1)}>{prev && <><b>←</b> {prev.title}</>}</button>
        </div>
        <div className="mid">
          <p className="insight">{s.insight}</p>
          <div className="dots" role="tablist" aria-label="Sections">
            {story.screens.map((x, k) => (
              <button key={x.id} role="tab" aria-label={x.title} title={x.title} aria-current={k === cur} onClick={() => go(k)} />
            ))}
          </div>
        </div>
        <div className="side end">
          <button className="nav" hidden={!next} onClick={() => go(cur + 1)}>{next && <>{next.title} <b>→</b></>}</button>
        </div>
      </footer>
    </div>
  );
}
