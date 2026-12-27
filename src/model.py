"""
Match model for the World Darts Championship.

1. Ratings. Every match since 2020 gives two observations. Using only matches played before the day being forecast:
     A = scoring rating: ridge regression of three-dart average on player + event effects (event effects absorb double-in, floor vs TV etc.)
     M = winning rating: ridge regression of leg/set margin on (player - opponent), so it is strength-of-schedule adjusted
   Matches are weighted by recency (half-life H days), length, and an extra multiplier W for matches at this World Championship.
2. Set model. P(win a set) = logistic(b1*dA + b2*dM + b3*dSeed), fitted by maximum likelihood on World Championship set scores.
   P(win match) follows from first-to-k sets.
"""
import numpy as np, pandas as pd
from math import comb
from pathlib import Path
from scipy.optimize import minimize
from parse_wiki import norm
ROOT = Path(__file__).resolve().parents[1]
WORLDS = "PDC_World_Darts_Championship"
FEATS = ["dA", "dM", "dSeed"]

def load():
    d = pd.read_csv(ROOT / "data/processed/matches.csv", parse_dates=["date"])
    d["n1"], d["n2"] = d.p1.map(norm), d.p2.map(norm)
    d["worlds"] = d.event.str.contains(WORLDS)
    d["played"] = d.s1.notna() & d.s2.notna() & (d.s1 != d.s2)
    # length in legs, for weighting: a set is about 4 legs
    tot = d.s1.fillna(0) + d.s2.fillna(0)
    d["legs"] = np.where(d.unit.eq("sets"), tot * 4, tot).clip(1, 40)
    d.loc[d.event.str.contains("Grand_Prix_\\(darts"), "legs"] = (tot * 4).clip(1, 40)
    return d.sort_values("date", kind="stable").reset_index(drop=True)

class Ratings:
    """Strictly pre-match ratings for one forecast date."""
    def __init__(s, d, when, event, H=365, W=3.0, lamA=6.0, lamM=6.0, floor=1.0, before_round=None):
        # inside the current event use completed earlier rounds; elsewhere anything dated before the event day
        cur = (d.event == event) & d.played
        cur &= (d.rd_no < before_round) if before_round is not None else (d.date < when)
        x = d[d.played & (((d.event != event) & (d.date < when) & (d.date > when - pd.Timedelta(days=1500))) | cur)]
        s.n_train = len(x)
        w = 0.5 ** ((when - x.date).dt.days.values / H) * np.sqrt(x.legs.values / 10.0)
        w = np.where(x.event.values == event, w * W, w)
        w = np.where(x.event.str.contains("Players_Championship_series").values, w * floor, w)
        names = pd.unique(pd.concat([x.n1, x.n2])); s.ix = {n: i for i, n in enumerate(names)}; P = len(names)
        evs = pd.unique(x.event); ei = {e: i for i, e in enumerate(evs)}
        i1, i2, e = x.n1.map(s.ix).values, x.n2.map(s.ix).values, x.event.map(ei).values
        # A: average ~ mu_event + player
        a1, a2 = x.a1.values, x.a2.values
        G = np.zeros((P + len(evs),) * 2); r = np.zeros(P + len(evs))
        for i, a in ((i1, a1), (i2, a2)):
            ok = ~np.isnan(a); I, E, V, ww = i[ok], P + e[ok], a[ok] - 90, w[ok]
            np.add.at(G, (I, I), ww); np.add.at(G, (E, E), ww); np.add.at(G, (I, E), ww); np.add.at(G, (E, I), ww)
            np.add.at(r, I, ww * V); np.add.at(r, E, ww * V)
        G[np.arange(P), np.arange(P)] += lamA; G[np.arange(P, len(G)), np.arange(P, len(G))] += 0.05
        s.A = np.linalg.solve(G, r)[:P]
        # M: margin per leg/set ~ player - opponent
        y = ((x.s1 - x.s2) / (x.s1 + x.s2)).values
        G = np.zeros((P, P)); r = np.zeros(P)
        np.add.at(G, (i1, i1), w); np.add.at(G, (i2, i2), w); np.add.at(G, (i1, i2), -w); np.add.at(G, (i2, i1), -w)
        np.add.at(r, i1, w * y); np.add.at(r, i2, -w * y)
        G[np.diag_indices(P)] += lamM
        s.M = np.linalg.solve(G, r) * 10
        s.evidence = np.bincount(np.r_[i1, i2], np.r_[w, w], P)
        s.floorA = np.quantile(s.A, .1)
    def get(s, n):
        i = s.ix.get(n)
        return (s.A[i], s.M[i], s.evidence[i]) if i is not None else (s.floorA, -1.0, 0.0)

def seedstr(sd): return -np.log2(np.where(np.isnan(sd), 64, np.maximum(sd, 1)))

def p_match(ps, best_of):
    """P(first to k sets) for set-win probability ps."""
    k = (int(best_of) + 1) // 2
    return sum(comb(k - 1 + j, j) * ps ** k * (1 - ps) ** j for j in range(k))

def score_dist(ps, best_of):
    k = (int(best_of) + 1) // 2
    return [((k, j), comb(k - 1 + j, j) * ps ** k * (1 - ps) ** j) for j in range(k)] + [((j, k), comb(k - 1 + j, j) * (1 - ps) ** k * ps ** j) for j in range(k - 1, -1, -1)]

def round_numbers(d):
    """overall round number inside each World Championship (section brackets count from 1, the finals tree continues)."""
    d["rd_no"] = 99
    for ev in d.event[d.worlds].unique():
        m = d.event == ev
        order = {"first": 1, "second": 2, "third": 3, "fourth": 4, "quarter": 5, "semi": 6, "final": 7}
        d.loc[m, "rd_no"] = d[m]["round"].str.lower().map(lambda s: next((v for k, v in order.items() if s.startswith(k)), 99))
    return d

def features(d, ev, rounds, **kw):
    out = []
    x = d[(d.event == ev) & d.rd_no.isin(rounds)]
    for rd, g in x.groupby("rd_no"):
        when = g.date.min()
        R = Ratings(d, when, ev, before_round=rd, **kw)
        for r in g.itertuples():
            A1, M1, e1 = R.get(r.n1); A2, M2, e2 = R.get(r.n2)
            out.append(dict(event=ev, rd=rd, section=r.section, slot=r.slot, p1=r.p1, p2=r.p2, s1=r.s1, s2=r.s2, best_of=r.best_of, A1=A1, A2=A2, M1=M1, M2=M2, ev1=e1, ev2=e2,
                seed1=r.seed1, seed2=r.seed2, dA=(A1 - A2) / 5, dM=M1 - M2, dSeed=float(seedstr(np.array([r.seed1]))[0] - seedstr(np.array([r.seed2]))[0]) / 3))
    return pd.DataFrame(out)

def nll(b, X, s1, s2, prior=None, prec=None):
    eta = X @ b
    v = np.sum(s1 * np.logaddexp(0, -eta) + s2 * np.logaddexp(0, eta))
    return v + (0 if prior is None else 0.5 * (b - prior) @ prec @ (b - prior))

def fit(F, prior=None, prec=None, ridge=2.0, cols=FEATS):
    X = F[cols].values
    if prior is None: prior, prec = np.zeros(len(cols)), np.eye(len(cols)) * ridge
    b = minimize(nll, prior, args=(X, F.s1.values, F.s2.values, prior, prec), method="BFGS").x
    p = 1 / (1 + np.exp(-X @ b)); H = (X * ((F.s1 + F.s2).values * p * (1 - p))[:, None]).T @ X + prec
    return b, H

def predict(F, b, cols=FEATS):
    ps = 1 / (1 + np.exp(-F[cols].values @ b))
    return ps, np.array([p_match(p, n) for p, n in zip(ps, F.best_of)])
