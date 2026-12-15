"use client";
import { useCallback, useEffect, useState } from "react";

export type Load<T> = { state: "loading" } | { state: "error"; error: string } | { state: "ok"; data: T };

/** Run an async loader whenever `deps` change; keep the answer of the newest call only. */
export function useLoad<T>(fn: () => Promise<T>, deps: unknown[]): [Load<T>, () => void] {
  const [s, setS] = useState<Load<T>>({ state: "loading" });
  const [tick, setTick] = useState(0);
  // eslint-disable-next-line react-hooks/exhaustive-deps
  const run = useCallback(fn, deps);
  useEffect(() => {
    let live = true;
    setS({ state: "loading" });
    run().then(
      (data) => live && setS({ state: "ok", data }),
      (e: unknown) => live && setS({ state: "error", error: e instanceof Error ? e.message : "Something went wrong" }),
    );
    return () => { live = false; };
  }, [run, tick]);
  return [s, () => setTick((t) => t + 1)];
}
