"""Does re-learning the model's confidence during a tournament help? Prior = other years; update after each round."""
from concurrent.futures import ProcessPoolExecutor
from backtest import *
C = ["dA"]
def job(kw): return kw, run(cols=C, **kw)
if __name__ == "__main__":
    ks = [dict(H=h, W=w, lamA=l, lamM=3) for h in (365, 600, 900) for w in (2, 4, 6) for l in (1, 3)]
    with ProcessPoolExecutor(4) as ex: R = list(ex.map(job, ks))
    for kw, F in R: print(kw, "all %.4f %.4f %.3f" % met(F.p, F.y), "| L32 %.4f %.4f %.3f" % met(F.p[F.rd >= 3], F.y[F.rd >= 3]))
    F = [f for k, f in R if k["H"] == 600 and k["W"] == 4 and k["lamA"] == 3][0]
    for ev, g in F.groupby("event"):
        b, H = fit(g, cols=C); print(ev[:4], "slope %.2f ± %.2f" % (b[0], H[0, 0] ** -.5))
    for tau in (0.01, .1, .2, .4, 1):
        P = []
        for ev, g in F.groupby("event"):
            b0, H0 = fit(F[F.event != ev], cols=C); prec = np.array([[1 / (tau ** 2 + 1 / H0[0, 0])]])
            for rd, h in g.groupby("rd"):
                past = g[g.rd < rd]; b = fit(past, b0, prec, cols=C)[0] if len(past) else b0
                P.append(pd.Series(predict(h, b, C)[1], h.index).to_frame("p").assign(y=h.y, rd=rd))
        P = pd.concat(P); L = P[P.rd >= 3]; print("tau", tau, "all %.4f %.4f %.3f" % met(P.p, P.y), "| L32 %.4f %.4f %.3f" % met(L.p, L.y))
