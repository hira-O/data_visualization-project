// Loads plotly.js once, in the browser only (it touches window).
// eslint-disable-next-line @typescript-eslint/no-explicit-any
export type PlotlyLib = any;
let lib: Promise<PlotlyLib> | null = null;

export function loadPlotly(): Promise<PlotlyLib> {
  if (!lib) lib = import("plotly.js-dist-min").then((m) => m.default ?? m);
  return lib;
}

// The maps read their country shapes from public/topo, so nothing is fetched from a CDN.
export const PLOT_CONFIG = { responsive: true, displaylogo: false, displayModeBar: false, topojsonURL: "topo/" };

/** Frees a chart once its card has left the page. Purging at once could race Plotly's own delayed redraws
 *  (React re-runs effects on the same node, and animations or automargin redraws may still be queued), which
 *  threw "_redrawFromAutoMarginCount" errors. So: wait a moment, and only purge a node that is really gone. */
export function release(node: HTMLElement | null) {
  if (!node) return;
  setTimeout(() => {
    if (!node.isConnected) loadPlotly().then((Plotly) => Plotly.purge(node));
  }, 1500);
}
