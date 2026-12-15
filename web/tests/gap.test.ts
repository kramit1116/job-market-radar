import { describe, expect, it } from "vitest";
import { skillGap } from "../lib/gap";

describe("skillGap", () => {
  const posts = [{ skills: ["Python", "SQL"] }, { skills: ["Python", "Docker"] }, { skills: ["Python", "Python", "Go"] }, { skills: [] }];
  it("splits the skills asked for into have and missing, ordered by share", () => {
    const g = skillGap(["SQL", "Rust"], posts);
    expect(g.sample).toBe(4);
    expect(g.have).toEqual([{ skill: "SQL", share: 0.25 }]);
    expect(g.missing.map((m) => m.skill)).toEqual(["Python", "Docker", "Go"]);
    expect(g.missing[0].share).toBe(0.75); // a skill repeated inside one posting counts once
  });
  it("handles no postings", () => expect(skillGap(["Python"], [])).toEqual({ have: [], missing: [], sample: 0 }));
});
