"use client";
import { useEffect, useRef, useState } from "react";
import { getJSON } from "@/lib/api";
import { loadPlotly, PLOT_CONFIG, release } from "@/lib/plotly";
import type { Fleet } from "@/lib/types";
import { themed, useTheme, type Theme } from "@/lib/theme";
import { clock, clockLabel, ecef, fleetRecords, satellite, setSpeed, tick } from "./orbit";

/** Python's globe (Earth, coasts, Pakistan) plus every working satellite, propagated with SGP4 in the browser. */
/** Satellites are coloured by purpose; `only` shows a single purpose (set from the legend or the purpose chart). */
export default function LiveGlobe({ colours, only }: { colours: Record<string, string>; only: string | null }) {
  const onlyRef = useRef(only);
  onlyRef.current = only;
  const theme = useTheme();
  const themeRef = useRef<Theme>(theme);
  themeRef.current = theme;
  const el = useRef<HTMLDivElement>(null);
  const [playing, setPlaying] = useState(clock.playing);
  const [far, setFar] = useState(false);
  const [fast, setFast] = useState(clock.speed !== 1);
  const [status, setStatus] = useState("Loading orbits");
  const farRef = useRef(far);
  const redraw = useRef<() => void>(() => {});

  useEffect(() => {
    let alive = true, timer: ReturnType<typeof setInterval> | undefined;
    const node = el.current;
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    Promise.all([loadPlotly(), getJSON<any>("figures/globe_base"), getJSON<Fleet>("fleet")]).then(([Plotly, base, F]) => {
      if (!alive || !node) return;
      const recs = fleetRecords(F);
      // built once: which satellites belong to each purpose, and their hover text (rebuilding 17,000 strings every tick caused lag)
      const byPurpose: number[][] = F.purposes.map(() => []);
      const text: string[] = new Array(recs.length);
      for (let i = 0; i < recs.length; i++) {
        if (!recs[i]) continue;
        byPurpose[F.pu[i]].push(i);
        text[i] = `${F.name[i]} · ${F.purposes[F.pu[i]]} · ${F.alt[i].toLocaleString()} km`;
      }
      // eslint-disable-next-line @typescript-eslint/no-explicit-any
      const looks: Partial<Record<Theme, any>> = {};
      const frame = () => {
        const look = (looks[themeRef.current] ??= themed(base, themeRef.current));
        const date = tick(), gm = satellite.gstime(date);
        const sel = onlyRef.current;
        // only the purposes on show are propagated, so a filtered globe is also a faster one
        const sats = F.purposes.map((p, k) => {
          const o = { x: [] as number[], y: [] as number[], z: [] as number[], t: [] as string[] };
          const on = !sel || sel === p;
          if (on) for (const i of byPurpose[k]) {
            const e = ecef(recs[i]!, date, gm);
            if (!e) continue;
            o.x.push(e.x); o.y.push(e.y); o.z.push(e.z); o.t.push(text[i]);
          }
          return { type: "scatter3d", mode: "markers", x: o.x, y: o.y, z: o.z, text: o.t, hovertemplate: "%{text}<extra></extra>", visible: on,
            marker: { size: sel ? 3.2 : k === 0 ? 1.6 : 2.4, color: colours[p], opacity: 0.95 } };
        });
        const r = farRef.current ? 45000 : 9400, ax = { visible: false, range: [-r, r] };
        const layout = { ...look.layout, scene: { ...look.layout.scene, xaxis: ax, yaxis: ax, zaxis: ax } };
        Plotly.react(node, [...look.data, ...sats], layout, PLOT_CONFIG);
        setStatus(clockLabel(date));
      };
      redraw.current = frame;
      frame();
      // while the audience drags or zooms the globe, hold the satellites still so the camera moves smoothly
      let dragging = 0;
      // eslint-disable-next-line @typescript-eslint/no-explicit-any
      (node as any).on?.("plotly_relayouting", () => { dragging = performance.now(); });
      timer = setInterval(() => { if (!document.hidden && performance.now() - dragging > 500) frame(); }, 1500);
    }).catch((e) => alive && setStatus(`Could not load the globe: ${e?.message || e}`));
    return () => {
      alive = false;
      if (timer) clearInterval(timer);
      release(node);
    };
  }, [colours]);

  useEffect(() => { redraw.current(); }, [only, theme]);

  return (
    <>
      <div className="tools">
        <button className="tb" aria-pressed={playing} onClick={() => { clock.playing = !clock.playing; setPlaying(clock.playing); redraw.current(); }}>
          {playing ? "Pause" : "Play"}
        </button>
        <button className="tb" aria-pressed={fast} title="Run the clock 60 times faster than real time"
          onClick={() => { setSpeed(fast ? 1 : 60); setFast(!fast); setPlaying(clock.playing); redraw.current(); }}>
          {fast ? "Back to real time" : "60× faster"}
        </button>
        <button className="tb" aria-pressed={far} onClick={() => { farRef.current = !far; setFar(!far); redraw.current(); }}>
          {far ? "Low orbit view" : "Out to GEO"}
        </button>
      </div>
      <div className="plot" ref={el} />
      <div className="status"><span className="live" />{status}</div>
    </>
  );
}
