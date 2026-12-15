import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import { buildMatcher } from "../lib/matcher";
import taxonomy from "../lib/taxonomy.json";

const corpus = JSON.parse(readFileSync(new URL("../../tests/fixtures/matcher_corpus.json", import.meta.url), "utf8")) as {
  taxonomy_version: number;
  cases: { text: string; skills: string[] }[];
};
const matcher = buildMatcher(taxonomy);

describe("TypeScript matcher equals the Python matcher", () => {
  it("uses the same taxonomy version", () => expect(matcher.version).toBe(corpus.taxonomy_version));
  for (const c of corpus.cases) it(JSON.stringify(c.text.slice(0, 60)), () => expect(matcher.extract(c.text)).toEqual(c.skills));
});
