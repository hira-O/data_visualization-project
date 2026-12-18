"use client";
import { useEffect, useRef, useState } from "react";
import { getJSON } from "@/lib/api";
import { loadPlotly, PLOT_CONFIG } from "@/lib/plotly";
import type { View } from "@/lib/types";
import { themed, useTheme } from "@/lib/theme";

/** Draws one figure exactly as Python built it (data, layout and animation frames).
 *  If Python gave the card views (for example World / Pakistan), a switch moves between them. */
export default function PlotlyFigure({ id, views, onPick }: { id: string; views?: View[]; onPick?: (label: string) => void }) {
  const pick = useRef(onPick);
  pick.current = onPick;
  const el = useRef<HTMLDivElement>(null);
  const [err, setErr] = useState<string | null>(null);
  const [drawn, setDrawn] = useState(0);
  const theme = useTheme();
  const [view, setView] = useState(0);

  useEffect(() => {
    let alive = true;
    const node = el.current;
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    Promise.all([loadPlotly(), getJSON<any>(`figures/${id}`)])
      .then(([Plotly, fig]) => {
        if (!alive || !node) return;
        const f = themed(fig, theme);
        return Plotly.react(node, { data: f.data, layout: f.layout, frames: f.frames, config: PLOT_CONFIG }).then(() => {
          // eslint-disable-next-line @typescript-eslint/no-explicit-any
          (node as any).on?.("plotly_click", (e: any) => { const y = e?.points?.[0]?.y; if (typeof y === "string") pick.current?.(y); });
          if (alive) setDrawn((k) => k + 1);
        });
      })
      .catch((e) => alive && setErr(String(e?.message || e)));
    return () => {
      alive = false;
      loadPlotly().then((Plotly) => node && Plotly.purge(node));
    };
  }, [id, theme]);

  useEffect(() => {
    const v = views?.[view], node = el.current;
    if (!v || !drawn || !node) return;
    loadPlotly().then((Plotly) => {
      Plotly.restyle(node, { visible: v.visible }, v.visible.map((_, k) => k));
      Plotly.relayout(node, v.layout);
    });
  }, [view, views, drawn]);

  const note = views?.[view]?.note;
  return (
    <>
      {views && views.length > 1 && (
        <div className="tools" role="group" aria-label="Map view">
          {views.map((v, k) => (
            <button key={v.label} className="tb" aria-pressed={k === view} onClick={() => setView(k)}>{v.label}</button>
          ))}
        </div>
      )}
      <div className="plot" ref={el} />
      {note && <div className="note">{note}</div>}
      {err && <p className="err">Could not draw this chart: {err}</p>}
    </>
  );
}
