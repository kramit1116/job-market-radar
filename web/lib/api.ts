export type TrendPoint = { month: string; total: number; with_skill: number; share: number | null; enough: boolean };
export type TopSkills = { total: number; skills: { skill: string; postings: number; share: number | null }[] };
export type Cooc = { skill: string; total: number; with_skill: number; others: { skill: string; together: number; overall: number; lift: number }[] };
export type Hit = { id: string; title: string; company: string; location: string; url: string; published: string | null; skills: string[]; seniority: string | null; work_mode: string | null };
export type SearchResult = { query: string; mode: string; count: number; results: Hit[] };
export type SourceRow = { source: string; open: number; total: number; newest_seen: string | null };

export class ApiError extends Error {
  constructor(public status: number) {
    super(`The server answered ${status}`);
  }
}

async function get<T>(path: string, params: Record<string, string | number | undefined> = {}): Promise<T> {
  const qs = new URLSearchParams();
  for (const [k, v] of Object.entries(params)) if (v !== undefined && v !== "") qs.set(k, String(v));
  const r = await fetch(`/api/${path}${qs.size ? `?${qs}` : ""}`);
  if (!r.ok) throw new ApiError(r.status);
  return (await r.json()) as T;
}

export const api = {
  top: (p: { limit?: number; seniority?: string; work_mode?: string } = {}) => get<TopSkills>("skills", p),
  trends: (p: { skill: string; seniority?: string; work_mode?: string; min_count?: number }) => get<{ skill: string; min_count: number; points: TrendPoint[] }>("trends", p),
  cooccurrence: (skill: string) => get<Cooc>("cooccurrence", { skill }),
  search: (q: string, mode: string, limit = 20) => get<SearchResult>("search", { q, mode, limit }),
  sources: () => get<SourceRow[]>("sources"),
  taxonomy: () => get<import("./matcher").TaxonomyData>("taxonomy"),
};
