"use client";
import { useEffect, useRef, useState } from "react";
import { getJSON } from "@/lib/api";
import { loadPlotly, PLOT_CONFIG, release } from "@/lib/plotly";
import type { View } from "@/lib/types";
import { themed, useTheme } from "@/lib/theme";

/** Draws one figure exactly as Python built it (data, layout and animation frames).
 *  If Python gave the card views (for example World / Pakistan), a switch moves between them.
 *  `big` draws that switch as a large segmented control (used where the switch is the point of the card).
 *  `selected` dims every category but one on a ranked dot chart (used to echo the globe's purpose filter). */
export default function PlotlyFigure({ id, views, onPick, selected, big }: {
  id: string; views?: View[]; onPick?: (label: string) => void; selected?: string | null; big?: boolean;
}) {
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
      release(node);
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

  useEffect(() => {
    const node = el.current;
    if (selected === undefined || !drawn || !node) return;
    loadPlotly().then((Plotly) => {
      // eslint-disable-next-line @typescript-eslint/no-explicit-any
      const data: any[] = (node as any).data ?? [];
      data.forEach((t, k) => {
        if (!String(t.mode ?? "").includes("markers") || !Array.isArray(t.y) || typeof t.y[0] !== "string") return;
        Plotly.restyle(node, {
          "marker.opacity": [t.y.map((y: string) => (!selected || y === selected ? 1 : 0.22))],
          "marker.size": [t.y.map((y: string) => (selected && y === selected ? 18 : 13))],
        }, [k]);
      });
    });
  }, [selected, drawn]);

  const note = views?.[view]?.note;
  return (
    <>
      {views && views.length > 1 && (
        <div className={big ? "seg" : "tools"} role="group" aria-label="Chart view">
          {big && <span className="seg-l">Show</span>}
          {views.map((v, k) => (
            <button key={v.label} className={big ? "sg" : "tb"} aria-pressed={k === view} onClick={() => setView(k)}
              style={big && v.colour ? ({ "--c": v.colour } as React.CSSProperties) : undefined}>
              {big && v.colour && <i />}{v.label}
            </button>
          ))}
        </div>
      )}
      <div className={`plot${big ? " under-seg" : ""}`} ref={el} />
      {note && <div className="note">{note}</div>}
      {err && <p className="err">Could not draw this chart: {err}</p>}
    </>
  );
}
