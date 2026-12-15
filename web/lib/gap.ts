export type Gap = { have: { skill: string; share: number }[]; missing: { skill: string; share: number }[]; sample: number };

/** Compare the skills in a CV with the skills asked for by a set of postings. `share` is the fraction of those postings asking for it. */
export function skillGap(cvSkills: string[], postings: { skills: string[] }[]): Gap {
  const n = postings.length;
  const count = new Map<string, number>();
  for (const p of postings) for (const s of new Set(p.skills)) count.set(s, (count.get(s) ?? 0) + 1);
  const mine = new Set(cvSkills);
  const rows = [...count].map(([skill, c]) => ({ skill, share: c / n })).sort((a, b) => b.share - a.share || a.skill.localeCompare(b.skill));
  return { have: rows.filter((r) => mine.has(r.skill)), missing: rows.filter((r) => !mine.has(r.skill)), sample: n };
}
