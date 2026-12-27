"""This year's rounds 1-2 as an out-of-sample test, plus how the model copes when it barely knows a player."""
from forecast import *; from backtest import met, run
d = round_numbers(load()); F = training(d); F = F[F.s1.notna()]; b, _ = fit(F, cols=COLS)
x = features(d, EV, range(1, 8), **CFG); x = x[x.s1.notna()].copy(); x["p"] = predict(x, b, COLS)[1]; x["y"] = x.s1 > x.s2
for r, g in x.groupby("rd"):
    s1, s2 = g.seed1.fillna(99), g.seed2.fillna(99); m = s1 != s2
    print("2027 R", r, len(g), "ll %.3f brier %.3f acc %.3f" % met(g.p, g.y), "| correct", int(((g.p > .5) == g.y).sum()), "| seed rule %.3f on %d" % (((s1 < s2) == g.y)[m].mean(), m.sum()))
print(x.assign(q=np.where(x.y, x.p, 1 - x.p)).nsmallest(8, "q")[["rd", "p1", "s1", "s2", "p2", "q"]].round(2).to_string())
B = run(cols=COLS, **CFG); B["thin"] = np.minimum(B.ev1, B.ev2)
for lo, hi in ((0, 4), (4, 10), (10, 25), (25, 999)):
    g = B[(B.thin >= lo) & (B.thin < hi) & (B.rd >= 2)]; print("evidence", lo, hi, len(g), "ll %.3f brier %.3f acc %.3f" % met(g.p, g.y), "mean fav p %.3f" % np.maximum(g.p, 1 - g.p).mean())
