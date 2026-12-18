import type { Card } from "@/lib/types";

export default function ActionTiles({ tiles }: { tiles: NonNullable<Card["tiles"]> }) {
  return (
    <div className="tiles">
      {tiles.map((t) => (
        <div className="tile" key={t.title}>
          <svg viewBox="0 0 24 24" aria-hidden="true"><path d={t.icon} /></svg>
          <div><b>{t.title}</b><span>{t.text}</span></div>
        </div>
      ))}
    </div>
  );
}
