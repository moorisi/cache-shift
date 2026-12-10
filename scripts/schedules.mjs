import assert from "node:assert/strict";
import { createHash } from "node:crypto";

export const pages = { GO: "Go_(programming_language)", PY: "Python_(programming_language)",
  RS: "Rust_(programming_language)", TS: "TypeScript" };
export const source = "https://wikimedia.org/api/rest_v1/metrics/pageviews/per-article/en.wikipedia/all-access/user/";
const agent = "CacheShift/1.0 (https://github.com/moorisi/cache-shift)";
export const args = ["2025-01-02", Object.keys(pages), 2n];
export const sha = value => createHash("sha256").update(value).digest("hex");

export function canonical(value) {
  if (typeof value === "bigint") return Number(value);
  if (Array.isArray(value)) return value.map(canonical);
  if (value instanceof Map) return canonical(Object.fromEntries(value));
  if (value !== null && typeof value === "object") {
    return Object.fromEntries(Object.keys(value).sort().map(key => [key, canonical(value[key])]));
  }
  return value;
}

async function acquire(page, stamps) {
  const title = pages[page];
  const url = `${source}${title}/daily/${stamps[0]}/${stamps.at(-1)}`;
  const response = await fetch(url, { headers: { "User-Agent": agent }, signal: AbortSignal.timeout(24_000) });
  assert(response.ok, `Wikimedia HTTP ${response.status} for ${page}`);
  const { items } = await response.json();
  const ordered = items.toSorted((a, b) => a.timestamp.localeCompare(b.timestamp));
  assert.deepEqual(ordered.map(row => row.timestamp), stamps.map(stamp => stamp + "00"));
  return ordered.map(row => {
    assert.deepEqual([row.project, row.article, row.access, row.agent, row.granularity],
      ["en.wikipedia", title, "all-access", "user", "daily"]);
    assert(Number.isSafeInteger(row.views) && row.views >= 0 && row.views <= 1_000_000_000);
    return row.views;
  });
}

export function enumerateSchedules(traffic, slots) {
  const membership = Array.from({ length: 1 << traffic.length }, (_, mask) =>
    traffic.map((_, index) => index).filter(index => (mask >> index) & 1));
  const allowed = [...membership.keys()].filter(mask => membership[mask].length <= slots);
  const days = traffic[0].length;
  const bestByFills = [];
  // Exhaustively score complete schedules in lexicographic order.
  for (let ordered = 0; ordered < allowed.length ** days; ordered++) {
    const masks = Array.from({ length: days }, (_, day) => allowed[Math.floor(ordered / allowed.length ** (days - 1 - day)) % allowed.length]);
    let fills = 0, hits = 0, previous = [];
    for (const [day, mask] of masks.entries()) {
      const current = membership[mask];
      hits += current.reduce((total, index) => total + traffic[index][day], 0);
      fills += current.filter(index => !previous.includes(index)).length;
      previous = current;
    }
    if (hits > (bestByFills[fills]?.hits ?? -1)) bestByFills[fills] = { fills, hits, masks };
  }
  let previous = -1;
  return bestByFills.filter(row => {
    if (row.hits <= previous) return false;
    previous = row.hits;
    return true;
  });
}

export async function independentlyEvaluate() {
  const [start, codes, slots] = canonical(args);
  const first = Date.parse(`${start}T00:00:00Z`);
  const stamps = Array.from({ length: 4 }, (_, i) => new Date(first + i * 86400000).toISOString().slice(0, 10).replaceAll("-", ""));
  const traffic = [];
  for (const page of codes) traffic.push(await acquire(page, stamps));
  const frontier = enumerateSchedules(traffic, slots);
  const noReplacement = frontier.findLast(row => row.fills <= slots);
  const optimum = frontier.at(-1);
  assert.deepEqual(noReplacement, { fills: 2, hits: 23619, masks: [6, 6, 6, 6] });
  assert.deepEqual(optimum, { fills: 3, hits: 24122, masks: [3, 6, 6, 6] });
  const key = `${start}/${slots}/${codes.join("-")}`;
  return { record: canonical({ key, start, slots, pages: codes, traffic, frontier, source }),
    noReplacement: canonical(noReplacement), optimum: canonical(optimum) };
}
