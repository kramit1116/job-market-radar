"use client";
import { useEffect, useState } from "react";
import { api } from "@/lib/api";

/** The public demo is built with this set, so the page never shows generated numbers without saying so, not even for a moment. */
const BUILT_AS_DEMO = process.env.NEXT_PUBLIC_DEMO_DATA === "1";

/** True when everything on screen comes from the generated demo postings (`make demo` locally, always online). */
export function useDemoData(): boolean {
  const [demo, setDemo] = useState(BUILT_AS_DEMO);
  useEffect(() => {
    if (BUILT_AS_DEMO) return;
    let live = true;
    api.sources().then(
      (rows) => live && setDemo(rows.length > 0 && rows.every((r) => r.source === "demo")),
      () => undefined, // the page that needs the data reports the error
    );
    return () => { live = false; };
  }, []);
  return demo;
}
