"use client";
import { useEffect, useRef, useState } from "react";
import { getJSON } from "@/lib/api";
import { loadPlotly, PLOT_CONFIG } from "@/lib/plotly";
import type { Fleet, PkSat } from "@/lib/types";
import { clockLabel, fleetRecords, geodetic, tick } from "./orbit";
import { themeColour, themed, useTheme, type Theme } from "@/lib/theme";

const PK = "#3DDC84";
const esc = (s: string) => s.replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c] as string));

/** Python's map of Pakistan plus each working Pakistani satellite: where it is now and its next 100 minutes. */
export default function PakistanLive() {
  const el = useRef<HTMLDivElement>(null);
  const [status, setStatus] = useState("Loading orbits");
  const theme = useTheme();
  const themeRef = useRef<Theme>(theme);
  themeRef.current = theme;
  const redraw = useRef<() => void>(() => {});

  useEffect(() => {
    let alive = true, timer: ReturnType<typeof setInterval> | undefined;
    const node = el.current;
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    Promise.all([loadPlotly(), getJSON<any>("figures/pk_map_base"), getJSON<Fleet>("fleet"), getJSON<PkSat[]>("pakistan")]).then(([Plotly, base, F, pk]) => {
      if (!alive || !node) return;
      const recs = fleetRecords(F);
      const sats = pk.map((s) => ({ s, i: F.norad.indexOf(s.norad) })).filter((o) => o.i >= 0 && recs[o.i]);
      // eslint-disable-next-line @typescript-eslint/no-explicit-any
      const looks: Partial<Record<Theme, any>> = {};
      const draw = () => {
        const now = tick(), t = themeRef.current;
        const look = (looks[t] ??= themed(base, t));
        // eslint-disable-next-line @typescript-eslint/no-explicit-any
        const tr: any[] = [...look.data];
        sats.forEach(({ s, i }, k) => {
          const rec = recs[i]!, lon: (number | null)[] = [], lat: (number | null)[] = [];
          for (let m = 0; m <= (s.regime === "GEO" ? 0 : 100); m++) {
            const p = geodetic(rec, new Date(now.getTime() + m * 60000));
            if (!p) continue;
            const prev = lon[lon.length - 1];
            if (typeof prev === "number" && Math.abs(p.lon - prev) > 180) { lon.push(null); lat.push(null); }
            lon.push(p.lon); lat.push(p.lat);
          }
          const c = geodetic(rec, now);
          tr.push({ type: "scattergeo", mode: "lines", lon, lat, line: { color: themeColour("rgba(61,220,132,.55)", t), width: 1.2, dash: "dot" }, hoverinfo: "skip" });
          if (c) tr.push({ type: "scattergeo", mode: "markers+text", lon: [c.lon], lat: [c.lat], text: [s.display], textposition: k % 2 ? "bottom center" : "top center",
            textfont: { color: themeColour("#E7EEF8", t), size: 11 }, marker: { size: 10, color: themeColour(PK, t), line: { color: "#fff", width: 1.2 } },
            hovertemplate: `<b>${esc(s.display)}</b><br>${esc(s.mission)}<br>${Math.round(c.h).toLocaleString()} km<extra></extra>` });
        });
        Plotly.react(node, tr, look.layout, PLOT_CONFIG);
        setStatus(`${clockLabel(now)} · same clock as the globe`);
      };
      redraw.current = draw;
      draw();
      timer = setInterval(() => { if (!document.hidden) draw(); }, 1500);
    }).catch((e) => alive && setStatus(`Could not load the map: ${e?.message || e}`));
    return () => {
      alive = false;
      if (timer) clearInterval(timer);
      loadPlotly().then((Plotly) => node && Plotly.purge(node));
    };
  }, []);

  useEffect(() => { redraw.current(); }, [theme]);

  return (
    <>
      <div className="plot" ref={el} />
      <div className="status"><span className="live" />{status}</div>
    </>
  );
}
