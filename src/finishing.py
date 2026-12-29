"""The main model from the last 16 on: three-dart average plus checkout percentage, and the test of what checkout % adds.

  python src/finishing.py test            compare average-only with average + checkout %
  python src/finishing.py add page.json   refresh the checkout table from a saved event page
  python src/finishing.py lock 5          freeze the round, once forecast.py has paired it -> data/forecasts_finishing/round5.json

Checkout percentages are from Darts Orakel (dartsorakel.com). Their table is not republished here: it is read from
data/private/checkout_raw.csv (eid, title, n1, c1, s1, s2, n2, c2: one row per match), which git ignores.
"""
import os; os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
import collections, datetime as dt, json, re, sys, warnings; warnings.filterwarnings("ignore")
from concurrent.futures import ProcessPoolExecutor
from model import *
from backtest import met
from forecast import EV, BO, CFG
RAWCO = ROOT / "data/private/checkout_raw.csv"; OUT = ROOT / "data/forecasts_finishing"
SET = (600, 1, 300)  # half-life in days, extra weight for this tournament, darts of shrinkage: the middle setting, chosen before seeing results
ALIAS2 = {"hugo leung man lok": "man lok leung"}
ROW = re.compile(r"^(.*?)\s*\((\d+(?:\.\d+)?)%\)\s*(\d+)\s*-\s*(\d+)\s*(.*?)\s*\((\d+(?:\.\d+)?)%\)$")
nm = lambda n: ALIAS2.get(norm(n), norm(n))

def add(path):
    """saved Firecrawl result(s) of dartsorakel.com/events/checkout-percentage/<id>, table rows as text."""
    j = json.loads(Path(path).read_text()); C = pd.read_csv(RAWCO)
    for o in j.get("ops") or [j]:
        D = o.get("data") or o; eid = int(re.search(r"checkout-percentage/(\d+)", D["metadata"]["sourceURL"]).group(1))
        title = D["metadata"]["title"].replace(" Checkout Percentage - Darts Orakel", "")
        m = [ROW.match(x.replace("Match stats", "").strip()) for x in D["parsed"]["r"]]
        new = pd.DataFrame([(eid, title, norm(x[1]), float(x[2]), int(x[3]), int(x[4]), norm(x[5]), float(x[6])) for x in m if x], columns=C.columns)
        old = (C.eid == eid).sum(); assert len(new) >= old, f"{title}: {len(new)} matches, had {old}"
        C = pd.concat([C[C.eid != eid], new]); print(title, old, "->", len(new), "matches")
    C.sort_values("eid", kind="stable").to_csv(RAWCO, index=False)

def checkouts(d):
    """one row per player per match, joined to our events by pairing and score; darts at doubles worked out from legs won / checkout %."""
    C = pd.read_csv(RAWCO); C = C[~C.title.str.contains("Irish|Girls|Qualifier|ANZ")].copy()
    for k in ("n1", "n2"): C[k] = C[k].map(nm)
    pl = d[d.played]; key = lambda a, b, s, t: frozenset(((a, int(s)), (b, int(t)))); ix = collections.defaultdict(list); found = {}
    for r in pl.itertuples(): ix[key(r.n1, r.n2, r.s1, r.s2)].append(r)
    for e, g in C.groupby("eid"):
        v = collections.Counter(m.event for r in g.itertuples() for m in ix.get(key(r.n1, r.n2, r.s1, r.s2), []) if abs(int(m.event[:4]) - int(r.title[:4])) <= 1 and "series" not in m.event)
        if v and v.most_common(1)[0][1] >= min(5, .1 * len(g)): ev = v.most_common(1)[0][0]; found[e] = ev, pl[pl.event == ev].date.min()
    rows = []
    for e, g in C.groupby("eid"):
        t = g.title.iloc[0]
        if e in found: ev, day = found[e]
        else:  # not in our match file: place it between its neighbours in the site's running order
            lo, hi = max(x for x in found if x < e), min(x for x in found if x > e); a, b = found[lo][1], found[hi][1]
            ev, day = f"DO{e}_{t}", a + (b - a) * ((e - lo) / (hi - lo))
        im = {key(m.n1, m.n2, m.s1, m.s2): m for m in pl[pl.event == ev].itertuples()}
        for r in g.itertuples():
            m = im.get(key(r.n1, r.n2, r.s1, r.s2)); sets = (m is not None and m.unit == "sets") or "World Champ" in t or "Grand Prix" in t
            legs = (3 * r.s1 + 1.2 * r.s2, 3 * r.s2 + 1.2 * r.s1) if sets else (r.s1, r.s2)
            for n, c, l in ((r.n1, r.c1, legs[0]), (r.n2, r.c2, legs[1])):
                rows.append(dict(event=ev, date=m.date if m is not None else day, rd_no=m.rd_no if m is not None else 99, n=n, c=c, att=l / (c / 100) if c > 0 else 4.))
    return pd.DataFrame(rows)

class Finishing:
    """pre-match checkout rating, in points of checkout %: ridge regression on player + event, weighted by darts thrown and recency."""
    def __init__(s, X, when, event, before=None, H=600, W=1, lam=300):
        cur = (X.event == event) & ((X.rd_no < before) if before is not None else (X.date < when))
        x = X[((X.event != event) & (X.date < when) & (X.date > when - pd.Timedelta(days=1500))) | cur]
        w = x.att.values * .5 ** ((when - x.date).dt.days.values / H); w = np.where(x.event.values == event, w * W, w)
        n = pd.unique(x.n); s.ix = {a: i for i, a in enumerate(n)}; P = len(n); ev = pd.unique(x.event); ei = {a: i for i, a in enumerate(ev)}
        i, e, v = x.n.map(s.ix).values, P + x.event.map(ei).values, x.c.values - 38; G = np.zeros((P + len(ev),) * 2); r = np.zeros(P + len(ev))
        for a, b in ((i, i), (e, e), (i, e), (e, i)): np.add.at(G, (a, b), w)
        np.add.at(r, i, w * v); np.add.at(r, e, w * v)
        G[np.arange(P), np.arange(P)] += lam; G[np.arange(P, len(G)), np.arange(P, len(G))] += 5; s.C = np.linalg.solve(G, r)[:P]
    def get(s, n): return s.C[s.ix[n]] if n in s.ix else 0.

def table(d, X, ev, rounds):
    F = features(d, ev, rounds, **CFG); F = F[F.s1.notna()].copy(); when = d[d.event == ev].groupby("rd_no").date.min(); F["dC"] = 0.
    for rd in F.rd.unique():
        q = Finishing(X, when[rd], ev, rd, *SET); m = F.rd == rd; F.loc[m, "dC"] = [(q.get(norm(a)) - q.get(norm(b))) / 5 for a, b in zip(F.p1[m], F.p2[m])]
    return F
def wide(d, X, ev):
    g = d[(d.event == ev) & d.played & d.a1.notna() & d.a2.notna() & (d.unit != "sets")]
    if len(g) < 20: return None
    t = g.date.min(); R = Ratings(d, t, ev, **CFG); q = Finishing(X, t, ev, None, *SET)
    return pd.DataFrame([dict(event=ev, s1=r.s1, s2=r.s2, dA=(R.get(r.n1)[0] - R.get(r.n2)[0]) / 5, dC=(q.get(r.n1) - q.get(r.n2)) / 5) for r in g.itertuples()])
def loyo(F, cols):
    p = np.zeros(len(F))
    for e in F.event.unique():
        b, _ = fit(F[F.event != e], cols=cols); m = (F.event == e).values; p[m] = predict(F[m], b, cols)[1]
    return p

def past(d, X):
    with ProcessPoolExecutor(4) as ex: return pd.concat(ex.map(table, *zip(*[(d, X, f"{y}_{WORLDS}", range(1, 8)) for y in range(2022, 2027)])), ignore_index=True)

def test():
    d = round_numbers(load()); X = checkouts(d); F = past(d, X); y = (F.s1 > F.s2).values; rows = []
    print(f"{len(X) // 2} matches, about {X.att.sum():,.0f} darts at doubles")
    for name, cols in (("Average only", ["dA"]), ("Average + checkout %", ["dA", "dC"]), ("Checkout % only", ["dC"])):
        p = loyo(F, cols)
        for lab, m in (("all rounds", F.rd >= 1), ("last 32 on", F.rd >= 3), ("last 16 on", F.rd >= 4)):
            ll, br, _ = met(p[m], y[m]); rows.append((name, lab, int(((p > .5) == y)[m].sum()), int(m.sum()), round(ll, 4), round(br, 4)))
    T = pd.DataFrame(rows, columns="model rounds right matches log_loss brier".split()); T.to_csv(ROOT / "data/processed/finishing.csv", index=False); print(T.to_string(index=False))
    evs = [e for e in d.event.unique() if int(e[:4]) >= 2022 and WORLDS not in e and "series" not in e and "Premier" not in e]
    with ProcessPoolExecutor(4) as ex: W = pd.concat([w for w in ex.map(wide, [d] * len(evs), [X] * len(evs), evs) if w is not None])
    for n, D in (("Worlds", F), ("Worlds, last 32 on", F[F.rd >= 3]), ("other events since 2022", W)):
        b, H = fit(D, cols=["dA", "dC"], ridge=.01); z = b / np.sqrt(np.diag(np.linalg.inv(H))); print(f"{n}: {len(D)} matches, weight / standard error: average {z[0]:.1f}, checkout {z[1]:.1f}")

def build(rnd):
    d = round_numbers(load()); X = checkouts(d); now = table(d, X, EV, range(1, rnd)); b, _ = fit(pd.concat([past(d, X), now]), cols=["dA", "dC"])
    when = d[(d.event == EV) & (d.rd_no == rnd)].date.min(); R = Ratings(d, when, EV, before_round=rnd, **CFG); q = Finishing(X, when, EV, rnd, *SET); out = []
    for m in json.loads((ROOT / f"data/forecasts/round{rnd}.json").read_text())["matches"]:
        a, c = norm(m["p1"]), norm(m["p2"]); ps = 1 / (1 + np.exp(-(b[0] * (R.get(a)[0] - R.get(c)[0]) + b[1] * (q.get(a) - q.get(c))) / 5))
        out.append(dict(ix=m["ix"], p1=m["p1"], p2=m["p2"], prob1=round(float(p_match(ps, BO[rnd])), 4), checkout_rating1=round(float(38 + q.get(a)), 2), checkout_rating2=round(float(38 + q.get(c)), 2)))
        print(f"{m['p1']:20s} average only {m['prob1']:.1%}  with finishing {out[-1]['prob1']:.1%}  {m['p2']}")
    return dict(round=rnd, model="three-dart average plus checkout %", made=dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"), weights=dict(average=round(float(b[0]), 4), checkout=round(float(b[1]), 4)), matches=out)

if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "test": test()
    elif cmd == "add": add(sys.argv[2])
    else:
        rnd = int(sys.argv[2]); J = build(rnd); f = OUT / f"round{rnd}.json"
        if cmd == "lock":
            from update import sessions, RAW
            assert not f.exists(), "already frozen"; assert len(J["matches"]) == 2 ** (7 - rnd), "round not complete"
            assert min(s for s, _ in sessions(RAW.read_text())[rnd]) > dt.datetime.now(dt.timezone.utc), "round has already started"
            f.write_text(json.dumps(J, indent=1)); print("frozen", f)
