"use client";
import { useEffect, useRef, useState } from "react";
import { getJSON } from "@/lib/api";
import { loadPlotly, PLOT_CONFIG, release } from "@/lib/plotly";
import type { Card } from "@/lib/types";
import { themed, useTheme } from "@/lib/theme";

const fmt = (v: number) => v.toLocaleString("en-US");

/** The forecast chart opens at today. One button draws the forecast to 2041 year by year (Python's animation frames),
 *  then a panel sets today's count against the 2041 forecast and its likely range. */
export default function ForecastReveal({ id, compare, onReveal }: {
  id: string; compare: NonNullable<Card["compare"]>; onReveal: (on: boolean) => void;
}) {
  const el = useRef<HTMLDivElement>(null);
  const theme = useTheme();
  const [state, setState] = useState<"today" | "playing" | "done">("today");
  const [err, setErr] = useState<string | null>(null);
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const frames = useRef<any[]>([]);

  useEffect(() => {
    let alive = true;
    const node = el.current;
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    Promise.all([loadPlotly(), getJSON<any>(`figures/${id}`)]).then(([Plotly, fig]) => {
      if (!alive || !node) return;
      const f = themed(fig, theme);
      frames.current = f.frames ?? [];
      return Plotly.react(node, { data: f.data, layout: f.layout, frames: f.frames, config: PLOT_CONFIG }).then(() => {
        // a theme switch after the reveal keeps the forecast on screen
        if (alive && state === "done" && frames.current.length) Plotly.animate(node, [frames.current.at(-1).name], { frame: { duration: 0, redraw: true }, transition: { duration: 0 }, mode: "immediate" });
      });
    }).catch((e) => alive && setErr(String(e?.message || e)));
    return () => { alive = false; release(node); };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [id, theme]);

  useEffect(() => () => onReveal(false), [onReveal]);

  const play = async () => {
    const node = el.current;
    if (!node || !frames.current.length) return;
    const Plotly = await loadPlotly();
    setState("playing");
    onReveal(false);
    await Plotly.animate(node, [frames.current[0].name], { frame: { duration: 0, redraw: true }, transition: { duration: 0 }, mode: "immediate" });
    await Plotly.animate(node, frames.current.map((f) => f.name), { frame: { duration: 140, redraw: true }, transition: { duration: 0 }, mode: "immediate" });
    setState("done");
    onReveal(true);
  };

  const ratio = compare.future / compare.today;
  return (
    <>
      <div className="plot" ref={el} />
      {state !== "done" && (
        <button className="reveal" onClick={play} disabled={state === "playing"}>
          {state === "playing" ? "Drawing the forecast…" : <>▶ Reveal the {compare.year} forecast</>}
        </button>
      )}
      {state === "done" && (
        <div className="vs" role="group" aria-label={`Today versus ${compare.year}`}>
          <div className="vs-row"><span>Today</span><b className="num">{fmt(compare.today)}</b>
            <i style={{ width: `${(compare.today / compare.future) * 100}%` }} /></div>
          <div className="vs-row fut"><span>{compare.year}</span><b className="num">≈ {fmt(compare.future)}</b><i style={{ width: "100%" }} /></div>
          <p><b>×{ratio.toFixed(1)}</b> today&apos;s objects · likely range {fmt(compare.low)} to {fmt(compare.high)}</p>
          <button className="tb" onClick={play}>Replay</button>
        </div>
      )}
      {err && <p className="err">Could not draw this chart: {err}</p>}
    </>
  );
}
