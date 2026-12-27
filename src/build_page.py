"""Merge frozen forecasts, live results and photo credits into docs/data.json for the page."""
import json, sys
from forecast import *
def main():
    d = round_numbers(load()); fr = {int(p.stem[5:]): json.loads(p.read_text()) for p in sorted((ROOT / "data/forecasts").glob("round*.json"))}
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
            done = [m for m in fr[r]["matches"] if "result" in m]
            if done: rec.append(dict(rd=r, live=True, n=len(done), right=sum((m["prob1"] > .5) == (m["result"][0] > m["result"][1]) for m in done)))
        else:
            g = x[x.rd == r]
            if len(g): rec.append(dict(rd=r, live=False, n=len(g), right=int(((g.p > .5) == (g.s1 > g.s2)).sum())))
    cur = max(fr); P = fr[cur]["players"]; first = fr[min(fr)]["players"]
    players = {n: {**v, "seed": first[n]["seed"], "nat": nat[n], "photo": meta.get(n, {}).get("file")} for n, v in {**first, **P}.items()}
    wd = d[(d.event == EV) & d.played]
    for n, v in players.items():  # live results, so a player knocked out since the last forecast shows as out
        k = norm(n); t = wd[(wd.n1 == k) | (wd.n2 == k)].sort_values("rd_no")
        v["results"] = [dict(rd=int(x.rd_no), opp=x.p2 if x.n1 == k else x.p1, f=int(x.s1 if x.n1 == k else x.s2), a=int(x.s2 if x.n1 == k else x.s1), avg=float(x.a1 if x.n1 == k else x.a2)) for x in t.itertuples()]
        v["out"] = any(r["f"] < r["a"] for r in v["results"])
    for v in players.values(): v.pop("reach", None)  # the page shows only the round being forecast; projections stay in data/forecasts
    T = pd.read_csv(ROOT / "data/processed/weights.csv") if (ROOT / "data/processed/weights.csv").exists() else pd.DataFrame()
    out = dict(current=cur, made=fr[cur]["made"], rounds={r: fr[r]["matches"] for r in fr}, players=players, record=rec, trained=fr[cur]["n_matches"], weights=T.to_dict("records"),
               credits=[dict(n=n, by=v["by"], lic=v["lic"], file=v["src"]) for n, v in meta.items()])
    (ROOT / "docs/data.json").write_text(json.dumps(out, ensure_ascii=False, indent=0)); print("page data: round", cur, rec)
if __name__ == "__main__": main()
