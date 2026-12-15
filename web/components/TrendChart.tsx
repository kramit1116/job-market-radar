import type { TrendPoint } from "@/lib/api";

/** A line of monthly shares. Every month shows its number of postings; a month under the minimum is marked, not drawn as a share. */
export default function TrendChart({ points, skill, minCount }: { points: TrendPoint[]; skill: string; minCount: number }) {
  const W = 640, H = 260, L = 44, R = 12, T = 16, B = 62;
  const n = points.length;
  const x = (i: number) => (n === 1 ? (L + W - R) / 2 : L + (i * (W - L - R)) / (n - 1));
  const max = Math.max(0.1, ...points.map((p) => p.share ?? 0));
  const top = Math.min(1, Math.ceil(max * 10) / 10);
  const y = (v: number) => T + (1 - v / top) * (H - T - B);
  const solid = points.map((p, i) => (p.share === null ? null : `${x(i)},${y(p.share)}`));
  const segments: string[] = [];
  let cur: string[] = [];
  for (const s of solid) {
    if (s) cur.push(s);
    else if (cur.length) { segments.push(cur.join(" ")); cur = []; }
  }
  if (cur.length) segments.push(cur.join(" "));
  const desc = points.map((p) => `${p.month}: ${p.share === null ? `too few postings (${p.total})` : `${Math.round(p.share * 100)}% of ${p.total}`}`).join("; ");
  return (
    <figure style={{ margin: 0 }}>
      <svg className="chart" viewBox={`0 0 ${W} ${H}`} role="img" aria-label={`Share of postings asking for ${skill} per month. ${desc}`} style={{ width: "100%", height: "auto" }}>
        {[0, top / 2, top].map((v) => (
          <g key={v}>
            <line x1={L} x2={W - R} y1={y(v)} y2={y(v)} stroke="#d6d4cc" />
            <text x={L - 6} y={y(v) + 4} textAnchor="end">{Math.round(v * 100)}%</text>
          </g>
        ))}
        {segments.map((s, i) => <polyline key={i} points={s} fill="none" stroke="#0d5a58" strokeWidth={2} />)}
        {points.map((p, i) => (
          <g key={p.month}>
            {p.share !== null ? <circle cx={x(i)} cy={y(p.share)} r={4} fill="#0d5a58" /> : <circle cx={x(i)} cy={y(0)} r={4} fill="#fff" stroke="#7a4e00" strokeWidth={2} />}
            <text x={x(i)} y={H - B + 18} textAnchor="middle">{p.month.slice(2)}</text>
            <text x={x(i)} y={H - B + 34} textAnchor="middle" className={p.enough ? undefined : "small"}>n={p.total}</text>
            {!p.enough && <text x={x(i)} y={H - B + 50} textAnchor="middle" className="small">too few</text>}
          </g>
        ))}
      </svg>
      <figcaption className="note">Share of postings that ask for {skill}. Months with fewer than {minCount} postings are not drawn as a share.</figcaption>
    </figure>
  );
}
