"""Grid edges, ablations, baselines and calibration for the chosen model."""
import json
from concurrent.futures import ProcessPoolExecutor
from backtest import *
def job(a):
    name, cols, kw = a; F = run(cols=cols, **kw); L = F[F.rd >= 3]; return name, kw, met(F.p, F.y), met(L.p, L.y), F
B = dict(H=600, W=4, lamA=3, lamM=3)
if __name__ == "__main__":
    jobs = [("grid", FEATS, {**B, **k}) for k in ({}, dict(H=900), dict(H=1500), dict(W=3), dict(W=5), dict(lamA=1, lamM=1), dict(lamA=1, lamM=3), dict(lamA=3, lamM=1), dict(lamA=2, lamM=2), dict(floor=.5), dict(floor=0.01), dict(H=900, lamA=2, lamM=2))]
    jobs += [("only " + "+".join(c), c, B) for c in (["dA"], ["dM"], ["dSeed"], ["dA", "dM"], ["dA", "dSeed"], ["dM", "dSeed"])]
    with ProcessPoolExecutor(4) as ex: R = list(ex.map(job, jobs))
    for n, kw, a, l, F in R: print(f"{n:16s} {str({k: v for k, v in kw.items() if B.get(k) != v}):34s} all {a[0]:.4f} {a[1]:.4f} {a[2]:.3f} | L32 {l[0]:.4f} {l[1]:.4f} {l[2]:.3f}")
    F = R[0][4]; L = F[F.rd >= 3]
    s1, s2 = F.seed1.fillna(99), F.seed2.fillna(99); m = s1 != s2; print("higher seed wins", ((s1 < s2) == F.y)[m].mean(), " L32+", ((s1 < s2) == F.y)[m & (F.rd >= 3)].mean())
    q = np.where(F.p > .5, F.p, 1 - F.p); w = np.where(F.p > .5, F.y, ~F.y.astype(bool)); print(pd.DataFrame(dict(q=q, w=w)).groupby(pd.cut(q, [.5, .6, .7, .8, .9, 1])).agg(["mean", "size"]).round(3))
    print(L.groupby("event").apply(lambda g: pd.Series(met(g.p, g.y))).round(3)); print(L.groupby("rd").apply(lambda g: pd.Series([*met(g.p, g.y), len(g)])).round(3))
    print("coefs", fit(F)[0]); F.to_csv(ROOT / "data/processed/backtest_predictions.csv", index=False)
