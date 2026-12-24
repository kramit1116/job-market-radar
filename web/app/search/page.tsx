"use client";
import { useEffect, useState } from "react";
import { Empty, ErrorBox, Loading } from "@/components/State";
import { api, type SearchResult } from "@/lib/api";
import { loadSaved, removeSearch, saveSearch, type Saved } from "@/lib/saved";

export default function Search() {
  const [q, setQ] = useState("");
  const [mode, setMode] = useState("hybrid");
  const [res, setRes] = useState<{ state: "idle" } | { state: "loading" } | { state: "error"; error: string } | { state: "ok"; data: SearchResult }>({ state: "idle" });
  const [saved, setSaved] = useState<Saved[]>([]);
  useEffect(() => setSaved(loadSaved()), []);

  async function run(query: string, m: string) {
    if (!query.trim()) return;
    setQ(query); setMode(m);
    setRes({ state: "loading" });
    try { setRes({ state: "ok", data: await api.search(query.trim(), m) }); } catch (e) { setRes({ state: "error", error: e instanceof Error ? e.message : "Search failed" }); }
  }

  return (
    <>
      <h1>Search postings</h1>
      <p className="lead">Keyword search uses Postgres full text, vector search compares embeddings, hybrid merges both rankings. Saved searches stay in this browser; nothing about them is sent to the server.</p>
      <form className="controls" onSubmit={(e) => { e.preventDefault(); void run(q, mode); }} role="search">
        <label>Query<input value={q} onChange={(e) => setQ(e.target.value)} aria-label="Query" style={{ minWidth: "16rem" }} /></label>
        <label>Method<select value={mode} onChange={(e) => setMode(e.target.value)}><option value="hybrid">hybrid</option><option value="keyword">keyword</option><option value="vector">vector</option></select></label>
        <button type="submit" disabled={!q.trim()}>Search</button>
        <button type="button" className="quiet" disabled={!q.trim()} onClick={() => setSaved(saveSearch(saved, { q: q.trim(), mode }))}>Save this search</button>
      </form>
      {saved.length > 0 && (
        <section aria-label="Saved searches" style={{ marginBottom: "1rem" }}>
          <span className="note">Saved: </span>
          {saved.map((s) => (
            <span key={`${s.q}|${s.mode}`} className="tag">
              <button className="quiet" style={{ padding: 0, border: 0, minHeight: "auto" }} onClick={() => void run(s.q, s.mode)}>{s.q} ({s.mode})</button>{" "}
              <button className="quiet" style={{ padding: 0, border: 0, minHeight: "auto" }} aria-label={`Remove saved search ${s.q}`} onClick={() => setSaved(removeSearch(saved, s))}>×</button>
            </span>
          ))}
        </section>
      )}
      {res.state === "idle" && <Empty>Type a query, for example “kubernetes platform engineer”.</Empty>}
      {res.state === "loading" && <Loading what="results" />}
      {res.state === "error" && <ErrorBox error={res.error} retry={() => void run(q, mode)} />}
      {res.state === "ok" && (res.data.count === 0 ? <Empty>No postings match. Try fewer or different words, or the vector method.</Empty> : (
        <ul className="plain" aria-label="Results">
          {res.data.results.map((h) => (
            <li key={h.id}>
              {new URL(h.url).hostname.endsWith(".invalid") ? ( // a generated posting: there is no page to open
                <strong>{h.title}</strong>
              ) : (
                <strong><a href={h.url} rel="noopener noreferrer" target="_blank">{h.title}</a></strong>
              )}
              <div className="note">{h.company}{h.location ? ` · ${h.location}` : ""}{h.seniority && h.seniority !== "unknown" ? ` · ${h.seniority}` : ""}{h.work_mode && h.work_mode !== "unknown" ? ` · ${h.work_mode}` : ""}</div>
              <div>{h.skills.map((s) => <span key={s} className="tag">{s}</span>)}</div>
            </li>
          ))}
        </ul>
      ))}
    </>
  );
}
