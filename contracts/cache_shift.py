# { "Depends": "py-genlayer:1jb45aa8ynh2a9c9xn3b7qqh8sm5q93hwfp7jqmwsfhh8jpz09h6" }

from datetime import date, timedelta
import json
import re

from genlayer import *


SOURCE = "https://wikimedia.org/api/rest_v1/metrics/pageviews/per-article/en.wikipedia/all-access/user/"
AGENT = "CacheShift/1.0 (https://github.com/moorisi/cache-shift)"
PAGES = {"GO": "Go_(programming_language)", "PY": "Python_(programming_language)",
         "RS": "Rust_(programming_language)", "TS": "TypeScript"}
DAYS = 4


def _traffic(page: str, start: date) -> list[int]:
    title = PAGES[page]
    stamps = [(start + timedelta(days=offset)).strftime("%Y%m%d") for offset in range(DAYS)]
    url = f"{SOURCE}{title}/daily/{stamps[0]}/{stamps[-1]}"
    response = gl.nondet.web.get(url, headers={"User-Agent": AGENT})
    if response.status != 200 or len(response.body) > 16_384:
        raise gl.vm.UserError("Wikimedia traffic unavailable")
    try:
        rows = json.loads(response.body)["items"]
        expected = {stamp + "00" for stamp in stamps}
        if not isinstance(rows, list) or len(rows) != DAYS:
            raise ValueError("Unexpected day count")
        values = {}
        for row in rows:
            timestamp, views = row["timestamp"], row["views"]
            if (row["project"] != "en.wikipedia" or row["article"] != title or row["access"] != "all-access"
                    or row["agent"] != "user" or row["granularity"] != "daily" or timestamp not in expected
                    or timestamp in values or type(views) is not int or not 0 <= views <= 1_000_000_000):
                raise ValueError("Unmatched or duplicate observation")
            values[timestamp] = views
        return [values[stamp + "00"] for stamp in stamps]
    except (TypeError, KeyError, ValueError):
        raise gl.vm.UserError("Invalid or incomplete Wikimedia traffic") from None


def _frontier(traffic: list[list[int]], slots: int) -> list[dict]:
    masks = [bits for bits in range(1 << len(traffic)) if bits.bit_count() <= slots]
    states = {(0, 0): (0, ())}  # Resident mask, fills used -> hits, day-by-day masks.
    for day in range(DAYS):
        hits = {bits: sum(series[day] for index, series in enumerate(traffic) if bits & (1 << index))
                for bits in masks}
        next_states = {}
        for (resident, used), (captured, route) in states.items():
            for bits in masks:
                key = (bits, used + (bits & ~resident).bit_count())
                candidate = (captured + hits[bits], route + (bits,))
                current = next_states.get(key)
                if current is None or (-candidate[0], candidate[1]) < (-current[0], current[1]):
                    next_states[key] = candidate
        states = next_states

    # Sort by fills, then hits and lexicographic schedule. Keep strict improvements.
    candidates = sorted((used, -hits, route) for (_, used), (hits, route) in states.items())
    schedule = []
    best = -1
    for fills, negative_hits, route in candidates:
        if -negative_hits > best:
            best = -negative_hits
            schedule.append({"fills": fills, "hits": best, "masks": list(route)})
    return schedule


class CacheShift(gl.Contract):
    plans: TreeMap[str, str]

    def __init__(self):
        pass

    @gl.public.write
    def record(self, start: str, pages: list[str], slots: u256) -> dict:
        if (re.fullmatch(r"20[1-8][0-9]-[0-9]{2}-[0-9]{2}", start) is None or start < "2015-07-01"
                or not 2 <= len(pages) <= len(PAGES) or len(set(pages)) != len(pages)
                or any(page not in PAGES for page in pages) or not 1 <= slots < len(pages)):
            raise gl.vm.UserError("Invalid archive window, pages or slot count")
        try:
            start_day = date.fromisoformat(start)
        except ValueError:
            raise gl.vm.UserError("Invalid archive window, pages or slot count") from None
        titles, count = sorted(pages), int(slots)
        key = f"{start}/{count}/{'-'.join(titles)}"
        if key in self.plans:
            return json.loads(self.plans[key])

        def evaluate() -> str:
            traffic = [_traffic(page, start_day) for page in titles]
            result = {"key": key, "start": start, "slots": count, "pages": titles,
                      "traffic": traffic, "frontier": _frontier(traffic, count), "source": SOURCE}
            return json.dumps(result, sort_keys=True, separators=(",", ":"))

        def validate(leader) -> bool:
            if not isinstance(leader, gl.vm.Return):
                return False
            try:
                return leader.calldata == evaluate()
            except gl.vm.UserError:
                return False

        result = gl.vm.run_nondet_unsafe(evaluate, validate)
        self.plans[key] = result
        return json.loads(result)

    @gl.public.view
    def get_plan(self, key: str) -> dict | None:
        return json.loads(self.plans[key]) if len(key) <= 32 and key in self.plans else None

    @gl.public.view
    def best_for_budget(self, key: str, fills: u256) -> dict | None:
        plan = self.get_plan(key)
        if plan is None:
            return None
        return next(row for row in reversed(plan["frontier"]) if row["fills"] <= fills)

    @gl.public.view
    def least_fills(self, key: str, target_hits: u256) -> dict | None:
        plan = self.get_plan(key)
        if plan is None:
            return None
        return next((row for row in plan["frontier"] if row["hits"] >= target_hits), None)
