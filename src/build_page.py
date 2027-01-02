"""Merge frozen forecasts, live results and photo credits into docs/data.json for the page."""
import json, sys
from forecast import *
out_rounds = lambda fr: {r: fr[r]["matches"] for r in fr}
def when(m):
    import datetime as dt
    if "when" not in m: return ""
    t = dt.datetime.strptime(m["when"], "%Y-%m-%dT%H:%MZ"); return f"{t:%a} {t.day} {t:%b}, {m.get('pre', '')}{t:%H:%M}"
def combine(fr):
    """From the last 16 the main model is average + checkout %. Its locked chances (data/forecasts_finishing) go on the page; the average-only ones stay in avg1.
    Bookmaker prices (data/odds_rN.csv) are added for comparison: 1 / decimal odds, scaled so the two players add up to 100%."""
    from fractions import Fraction
    q = lambda s: 1 / (1 + float(Fraction(s)))
    for r, J in fr.items():
        f = ROOT / f"data/forecasts_finishing/round{r}.json"; o = ROOT / f"data/odds_r{r}.csv"
        if f.exists():
            K = json.loads(f.read_text()); by = {(m["p1"], m["p2"]): m for m in K["matches"]}
            for m in J["matches"]:
                m["avg1"] = m["prob1"]; p = m["prob1"] = by[m["p1"], m["p2"]]["prob1"]; m["made"] = K["made"]; m["finishing"] = True
                lo, hi = 0., 1.
                for _ in range(50): mid = (lo + hi) / 2; lo, hi = (mid, hi) if p_match(mid, BO[r]) < p else (lo, mid)
                m["score"] = list(max(score_dist(lo, BO[r]), key=lambda t: t[1] if (t[0][0] > t[0][1]) == (p >= .5) else -1)[0])
        if o.exists():
            by = {(norm(x.p1), norm(x.p2)): (x.o1, x.o2, getattr(x, "start", "")) for x in pd.read_csv(o).itertuples()}
            for m in J["matches"]:
                k = by.get((norm(m["p1"]), norm(m["p2"])))
                if k: a, c = map(q, k[:2]); m["market1"] = round(a / (a + c), 4); m["prices"] = list(k[:2]); m["start"] = k[2] if isinstance(k[2], str) else ""

def main():
    d = round_numbers(load()); fr = {int(p.stem[5:]): json.loads(p.read_text()) for p in sorted((ROOT / "data/forecasts").glob("round*.json"))}
    combine(fr)
    meta = json.loads((ROOT / "data/photos/players.json").read_text()) if (ROOT / "data/photos/players.json").exists() else {}
    nat = json.loads((ROOT / "data/photos/meta.json").read_text())["nat"]
    # results so far
    F = training(d); F = F[F.s1.notna()]; b, _ = fit(F, cols=COLS)
    x = features(d, EV, range(1, 8), **CFG); x = x[x.s1.notna()].copy(); x["p"] = predict(x, b, COLS)[1]
    rec = []
    for r in range(1, 8):
        if r in fr:
            res = {(norm(a.p1), norm(a.p2)): (a.s1, a.s2, a.a1, a.a2) for a in d[(d.event == EV) & (d.rd_no == r) & d.played].itertuples()}
            for m in fr[r]["matches"]:
                k = res.get((norm(m["p1"]), norm(m["p2"])))
                if k: m["result"] = [int(k[0]), int(k[1])]; m["avgs"] = [float(k[2]), float(k[3])]
            done = [m for m in fr[r]["matches"] if "result" in m and not m.get("late")]  # only forecasts locked before play count
            if done: rec.append(dict(rd=r, live=True, n=len(done), right=sum((m["prob1"] > .5) == (m["result"][0] > m["result"][1]) for m in done), **({"bookies": sum((m["market1"] > .5) == (m["result"][0] > m["result"][1]) for m in done)} if all(m.get("market1") is not None for m in done) else {})))
        else:
            g = x[x.rd == r]
            if len(g): rec.append(dict(rd=r, live=False, n=len(g), right=int(((g.p > .5) == (g.s1 > g.s2)).sum())))
    cur = max(fr); P = fr[cur]["players"]; first = fr[min(fr)]["players"]
    players = {n: {**v, "seed": first[n]["seed"], "nat": nat[n], "photo": meta.get(n, {}).get("file")} for n, v in {**first, **{n: v for r in sorted(fr) for n, v in fr[r]["players"].items()}}.items()}
    wd = d[(d.event == EV) & d.played]
    for n, v in players.items():  # live results, so a player knocked out since the last forecast shows as out
        k = norm(n); t = wd[(wd.n1 == k) | (wd.n2 == k)].sort_values("rd_no")
        v["results"] = [dict(rd=int(x.rd_no), opp=x.p2 if x.n1 == k else x.p1, f=int(x.s1 if x.n1 == k else x.s2), a=int(x.s2 if x.n1 == k else x.s1), avg=float(x.a1 if x.n1 == k else x.a2)) for x in t.itertuples()]
        v["out"] = any(r["f"] < r["a"] for r in v["results"])
    for v in players.values(): v.pop("reach", None)  # the page shows only the round being forecast; projections stay in data/forecasts
    # start times (GMT): first match 15 minutes into the session, then every 90 minutes up to the last 16; longer matches after that only have an order
    from update import sessions, RAW
    import datetime as dt
    dates, seen = {}, {}  # seen runs across rounds: on 29 December one session holds the end of the last 32 and the start of the last 16
    for r, L in sessions(RAW.read_text()).items():
        dates[r] = [min(s for s, _ in L).date().isoformat(), max(s for s, _ in L).date().isoformat()]
        for s, n in L:
            i = seen[s] = seen.get(s, -1) + 1
            for m in out_rounds(fr).get(r, []):
                if len(n) == 2 and set(n) == {norm(m["p1"]), norm(m["p2"])}:
                    m["when"] = (s + dt.timedelta(minutes=15 + (90 * i if r <= 4 else 0))).strftime("%Y-%m-%dT%H:%MZ")
                    if i and r > 4: m["pre"] = "after "
        gaps = {s for s, n in L if len(n) < 2}
        if len(gaps) == 1:  # line-up not published yet, but only one session is left it can be in
            for m in out_rounds(fr).get(r, []):
                if "when" not in m: m["when"] = (min(gaps) + dt.timedelta(minutes=15)).strftime("%Y-%m-%dT%H:%MZ"); m["pre"] = "from "
    for ms in out_rounds(fr).values():  # the odds page lists the running order before Wikipedia does
        for m in ms:
            t = m.pop("start", "")
            if t: m["when"] = t; m.pop("pre", None)  # a listed start time beats the worked-out one
    T = pd.read_csv(ROOT / "data/processed/weights.csv") if (ROOT / "data/processed/weights.csv").exists() else pd.DataFrame()
    out = dict(dates=dates, current=cur, made=max(m.get("made", fr[cur]["made"]) for m in fr[cur]["matches"]), rounds={r: fr[r]["matches"] for r in fr}, players=players, record=rec, trained=fr[cur]["n_matches"], weights=T.to_dict("records"),
               credits=[dict(n=n, by=v["by"], lic=v["lic"], file=v["src"]) for n, v in meta.items()])
    (ROOT / "docs/data.json").write_text(json.dumps(out, ensure_ascii=False, indent=0)); readme(out); print("page data: round", cur, rec)

def readme(out):
    """Keeps the scorecard and the latest picks in README.md in step with the page."""
    N = {1: "Round 1", 2: "Round 2", 3: "Last 32", 4: "Last 16", 5: "Quarter-finals", 6: "Semi-finals", 7: "Final"}; f = ROOT / "README.md"; t = f.read_text()
    side = lambda m, k, a: "" if m.get(k) is None else f"{m[k] if a else 1 - m[k]:.0%}"; row = [f"| {N[r['rd']]} | {r['right']} of {r['n']} | {r.get('bookies', '')} | {'Called before play' if r['live'] else 'Worked out afterwards, using only pre-match data'} |" for r in out["record"]]
    live = [r for r in out["record"] if r["live"]]
    if live: row.append(f"| **All forecasts called before play** | **{sum(r['right'] for r in live)} of {sum(r['n'] for r in live)}** | {sum(r['bookies'] for r in live) if all('bookies' in r for r in live) else ''} | |")
    score = "| Round | Model right | Bookies' favourites right | Type |\n|---|---|---|---|\n" + "\n".join(row); picks = ""
    for r in sorted((r for r in out["rounds"] if r > 3), reverse=True):
        picks += f"### {N[r]}\n\n| When (GMT) | Model's pick | Opponent | Model | Bookies, same player | Average only | Result |\n|---|---|---|---|---|---|---|\n"
        for m in out["rounds"][r]:
            a = m["prob1"] >= .5; w, l, q = (m["p1"], m["p2"], m["prob1"]) if a else (m["p2"], m["p1"], 1 - m["prob1"]); k = m.get("result")
            res = "" if not k else f"{'Right' if (k[0] > k[1]) == a else 'Wrong'}, {k[0] if a else k[1]}-{k[1] if a else k[0]}"
            picks += f"| {when(m)} | {w} | {l} | {q:.0%} | {side(m, "market1", a)} | {side(m, "avg1", a)} | {res}{' (called late, not counted)' if m.get('late') else ''} |\n"
        picks += "\n"
    for key, new in (("score", score), ("picks", picks.strip())):
        a, b = f"<!-- {key} -->", f"<!-- /{key} -->"; i, j = t.index(a) + len(a), t.index(b); t = t[:i] + "\n" + new + "\n" + t[j:]
    f.write_text(t)
if __name__ == "__main__": main()
