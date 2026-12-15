// Saved searches live in this browser's localStorage only: there are no accounts and nothing is sent to the server.
const KEY = "radar.saved-searches";
export type Saved = { q: string; mode: string };

export function loadSaved(): Saved[] {
  try {
    const v = JSON.parse(localStorage.getItem(KEY) ?? "[]");
    return Array.isArray(v) ? v.filter((s) => typeof s?.q === "string" && typeof s?.mode === "string").slice(0, 50) : [];
  } catch {
    return [];
  }
}

export function saveSearch(list: Saved[], s: Saved): Saved[] {
  const next = [s, ...list.filter((x) => !(x.q === s.q && x.mode === s.mode))].slice(0, 50);
  try {
    localStorage.setItem(KEY, JSON.stringify(next));
  } catch {
    /* storage can be blocked: the list still works for this visit */
  }
  return next;
}

export function removeSearch(list: Saved[], s: Saved): Saved[] {
  const next = list.filter((x) => !(x.q === s.q && x.mode === s.mode));
  try {
    localStorage.setItem(KEY, JSON.stringify(next));
  } catch {
    /* see above */
  }
  return next;
}
