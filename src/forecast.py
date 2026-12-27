"""Forecast one round and freeze it: python src/forecast.py 3  -> data/forecasts/round3.json (refuses to overwrite)."""
import json, sys, datetime as dt
from fractions import Fraction
from model import *
EV, COLS = f"2027_{WORLDS}", ["dA"]
CFG = dict(H=600, W=4, lamA=3, lamM=3)
BO = {1: 5, 2: 5, 3: 7, 4: 7, 5: 9, 6: 11, 7: 13}
NOW = lambda: dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")

def training(d):
    P = [features(d, f"{y}_{WORLDS}", range(1, 8), **CFG) for y in range(2022, 2027)]
    return pd.concat(P)

def slot_index(r):
    """position 0.. in the round, top of the draw to bottom."""
    if r.rd_no <= 4:
        sec = int(re.search(r"\d+", r.section).group()); per = {1: 8, 2: 4, 3: 2, 4: 1}[r.rd_no]
        return (sec - 1) * per + r.slot - 1
    return r.slot - 1
import re

def known(c): return c.p1.fillna("").str.strip().ne("") & c.p2.fillna("").str.strip().ne("")

def build(rnd, partial=False):
    d = round_numbers(load())
    F = training(d); F = F[F.s1.notna()]
    now = features(d, EV, range(1, rnd), **CFG); now = now[now.s1.notna()]
    b, H = fit(pd.concat([F, now]), cols=COLS); b_prior, _ = fit(F, cols=COLS)
    cur = d[(d.event == EV) & (d.rd_no == rnd)].copy(); when = cur.date.min(); cur = cur[known(cur)]; full = len(cur) == 2 ** (7 - rnd)
    assert full or partial, f"only {len(cur)} pairings known"
    cur["ix"] = [slot_index(r) for r in cur.itertuples()]; cur = cur.sort_values("ix")
    R = Ratings(d, when, EV, before_round=rnd, **CFG)
    R0 = Ratings(d, d[d.event == EV].date.min(), EV, before_round=1, **CFG)
    base = float(np.median([R.get(n)[0] for n in pd.concat([cur.n1, cur.n2])]))
    prob = lambda a, c, bo: p_match(1 / (1 + np.exp(-b[0] * (R.get(a)[0] - R.get(c)[0]) / 5)), bo)
    od = {}
    f = ROOT / f"data/odds_r{rnd}.csv"
    if f.exists():
        o = pd.read_csv(f); q = lambda s: 1 / (1 + float(Fraction(s)))
        for r in o.itertuples(): a, c = q(r.o1), q(r.o2); od[norm(r.p1)] = a / (a + c); od[norm(r.p2)] = c / (a + c)
    allm = d[d.played]
    matches, players = [], {}
    for r in cur.itertuples():
        p = prob(r.n1, r.n2, BO[rnd]); ps = 1 / (1 + np.exp(-b[0] * (R.get(r.n1)[0] - R.get(r.n2)[0]) / 5))
        best = max(score_dist(ps, BO[rnd]), key=lambda t: t[1] if (t[0][0] > t[0][1]) == (p >= .5) else -1)
        matches.append(dict(ix=int(r.ix), p1=r.p1, p2=r.p2, prob1=round(p, 4), score=list(best[0]), market1=round(od[r.n1], 4) if r.n1 in od else None))
        for n, nm, sd in ((r.n1, r.p1, r.seed1), (r.n2, r.p2, r.seed2)):
            mine = allm[(allm.n1 == n) | (allm.n2 == n)]
            t = mine[mine.event == EV]
            res = [dict(rd=int(x.rd_no), opp=x.p2 if x.n1 == n else x.p1, f=int(x.s1 if x.n1 == n else x.s2), a=int(x.s2 if x.n1 == n else x.s1),
                        avg=float(x.a1 if x.n1 == n else x.a2), oavg=float(x.a2 if x.n1 == n else x.a1)) for x in t.sort_values("rd_no").itertuples()]
            players[nm] = dict(seed=None if pd.isna(sd) else int(sd), rating=round(R.get(n)[0] - base, 2), before=round(R0.get(n)[0] - base, 2) if n in R0.ix else None, n=int(len(mine)), n12=int((mine.date > when - pd.Timedelta(days=365)).sum()), results=res)
    # chance of reaching each later round, from the bracket as it stands
    if not full: return dict(round=rnd, made=NOW(), slope=round(float(b[0]), 4), slope_before=round(float(b_prior[0]), 4), n_matches=int(R.n_train), config=CFG, matches=matches, players=players)
    order = [x for m in matches for x in (m["p1"], m["p2"])]; reach = {x: {} for x in order}; alive = [{x: 1.0} for x in order]
    for rd in range(rnd, 8):
        nxt = []
        for i in range(0, len(alive), 2):
            A, C = alive[i], alive[i + 1]; w = {}
            for x, px in A.items():
                for y, py in C.items():
                    q = prob(norm(x), norm(y), BO[rd]); w[x] = w.get(x, 0) + px * py * q; w[y] = w.get(y, 0) + px * py * (1 - q)
            nxt.append(w)
            for x, v in w.items(): reach[x][rd + 1] = round(v, 4)
        alive = nxt
    for x in order: players[x]["reach"] = reach[x]
    return dict(round=rnd, made=NOW(), slope=round(float(b[0]), 4), slope_before=round(float(b_prior[0]), 4), n_matches=int(R.n_train),
                config=CFG, matches=matches, players=players)

if __name__ == "__main__":
    rnd = int(sys.argv[1]); out = ROOT / f"data/forecasts/round{rnd}.json"; out.parent.mkdir(exist_ok=True)
    J = build(rnd)
    for m in J["matches"]:
        P = J["players"]; print(f"{m['ix']:2d} {m['p1']:20s} {P[m['p1']]['rating']:+5.2f} ({P[m['p1']]['n12']:3d}) {m['prob1']:.0%} | {1 - m['prob1']:.0%} ({P[m['p2']]['n12']:3d}) {P[m['p2']]['rating']:+5.2f} {m['p2']:22s} {m['score']}  market {m['market1']}")
    print("slope", J["slope_before"], "->", J["slope"], "train", J["n_matches"])
    print(sorted(((p["reach"][8], x) for x, p in J["players"].items()), reverse=True)[:8])
    if "--freeze" in sys.argv:
        assert not out.exists(), "already frozen"; out.write_text(json.dumps(J, indent=1)); print("frozen", out)
