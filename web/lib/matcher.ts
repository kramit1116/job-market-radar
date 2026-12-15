// TypeScript port of radar/skills.py (matcher version 3). It runs in the browser so a pasted CV never leaves the page.
// tests/matcher.parity.test.ts checks it gives the same answer as the Python matcher on tests/fixtures/matcher_corpus.json.
// Known difference: Python indexes strings by code point, JS by UTF-16 unit, so a window around an astral character
// (an emoji) can be one unit wider here. The deny-phrase window is 12 characters, so this can only matter next to an emoji.

export type SkillDef = {
  name: string;
  category: string;
  aliases?: string[];
  ambiguous_alias?: string[];
  context?: string[];
  deny?: string[];
};
export type TaxonomyData = { version: number; skills: SkillDef[] };

const CONTEXT_WINDOW = 8;
const NOT_AFTER = new Set(["series", "plan", "type", "vitamin", "grade", "class", "option", "tier", "hepatitis", "level", "category", "phase", "stage", "round", "part", "section", "vision"]);
const NOT_BEFORE = new Set(["to", "live", "above", "beyond", "the", "further", "ahead", "through", "getter", "for", "out", "back", "wild", "forward", "big", "after", "along", "suite", "level"]);
const STRIP = ".,;:()-/";
const STRIP_SHORT = ".,;:()";

function strip(s: string, chars: string): string {
  let a = 0;
  let b = s.length;
  while (a < b && chars.includes(s[a])) a++;
  while (b > a && chars.includes(s[b - 1])) b--;
  return s.slice(a, b);
}

function escapeRe(s: string): string {
  return s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
}

type Compiled = { skill: SkillDef; aliases: RegExp | null; context: Set<string>; contextPhrases: string[]; deny: RegExp[] };

export type Matcher = { version: number; extract: (text: string) => string[] };

export function buildMatcher(tax: TaxonomyData): Matcher {
  const compiled: Compiled[] = tax.skills.map((s) => {
    const aliases = (s.aliases ?? []).map((a) => a.toLowerCase());
    const alt = [...aliases].sort((a, b) => b.length - a.length).map(escapeRe).join("|");
    const context = new Set((s.context ?? []).map((c) => c.toLowerCase()));
    return {
      skill: s,
      aliases: aliases.length ? new RegExp(`(?<![A-Za-z0-9+#])(?:${alt})(?![A-Za-z0-9+#])`, "gi") : null,
      context,
      contextPhrases: [...context].filter((c) => c.includes(" ")),
      deny: (s.deny ?? []).map((d) => new RegExp(d)),
    };
  });
  const order = new Map(tax.skills.map((s, i) => [s.name, i]));

  function words(text: string): { w: string; start: number; end: number }[] {
    const out: { w: string; start: number; end: number }[] = [];
    for (const m of text.matchAll(/[A-Za-z0-9+#.\-/]+/g)) out.push({ w: m[0], start: m.index!, end: m.index! + m[0].length });
    return out;
  }

  const isAlpha = (c: string): boolean => c !== "" && /\p{L}/u.test(c);

  function ambiguousHit(c: Compiled, text: string, ws: ReturnType<typeof words>): boolean {
    for (const alias of c.skill.ambiguous_alias ?? []) {
      for (let i = 0; i < ws.length; i++) {
        const { w, start, end } = ws[i];
        if (strip(w, STRIP) !== alias) continue;
        const nxt = text.slice(end, end + 1);
        const prev = text.slice(Math.max(0, start - 1), start);
        if (isAlpha(nxt) || isAlpha(prev)) continue;
        if (nxt === "&" || prev === "&" || prev === "-") continue;
        if (i > 0 && NOT_AFTER.has(strip(ws[i - 1].w.toLowerCase(), STRIP_SHORT))) continue;
        if (i + 1 < ws.length && NOT_BEFORE.has(strip(ws[i + 1].w.toLowerCase(), STRIP_SHORT))) continue;
        const lo = Math.max(0, i - CONTEXT_WINDOW);
        const hi = Math.min(ws.length, i + CONTEXT_WINDOW + 1);
        const near = new Set<string>();
        for (let j = lo; j < hi; j++) if (j !== i) near.add(strip(ws[j].w.toLowerCase(), STRIP_SHORT));
        for (const n of [...near]) near.add(n.replaceAll("/", " "));
        for (const n of near) if (c.context.has(n)) return true;
        const joined = [...near].join(" ");
        if (c.contextPhrases.some((p) => joined.includes(p))) return true;
      }
    }
    return false;
  }

  // Web addresses are links, not skills ("github.com/..."). Same pattern as radar/skills.py.
  const URL_RE = /https?:\/\/\S+|www\.\S+|\b[\w-]+(?:\.[\w-]+)*\.(?:com|org|io|ai|dev)\b(?:\/\S*)?/gi;

  function extract(raw: string): string[] {
    const text = raw.replace(URL_RE, " ");
    const ws = words(text);
    const lowered = text.toLowerCase();
    const found = new Set<string>();
    for (const c of compiled) {
      if (!c.aliases) continue;
      c.aliases.lastIndex = 0;
      for (const m of text.matchAll(c.aliases)) {
        const s = m.index!;
        const window = lowered.slice(Math.max(0, s - 12), s + m[0].length + 12);
        if (c.deny.some((d) => d.test(window))) continue;
        found.add(c.skill.name);
        break;
      }
    }
    for (const c of compiled) {
      if ((c.skill.ambiguous_alias?.length ?? 0) > 0 && !found.has(c.skill.name) && ambiguousHit(c, text, ws)) found.add(c.skill.name);
    }
    return [...found].sort((a, b) => order.get(a)! - order.get(b)!);
  }

  return { version: tax.version, extract };
}
