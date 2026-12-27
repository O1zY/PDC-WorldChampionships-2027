"""Raw Wikipedia wikitext (data/raw/wiki/*.txt) -> one row per match with score, format and three-dart averages."""
import re, csv, unicodedata, sys
from pathlib import Path
from datetime import date
ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data/raw/wiki"
MONTHS = {m: i + 1 for i, m in enumerate("January February March April May June July August September October November December".split())}
MON = {**MONTHS, **{k[:3]: v for k, v in MONTHS.items()}}

def norm(n):
    n = unicodedata.normalize("NFKD", n).encode("ascii", "ignore").decode()
    n = re.sub(r"\(.*?\)", "", n).replace("'", "").replace("-", " ").replace(".", "").lower()
    n = re.sub(r"\s+", " ", n).strip()
    return ALIAS.get(n, n)
ALIAS = {"robert owen": "rob owen", "darius labanauskas": "darius labanauskas", "matt campbell": "matt campbell",
         "danny van trijp": "danny van trijp", "gerwyn price": "gerwyn price", "robert cross": "rob cross"}

FLAG = re.compile(r"\{\{(?:#invoke:DartsRankings\|)?PDCFlag[LR]?\|([^{}]*(?:\{\{[^{}]*\}\}[^{}]*)*)\}\}", re.I)

def player(s):
    """-> (display name, country, average) from a cell."""
    m = FLAG.search(s)
    if m:
        name = flag = avg = None
        for p in re.sub(r"\[\[([^|\]]*)\|([^\]]*)\]\]", r"\2", m.group(1)).replace("[[", "").replace("]]", "").split("|"):
            if "=" in p:
                k, v = [x.strip() for x in p.split("=", 1)]
                if k == "txt": name = v
                elif k == "flag": flag = v
                elif k == "avg": avg = v
                elif k == "1" and not name: name = v
            elif not name: name = p.strip()
        try: avg = float(re.sub(r"[^\d.]", "", avg)) if avg else None
        except ValueError: avg = None
        return name, flag, avg
    m = re.search(r"\{\{(?:flagicon|flagathlete)\|([^}|]*)[^}]*\}\}", s)
    flag = m.group(1) if m else None
    l = re.search(r"\[\[([^|\]]*)(?:\|([^\]]*))?\]\]", s)
    name = (l.group(2) or l.group(1)) if l else None
    a = re.search(r"(?<![\d.])(\d{2,3}\.\d{2})(?!\d)", s)
    return name, flag, float(a.group(1)) if a else None

def score(s):
    m = re.search(r"\d+", re.sub(r"<[^>]*>|\{\{[^}]*\}\}", "", s.replace("'", "")))
    return int(m.group()) if m else None

def finddate(s, year, worlds):
    m = re.search(r"(\d{1,2})(?:\s*(?:[–&,/-]|and)\s*\d{1,2})*\s+(" + "|".join(MON) + r")\b", s)
    if not m: return None
    d, mo = int(m.group(1)), MON[m.group(2)]
    y = year - 1 if worlds and mo >= 11 else year
    try: return date(y, mo, d)
    except ValueError: return None

def split_brackets(t):
    """yield each {{...TeamBracket...}} body, brace-matched."""
    for m in re.finditer(r"\{\{(?:#invoke:[^|{}]*\||[^{}|]*)?\s*\d+TeamBracket[^\n|]*", t):
        depth, i = 0, m.start()
        while i < len(t):
            if t.startswith("{{", i): depth += 1; i += 2; continue
            if t.startswith("}}", i):
                depth -= 1; i += 2
                if depth <= 0: break
                continue
            i += 1
        yield m.start(), t[m.start():i]

def parse(path):
    ev = path.stem; year = int(ev[:4]); worlds = "World_Darts_Championship" in ev
    t = path.read_text().replace("\\|", "|").replace("\\_", "_").replace("\\-", "-").replace("\\[", "[").replace("\\]", "]").replace("\\*", "*")
    t = re.sub(r"<ref[^>/]*/>|<ref.*?</ref>|<!--.*?-->", "", t, flags=re.S)
    rows, seen = [], set()
    evdate = finddate(t[:4000], year, worlds)
    for pos, b in split_brackets(t):
        head = t[max(0, pos - 1500):pos]
        hd = None
        for h in re.finditer(r"\d{1,2}(?:\s*[–-]\s*\d{1,2})?\s+(?:%s)" % "|".join(MONTHS), head): hd = finddate(h.group(), year, worlds) or hd
        sec = re.findall(r"^=+\s*(.*?)\s*=+\s*$", t[:pos], re.M); sec = sec[-1] if sec else ""
        parts = re.split(r"\n?\s*\|\s*(?=RD\d+(?:-(?:team|score|seed|leg|shift)\w*)?\s*=)", b)
        kv = {}
        for p in parts[1:]:
            k, v = p.split("=", 1); kv[k.strip()] = v.strip()
        for rd in sorted({int(re.match(r"RD(\d+)", k).group(1)) for k in kv}):
            title = kv.get(f"RD{rd}", "")
            bo = re.search(r"(?:best of|bo)\s*(\d+)\s*(sets|legs)?", title, re.I)
            ft = re.search(r"first to\s*(\d+)", title, re.I)
            d = finddate(title, year, worlds) or hd or evdate
            tm = {}
            for k, v in kv.items():
                m = re.match(rf"RD{rd}-(team|score|seed)0*(\d+)$", k)
                if m: tm.setdefault(int(m.group(2)), {})[m.group(1)] = v
            for i in range(1, max(tm, default=0) + 1, 2):
                a, c = tm.get(i, {}), tm.get(i + 1, {})
                pa, pc = player(a.get("team", "")), player(c.get("team", ""))
                sa, sc = score(a.get("score", "")), score(c.get("score", ""))
                if not (pa[0] and pc[0]): continue
                k0 = (frozenset((norm(pa[0]), norm(pc[0]))), tuple(sorted((sa or 0, sc or 0)))) + ((sec, d) if 'series' in ev or 'Premier' in ev else ())
                if k0 in seen: continue
                rt = re.sub(r"\{\{nowrap\|(?:1=)?|'''?|<[^>]*>", "", title).strip().split("\n")[0].strip("} ")
                rows.append(dict(event=ev, section=sec, rd=rd, slot=(i + 1) // 2, round=rt, date=d, best_of=int(bo.group(1)) if bo else (2 * int(ft.group(1)) - 1 if ft else ""),
                    unit=(bo.group(2) or "").lower() if bo else "", p1=pa[0], f1=pa[1] or "", a1=pa[2] or "", s1="" if sa is None else sa,
                    p2=pc[0], f2=pc[1] or "", a2=pc[2] or "", s2="" if sc is None else sc,
                    seed1=re.sub(r"\D", "", a.get("seed", "")), seed2=re.sub(r"\D", "", c.get("seed", ""))))
                seen.add(k0)
    # results tables (group stages, UK Open rounds, league nights): player, "a - b", player in consecutive cells
    if not re.search('Grand_Slam|UK_Open|Premier', ev): return rows
    t = re.sub(r'\{\{dart score\|(\d+)\|(\d+)[^}]*\}\}', r'\1 – \2', t)
    cur, last = evdate, 0
    for m in re.finditer(r"(\{\{[^{}]*PDCFlag[LR]?\|[^{}]*\}\})(?P<mid>[^{}]{1,140}?)(?=(\{\{[^{}]*PDCFlag[LR]?\|[^{}]*\}\}))", t):
        for h in re.finditer(r"\d{1,2}(?:\s*[–-]\s*\d{1,2})?\s+(?:%s)" % "|".join(MONTHS), t[last:m.start()]): cur = finddate(h.group(), year, worlds) or cur
        last = m.start()
        sc = re.search(r"(\d+)\s*[–-]\s*(\d+)", re.sub(r"\'\'+|<[^>]*>|style=\"[^\"]*\"", "", m.group("mid")))
        if not sc: continue
        pa, pc = player(m.group(1)), player(m.group(3)); s = (int(sc.group(1)), int(sc.group(2)))
        if not (pa[0] and pc[0]) or max(s) > 20 or s[0] == s[1] or pa[2] is None or pc[2] is None: continue
        key = (frozenset((norm(pa[0]), norm(pc[0]))), tuple(sorted(s))) + ((cur,) if "Premier" in ev else ())
        if key in seen: continue
        seen.add(key)
        rows.append(dict(event=ev, section="table", rd=0, slot=0, round="table", date=cur, best_of="", unit="", p1=pa[0], f1=pa[1] or "", a1=pa[2], s1=s[0],
            p2=pc[0], f2=pc[1] or "", a2=pc[2], s2=s[1], seed1="", seed2=""))
    return rows

if __name__ == "__main__":
    out = []
    for p in sorted(RAW.glob("*.txt")):
        r = parse(p); out += r
        ok = sum(1 for x in r if x["a1"] != "" and x["a2"] != "")
        print(f"{p.stem:48s} {len(r):4d} matches {ok:4d} with averages  dates {min((x['date'] for x in r if x['date']), default=None)} .. {max((x['date'] for x in r if x['date']), default=None)}")
    with open(ROOT / "data/processed/matches.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(out[0])); w.writeheader(); w.writerows(out)
    print(len(out), "matches total")
