"""Choose half-life and in-tournament weight on past World Championships, leave-one-year-out."""
import numpy as np, pandas as pd, itertools, json, sys
from model import *
d = round_numbers(load())
YEARS = [2022, 2023, 2024, 2025, 2026]
def met(p, y): p = np.clip(p, 1e-4, 1 - 1e-4); return -np.mean(np.where(y, np.log(p), np.log(1 - p))), np.mean((p - y) ** 2), np.mean((p > .5) == y)
def run(cols=FEATS, **kw):
    F = pd.concat([features(d, f"{y}_{WORLDS}", range(1, 8), **kw) for y in YEARS]); F = F[F.s1.notna()].copy(); F["y"] = F.s1 > F.s2
    F["p"] = np.nan
    for ev in F.event.unique():
        b, _ = fit(F[F.event != ev], cols=cols); m = F.event == ev; F.loc[m, "p"] = predict(F[m], b, cols)[1]
    return F
if __name__ == "__main__":
    rows = []
    for H, W, lam in itertools.product([120, 240, 365, 600], [0.5, 1, 2, 4, 8], [3, 8]):
        F = run(H=H, W=W, lamA=lam, lamM=lam); L = F[F.rd >= 3]
        rows.append((H, W, lam, *met(F.p, F.y), *met(L.p, L.y)))
    T = pd.DataFrame(rows, columns="H W lam ll_all br_all acc_all ll_L32 br_L32 acc_L32".split()); T.to_csv(ROOT / "data/processed/tuning.csv", index=False)
    print(len(F), len(L)); print(T.sort_values("ll_all").head(12).round(4).to_string()); print(T.sort_values("ll_L32").head(8).round(4).to_string()); print(T.groupby("W")[["ll_all", "ll_L32"]].mean().round(4)); print(T.groupby("H")[["ll_all", "ll_L32"]].mean().round(4))
