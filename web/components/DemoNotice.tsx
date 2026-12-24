"use client";
import { useDemoData } from "@/lib/demo";

export default function DemoNotice() {
  if (!useDemoData()) return null;
  return (
    <aside className="demo" aria-label="About this data">
      <p>
        <strong>Demo data.</strong> These 240 postings are generated and the companies are invented, so the numbers say nothing about real jobs. The real postings the
        project collected may not be republished; <a href="https://github.com/kramit1116/job-market-radar#results">what it found in them is on GitHub</a>.
      </p>
    </aside>
  );
}
