import type { Card } from "@/lib/types";

/** One ring per navigation system: how many of its satellites are above Islamabad on average. */
export default function NavRings({ rings }: { rings: NonNullable<Card["rings"]> }) {
  const R = 42, L = 2 * Math.PI * R;
  return (
    <div className="rings">
      {rings.map((r) => (
        <div className="ring" key={r.name}>
          <svg viewBox="0 0 110 110" role="img" aria-label={`${r.name}: ${r.avg} of ${r.total} satellites visible on average`}>
            <circle cx="55" cy="55" r={R} fill="none" stroke="var(--track)" strokeWidth="10" />
            <circle cx="55" cy="55" r={R} fill="none" stroke="var(--acc)" strokeWidth="10" strokeLinecap="round"
              strokeDasharray={`${((L * r.avg) / r.total).toFixed(1)} ${L.toFixed(1)}`} transform="rotate(-90 55 55)" />
            <text x="55" y="58" textAnchor="middle" fill="var(--ink)" fontFamily="Space Grotesk, sans-serif" fontSize="24" fontWeight="600">{r.avg.toFixed(0)}</text>
            <text x="55" y="75" textAnchor="middle" fill="var(--ink3)" fontFamily="Inter, sans-serif" fontSize="10">of {r.total} up</text>
          </svg>
          <b>{r.name}</b>
          <span>{r.who}</span>
        </div>
      ))}
    </div>
  );
}
