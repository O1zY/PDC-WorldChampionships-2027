"""One command between sessions: python src/update.py
Fetches the championship page, reads new results, locks a forecast for every match whose players are known, and rebuilds the page data.

Rules: a round is forecast once the round before it is finished, or from four hours before its first session if that comes sooner.
A locked forecast is never changed. A match that has already started when it is first forecast is marked "late" and doesn't count in the score.
Exit code 0 = done, 3 = results not complete on Wikipedia yet, try again later.
"""
import argparse, datetime as dt, json, re, subprocess, sys, urllib.request
from pathlib import Path
HERE = Path(__file__).resolve().parent; ROOT = HERE.parent
RAW = ROOT / "data/raw/wiki/2027_PDC_World_Darts_Championship.txt"
URL = "https://en.wikipedia.org/w/index.php?title=2027_PDC_World_Darts_Championship&action=raw"
RD = {"3": 3, "4": 4, "QF": 5, "SF": 6, "F": 7}; NEED = {1: 3, 2: 3, 3: 4, 4: 4, 5: 5, 6: 6, 7: 7}

def fetch():
    t = urllib.request.urlopen(urllib.request.Request(URL, headers={"User-Agent": "darts-forecast-script/1.0"}), timeout=60).read().decode()
    assert len(t) > 100_000 and "First quarter" in t and "Finals" in t, "page looks wrong, not saved"
    RAW.write_text(t)

def sessions(t):
    """-> {round: [(start, [names in the row])]} from the schedule tables (GMT)."""
    from parse_wiki import norm
    t = t.replace("\\|", "|").replace("\\-", "-").replace("\\[", "[").replace("\\]", "]"); t = t[t.index("==Schedule=="):t.index("==Draw==")]
    out, day, start, rd = {}, None, None, None
    for l in t.split("\n"):
        if m := re.search(r"title=\w+, (\d+ \w+ \d{4})", l): day = dt.datetime.strptime(m[1], "%d %B %Y")
        if m := re.search(r"session \((\d\d):(\d\d)", l): start = day.replace(hour=int(m[1]), minute=int(m[2]), tzinfo=dt.timezone.utc)
        if m := re.match(r"\|\s*'''(\d+)'''\s*(.*)", l):
            if k := re.match(r"\|\|\s*(?:rowspan=\"?\d+\"?\s*\|)?\s*(\d|QF|SF|F)\s*\|\|", m[2]): rd = k[1]
            if rd in RD: out.setdefault(RD[rd], []).append((start, [norm(x) for x in re.findall(r"PDCFlag\|([^|}]+)", l)]))
    return out

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--no-fetch", action="store_true"); ap.add_argument("--now", help="pretend time, for tests"); ap.add_argument("--force", action="store_true", help="lock even if averages are missing")
    a = ap.parse_args(); now = dt.datetime.fromisoformat(a.now) if a.now else dt.datetime.now(dt.timezone.utc)
    if not a.no_fetch: fetch()
    subprocess.run([sys.executable, HERE / "parse_wiki.py"], check=True, stdout=subprocess.DEVNULL)
    import forecast as f
    from parse_wiki import norm
    S = sessions(RAW.read_text()); d = f.round_numbers(f.load()); d = d[d.event == f.EV]; wait = False; log = []
    for r, g in d.groupby("rd_no"):  # a half-typed or vandalised score must not reach the model
        for m in g[g.played].itertuples():
            assert max(m.s1, m.s2) == NEED[r] and min(m.s1, m.s2) >= 0, f"odd score, round {r}: {m.p1} {m.s1}-{m.s2} {m.p2}"
            for v in (m.a1, m.a2): assert v != v or 50 < v < 125, f"odd average: {m.p1} {m.a1} {m.p2} {m.a2}"
    for r in range(4, 8):
        prev, cur = d[d.rd_no == r - 1], d[d.rd_no == r]; cur = cur[f.known(cur)]
        path = ROOT / f"data/forecasts/round{r}.json"; J = json.loads(path.read_text()) if path.exists() else None
        have = {frozenset((norm(m["p1"]), norm(m["p2"]))) for m in J["matches"]} if J else set()
        new = [frozenset((m.n1, m.n2)) for m in cur.itertuples() if frozenset((m.n1, m.n2)) not in have]
        if not new: continue
        first = min(s for s, _ in S[r]); nxt = min((s for s, _ in S[r] if s > now), default=now); done = len(prev) == 2 ** (8 - r) and prev.played.all()
        soon = first - now < dt.timedelta(hours=4)
        if not (done or soon): log.append(f"round {r}: {len(new)} pairings known, waiting for round {r - 1} to finish"); continue
        gaps = prev[prev.played & (prev.a1.isna() | prev.a2.isna())]
        if len(gaps) and not a.force and nxt - now > dt.timedelta(hours=1): wait = True; log.append(f"round {r}: averages missing for {[f'{m.p1} v {m.p2}' for m in gaps.itertuples()]}, not locked yet"); continue
        N = f.build(r, partial=True); played = {frozenset((m.n1, m.n2)) for m in cur.itertuples() if m.played}
        start = {frozenset(n): s for s, n in S[r] if len(n) == 2}; stamp = now.isoformat(timespec="seconds"); add = []
        for m in N["matches"]:
            k = frozenset((norm(m["p1"]), norm(m["p2"])))
            if k in have: continue
            m["made"] = stamp
            if k in played or start.get(k, dt.datetime.max.replace(tzinfo=dt.timezone.utc)) <= now: m["late"] = True
            add.append(m); q = max(m["prob1"], 1 - m["prob1"]); w, l = (m["p1"], m["p2"]) if m["prob1"] >= .5 else (m["p2"], m["p1"])
            log.append(f"round {r} locked: {w} {q:.0%} to beat {l}" + (" (LATE, not scored)" if m.get("late") else ""))
        if J: J["matches"] = sorted(J["matches"] + add, key=lambda m: m["ix"]); J["players"] = {**N["players"], **J["players"]}
        else: N["matches"] = add; N["made"] = stamp; J = N
        path.write_text(json.dumps(J, indent=1))
    import build_page; build_page.main()
    for r in range(4, 8):  # the main model needs a fresh checkout table, which this script can't download
        J = ROOT / f"data/forecasts/round{r}.json"
        if J.exists() and not (ROOT / f"data/forecasts_finishing/round{r}.json").exists(): log.append(f"round {r}: only the average-only version is locked. Refresh the checkout table, then: python src/finishing.py lock {r}, and python src/build_page.py")
    print("\n".join(log) or "no new forecasts to lock"); sys.exit(3 if wait else 0)
if __name__ == "__main__": main()
