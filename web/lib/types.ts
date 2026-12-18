// Shapes of the JSON that Python writes (backend/viz/story.py and backend/export_static.py).

export type Fleet = {
  as_of: string; groups: string[]; name: string[]; id: string[]; norad: number[]; epoch: string[];
  n: number[]; e: number[]; i: number[]; raan: number[]; argp: number[]; m: number[];
  bstar: number[]; ndot: number[]; nddot: number[]; rev: number[]; elset: number[];
  g: number[]; c: string[]; reg: string[]; alt: number[]; pk: number[]; vis: number[]; ly: number[];
  purposes: string[]; pu: number[]; // purpose of each satellite (from its name), see backend/pipeline/dashboard_data.py
};

export type PkSat = { name: string; display: string; norad: number; regime: string; mission: string; role: string };

export type Chip = { v: string; l: string; pk?: boolean };

export type Card = {
  id: string; question?: string; title: string; grid: string; tip: string; hero: boolean;
  kind: "figure" | "globe" | "pkmap" | "rings" | "tiles";
  legend?: { label: string; colour: string; count: number }[];
  bivariate?: string[][];
  rings?: { name: string; who: string; avg: number; total: number }[];
  tiles?: { title: string; text: string; icon: string }[];
  views?: View[];
};

/** A switch on a chart (for example World / Pakistan): layout changes and which traces show. */
export type View = { label: string; layout: Record<string, unknown>; visible: boolean[]; note?: string };

export type Screen = { id: string; title: string; question: string; insight: string; chips: Chip[]; cards: Card[] };

export type Story = { title: string; team: string; as_of: string; group_colours: Record<string, string>; screens: Screen[] };
