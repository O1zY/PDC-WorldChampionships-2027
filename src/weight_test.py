"""How much extra should a match at this World Championship count? (last 32 onwards, 5 past championships)"""
from concurrent.futures import ProcessPoolExecutor
from backtest import *
def job(w): F = run(cols=["dA"], H=600, W=w, lamA=3, lamM=3); L = F[F.rd >= 3]; return dict(w=w, brier=round(met(L.p, L.y)[1], 4), ll=round(met(L.p, L.y)[0], 4), right=int(((L.p > .5) == L.y).sum()), n=len(L))
if __name__ == "__main__":
    with ProcessPoolExecutor(4) as ex: R = list(ex.map(job, [0.01, 1, 2, 4, 8, 16]))
    pd.DataFrame(R).to_csv(ROOT / "data/processed/weights.csv", index=False); print(pd.DataFrame(R).to_string())
