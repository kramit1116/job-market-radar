"use client";
import { useState } from "react";
import TrendChart from "@/components/TrendChart";
import { Empty, ErrorBox, Loading } from "@/components/State";
import { api } from "@/lib/api";
import { useDemoData } from "@/lib/demo";
import { useLoad } from "@/lib/useLoad";

const SENIORITY = ["", "intern", "junior", "mid", "senior", "staff", "principal", "lead", "manager", "unknown"];
const MODES = ["", "remote", "hybrid", "onsite", "unknown"];

export default function Trends() {
  const [skill, setSkill] = useState("Python");
  const [draft, setDraft] = useState("Python");
  const [seniority, setSeniority] = useState("");
  const [mode, setMode] = useState("");
  const min = 20;
  const demo = useDemoData();
  const [top, retryTop] = useLoad(() => api.top({ limit: 25, seniority, work_mode: mode }), [seniority, mode]);
  const [trend, retryTrend] = useLoad(() => api.trends({ skill, seniority, work_mode: mode, min_count: min }), [skill, seniority, mode]);

  return (
    <>
      <h1>Which skills do postings ask for?</h1>
      <p className="lead">
        {demo ? (
          <>Share of postings that mention a skill, by month. Every figure shows how many postings it is based on, duplicates are counted once, and a month with too few postings is marked instead of drawn.</>
        ) : (
          <>
            Share of postings that mention a skill, by month. The data is a sample of postings from sources that allow automated use, mostly technology companies. It describes that
            sample, not the job market, and every figure shows how many postings it is based on. Duplicates are counted once. Each posting sits in the month its source
            dates it (published, or last updated), and only postings that are open now are included, so older months hold survivors and this is not yet a history.
          </>
        )}
      </p>
      <form className="controls" onSubmit={(e) => { e.preventDefault(); if (draft.trim()) setSkill(draft.trim()); }}>
        <label>Skill<input value={draft} onChange={(e) => setDraft(e.target.value)} list="skill-list" aria-label="Skill" /></label>
        <datalist id="skill-list">{top.state === "ok" && top.data.skills.map((s) => <option key={s.skill} value={s.skill} />)}</datalist>
        <label>Seniority<select value={seniority} onChange={(e) => setSeniority(e.target.value)}>{SENIORITY.map((s) => <option key={s} value={s}>{s || "any"}</option>)}</select></label>
        <label>Work mode<select value={mode} onChange={(e) => setMode(e.target.value)}>{MODES.map((s) => <option key={s} value={s}>{s || "any"}</option>)}</select></label>
        <button type="submit">Show</button>
      </form>
      <div className="grid2 start">
        <section className="panel" aria-labelledby="t-h">
          <h2 id="t-h" style={{ marginTop: 0 }}>{skill} over time</h2>
          {trend.state === "loading" && <Loading what="the trend" />}
          {trend.state === "error" && trend.status === 404 && <Empty>“{skill}” is not a skill in the taxonomy. Pick one from the list on the right.</Empty>}
          {trend.state === "error" && trend.status !== 404 && <ErrorBox error={trend.error} retry={retryTrend} />}
          {trend.state === "ok" && (trend.data.points.length === 0 ? <Empty>No postings yet match these filters. Run an ingestion first, or widen the filters.</Empty> : <TrendChart points={trend.data.points} skill={skill} minCount={min} />)}
        </section>
        <section className="panel" aria-labelledby="top-h">
          <h2 id="top-h" style={{ marginTop: 0 }}>Most asked for</h2>
          {top.state === "loading" && <Loading what="skills" />}
          {top.state === "error" && <ErrorBox error={top.error} retry={retryTop} />}
          {top.state === "ok" && (top.data.skills.length === 0 ? <Empty>No skills found yet.</Empty> : (
            <table>
              <caption className="note" style={{ textAlign: "left", paddingBottom: "0.5rem" }}>Based on {top.data.total} postings.</caption>
              <thead><tr><th>Skill</th><th className="num">Postings</th><th className="num">Share</th></tr></thead>
              <tbody>
                {top.data.skills.map((s) => (
                  <tr key={s.skill}>
                    <td><button className="quiet" style={{ padding: 0, border: 0, minHeight: "auto" }} onClick={() => { setSkill(s.skill); setDraft(s.skill); }}>{s.skill}</button></td>
                    <td className="num">{s.postings}</td>
                    <td className="num"><span className="bar" style={{ width: `${Math.round((s.share ?? 0) * 80)}px` }} aria-hidden /> {Math.round((s.share ?? 0) * 100)}%</td>
                  </tr>
                ))}
              </tbody>
            </table>
          ))}
        </section>
      </div>
    </>
  );
}
