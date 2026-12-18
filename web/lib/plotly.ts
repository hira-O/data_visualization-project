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
