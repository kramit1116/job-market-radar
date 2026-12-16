"use client";
import { useState } from "react";
import { Empty, ErrorBox, Loading } from "@/components/State";
import { api } from "@/lib/api";
import { useLoad } from "@/lib/useLoad";

export default function Together() {
  const [skill, setSkill] = useState("Python");
  const [draft, setDraft] = useState("Python");
  const [data, retry] = useLoad(() => api.cooccurrence(skill), [skill]);
  return (
    <>
      <h1>Skills asked for together</h1>
      <p className="lead">For a skill, the other skills that appear in the same postings. Lift compares how often two skills appear together with how often you would expect it by chance: above 1 means they travel together.</p>
      <form className="controls" onSubmit={(e) => { e.preventDefault(); if (draft.trim()) setSkill(draft.trim()); }}>
        <label>Skill<input value={draft} onChange={(e) => setDraft(e.target.value)} aria-label="Skill" /></label>
        <button type="submit">Show</button>
      </form>
      {data.state === "loading" && <Loading what="co-occurrence" />}
      {data.state === "error" && data.status === 404 && <Empty>“{skill}” is not a skill in the taxonomy. Check the spelling against the list on the Trends page.</Empty>}
      {data.state === "error" && data.status !== 404 && <ErrorBox error={data.error} retry={retry} />}
      {data.state === "ok" && (data.data.with_skill === 0 ? <Empty>No posting asks for “{skill}”. Check the spelling against the list on the Trends page.</Empty> : (
        <section className="panel">
          <p className="note" style={{ marginTop: 0 }}>{data.data.with_skill} of {data.data.total} postings ask for {skill}. Pairs seen fewer than 3 times are left out.</p>
          <table>
            <thead><tr><th>Also asked for</th><th className="num">Together</th><th className="num">In all postings</th><th className="num">Lift</th></tr></thead>
            <tbody>{data.data.others.map((o) => <tr key={o.skill}><td>{o.skill}</td><td className="num">{o.together}</td><td className="num">{o.overall}</td><td className="num">{o.lift.toFixed(2)}</td></tr>)}</tbody>
          </table>
        </section>
      ))}
    </>
  );
}
