import { themeColour, useTheme } from "@/lib/theme";

/** The 3 by 3 colour key for the cable map: more cables to the right, more people online upward. */
export default function BivariateKey({ grid }: { grid: string[][] }) {
  const theme = useTheme();
  return (
    <div className="biv">
      <div className="biv-y">more online →</div>
      <div>
        <div className="biv-grid">{grid.flat().map((c, k) => <i key={k} style={{ background: themeColour(c, theme) }} />)}</div>
        <div>more cables →</div>
      </div>
    </div>
  );
}
