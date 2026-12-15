"use client";
import { useEffect, useMemo, useState } from "react";
import { Empty, ErrorBox, Loading } from "@/components/State";
import { api } from "@/lib/api";
import { skillGap, type Gap } from "@/lib/gap";
import { buildMatcher, type TaxonomyData } from "@/lib/matcher";

export default function GapPage() {
  const [tax, setTax] = useState<TaxonomyData | null>(null);
  const [taxError, setTaxError] = useState("");
  const [cv, setCv] = useState("");
  const [q, setQ] = useState("");
  const [state, setState] = useState<{ s: "idle" } | { s: "loading" } | { s: "error"; e: string } | { s: "ok"; gap: Gap }>({ s: "idle" });
  useEffect(() => { api.taxonomy().then(setTax, () => setTaxError("The skill list could not be loaded.")); }, []);
  const matcher = useMemo(() => (tax ? buildMatcher(tax) : null), [tax]);
  const mine = useMemo(() => (matcher ? matcher.extract(cv) : []), [matcher, cv]);

  async function compare() {
    setState({ s: "loading" });
    try {
      // Only the search words go to the server. The CV text is matched here, in the browser.
      const r = await api.search(q.trim(), "hybrid", 50);
      setState({ s: "ok", gap: skillGap(mine, r.results) });
    } catch (e) { setState({ s: "error", e: e instanceof Error ? e.message : "Search failed" }); }
  }

  return (
    <>
      <h1>Skill gap</h1>
      <p className="lead">Paste your CV, choose a kind of job, and see which of the skills those postings ask for you already list. <strong>Your CV is read in this browser only.</strong> The server receives the search words and nothing else.</p>
      {taxError && <ErrorBox error={taxError} />}
      <div className="grid2">
        <section>
          <label>Your CV (plain text)<textarea value={cv} onChange={(e) => setCv(e.target.value)} aria-label="Your CV" spellCheck={false} /></label>
          <p className="note" role="status">{!matcher ? "Loading the skill list…" : cv.trim() ? `${mine.length} skills found in your CV.` : "Nothing pasted yet."}</p>
          <div>{mine.map((s) => <span key={s} className="tag have">{s}</span>)}</div>
        </section>
        <section>
          <form className="controls" onSubmit={(e) => { e.preventDefault(); if (q.trim()) void compare(); }}>
            <label>Kind of job<input value={q} onChange={(e) => setQ(e.target.value)} aria-label="Kind of job" placeholder="e.g. data engineer" /></label>
            <button type="submit" disabled={!q.trim() || !matcher}>Compare</button>
          </form>
          {state.s === "idle" && <Empty>Enter a kind of job and compare.</Empty>}
          {state.s === "loading" && <Loading what="postings" />}
          {state.s === "error" && <ErrorBox error={state.e} retry={() => void compare()} />}
          {state.s === "ok" && (state.gap.sample === 0 ? <Empty>No postings match that search.</Empty> : (
            <div className="panel">
              <p className="note" style={{ marginTop: 0 }}>Based on the {state.gap.sample} best matches. Share = postings asking for the skill.</p>
              <h2 style={{ marginTop: 0 }}>Asked for and missing from your CV</h2>
              <table><tbody>{state.gap.missing.slice(0, 15).map((m) => <tr key={m.skill}><td>{m.skill}</td><td className="num">{Math.round(m.share * 100)}%</td></tr>)}</tbody></table>
              <h2>Asked for and on your CV</h2>
              {state.gap.have.length ? <table><tbody>{state.gap.have.slice(0, 15).map((m) => <tr key={m.skill}><td>{m.skill}</td><td className="num">{Math.round(m.share * 100)}%</td></tr>)}</tbody></table> : <p className="note">None of the skills asked for appear on your CV.</p>}
            </div>
          ))}
        </section>
      </div>
    </>
  );
}
