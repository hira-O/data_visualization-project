import type { ReactNode } from "react";

/** A dashboard card: title, an (i) note that explains the chart, and the chart itself.
 *  `badge` says what kind of number the card shows (Counted, Estimate or Forecast), so estimates never pass as measurements. */
export default function Card({ question, title, tip, grid, hero, bleed, badge, children, head }: {
  question?: string; title: string; tip?: string; grid: string; hero?: boolean; bleed?: boolean; badge?: string; children: ReactNode; head?: ReactNode;
}) {
  return (
    <div className={`card ${grid}${hero ? " hero" : ""}${bleed ? " bleed" : ""}`}>
      <div className="ch">
        <div className="ct">
          {question && <p className="q">{question}</p>}
          <h3>{title}</h3>
        </div>
        {badge && <span className={`badge ${badge.toLowerCase()}`}>{badge}</span>}
        {tip && <span className="info" tabIndex={0} data-tip={tip} aria-label={tip}>i</span>}
      </div>
      {head}
      <div className="body">{children}</div>
    </div>
  );
}
