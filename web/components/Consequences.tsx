import type { Card } from "@/lib/types";

/** Three consequences, each a big number and one plain line. */
export default function Consequences({ items }: { items: NonNullable<Card["items"]> }) {
  return (
    <ul className="cons">
      {items.map((x) => (
        <li key={x.t}>
          <b className="num">{x.v}</b>
          <div><span>{x.t}</span><small>{x.s}</small></div>
        </li>
      ))}
    </ul>
  );
}
