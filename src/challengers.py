"""Do a random forest or gradient boosting beat the ridge + logistic model? Same matches, same pre-match ratings, leave-one-championship-out.

Challengers see more than the current model: both ratings, winning-margin ratings, seeding, amount of evidence, format and round.
"worlds" = trained on the other World Championships; "all" = also on every other event since 2022.
Every challenger is trained on each match both ways round, and its two answers are averaged, so player order can't matter.
"""
import os; os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
import warnings; warnings.filterwarnings("ignore")
from concurrent.futures import ProcessPoolExecutor
from sklearn.ensemble import RandomForestClassifier, GradientBoostingClassifier
from backtest import *
CFG = dict(H=600, W=4, lamA=3, lamM=3)
DIFF, SAME = ["dA", "dM", "dSeed", "dEv"], ["Asum", "evmin", "bo_legs", "worlds"]
def table(ev):
    g = d[(d.event == ev) & d.played]
    if WORLDS in ev: F = features(d, ev, range(1, 8), **CFG); F["worlds"] = 1; F["bo_legs"] = F.best_of * 4
    else:
        R = Ratings(d, g.date.min(), ev, **CFG); o = []
        if R.n_train < 300: return None
        for r in g.itertuples():
            (A1, M1, e1), (A2, M2, e2) = R.get(r.n1), R.get(r.n2)
            o.append(dict(event=ev, rd=0, s1=r.s1, s2=r.s2, best_of=r.best_of, dA=(A1 - A2) / 5, dM=M1 - M2, dSeed=float(seedstr(np.array([r.seed1]))[0] - seedstr(np.array([r.seed2]))[0]) / 3, A1=A1, A2=A2, ev1=e1, ev2=e2, worlds=0, bo_legs=r.legs))
        F = pd.DataFrame(o)
    F = F[F.s1.notna()].copy(); F["y"] = (F.s1 > F.s2).astype(int); F["dEv"] = np.log1p(F.ev1) - np.log1p(F.ev2); F["Asum"] = F.A1 + F.A2; F["evmin"] = F[["ev1", "ev2"]].min(axis=1); F["bo_legs"] = F.bo_legs.fillna(20)
    return F
X = lambda F, s=1: np.column_stack([F[DIFF].values * s, F[SAME].values])
def models():
    for leaf in (25, 60): yield f"Random forest, leaf {leaf}", lambda k, leaf=leaf: RandomForestClassifier(400, min_samples_leaf=leaf, max_features=.5, random_state=k)
    for depth, n in ((1, 100), (2, 150), (3, 150), (3, 300), (4, 200)): yield f"Gradient boosting, depth {depth}, {n} trees", lambda k, depth=depth, n=n: GradientBoostingClassifier(n_estimators=n, max_depth=depth, learning_rate=.05, subsample=.7, min_samples_leaf=20, random_state=k)
def job(a):
    name, scope, F = a; mk = dict(models())[name]; W = F[F.worlds == 1]; p = np.zeros(len(W))
    for ev in W.event.unique():
        tr = (W if scope == "worlds" else F); tr = tr[tr.event != ev]; te = (W.event == ev).values
        w = np.where(tr.worlds == 1, 3.0, 1.0)
        m = mk(0).fit(np.r_[X(tr), X(tr, -1)], np.r_[tr.y, 1 - tr.y], sample_weight=np.r_[w, w])
        p[te] = (m.predict_proba(X(W[te]))[:, 1] + 1 - m.predict_proba(X(W[te], -1))[:, 1]) / 2
    return name, scope, p
if __name__ == "__main__":
    evs = [e for e in d.event.unique() if not e.startswith("2027_") and not (WORLDS in e and int(e[:4]) not in YEARS)]
    with ProcessPoolExecutor(4) as ex:
        F = pd.concat([t for t in ex.map(table, evs) if t is not None], ignore_index=True); W = F[F.worlds == 1]
        base = run(cols=["dA"], **CFG); assert (base.s1.values == W.s1.values).all() and np.allclose(base.dA.values, W.dA.values)
        y, L = W.y.values == 1, W.rd.values >= 3
        res = [("Current model", "", base.p.values)] + list(ex.map(job, [(n, s, F) for n, _ in models() for s in ("worlds", "all")]))
    print("training matches: worlds", len(W), " all", len(F)); rng = np.random.default_rng(1); bp = np.clip(base.p.values, 1e-4, 1 - 1e-4)
    ix = [rng.integers(0, L.sum(), L.sum()) for _ in range(4000)]; br = lambda p: (p - y) ** 2; rows = []
    for n, s, p in res + [(f"50/50 blend with {n}", s, (p + base.p.values) / 2) for n, s, p in res[1:]]:
        df = (br(p) - br(base.p.values))[L]; b = np.array([df[i].mean() for i in ix])
        rows.append((n, s, *met(p, y), *met(p[L], y[L]), int(((p > .5) == y)[L].sum()), df.mean(), *np.quantile(b, [.05, .95])))
    T = pd.DataFrame(rows, columns="model trained_on ll_all br_all acc_all ll_L32 br_L32 acc_L32 right_L32 br_diff lo90 hi90".split()); T.to_csv(ROOT / "data/processed/challengers.csv", index=False, float_format="%.4f")
    print(T.round(4).to_string())
