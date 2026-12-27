"""Commons photo + licence for each player -> docs/photos/*.jpg (square-ish, face-weighted crop) and data/photos/players.json"""
import json, re, time, io, urllib.error, urllib.parse, urllib.request
from pathlib import Path
from PIL import Image
ROOT = Path(__file__).resolve().parents[1]; UA = {"User-Agent": "darts-forecast-script/1.0"}
def get(u):
    """Waits as long as the server asks (Retry-After) when rate-limited."""
    for k in range(6):
        try: return urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=30).read()
        except urllib.error.HTTPError as e:
            err = e
            if e.code != 429: raise
            w = int(e.headers.get("Retry-After") or 20) + 2; print("rate-limited, waiting", w, flush=True); time.sleep(min(w, 60))
    raise err
api = lambda host, **q: json.loads(get(f"https://{host}/w/api.php?" + urllib.parse.urlencode(dict(action="query", format="json", redirects=1, **q))))
names = list(json.loads((ROOT / "data/forecasts/round3.json").read_text())["players"])
AMB = {"Scott Williams", "Gary Anderson", "Ross Smith", "Justin Hood"}
tl = {n: n + (" (darts player)" if n in AMB else "") for n in names}
r = api("en.wikipedia.org", prop="pageimages|description", piprop="thumbnail|name", pithumbsize=330, pilimit=50, titles="|".join(tl.values()))["query"]
back = {v: k for k, v in tl.items()}; out = {}
files = "|".join("File:" + p["pageimage"] for p in r["pages"].values() if "pageimage" in p)
lic = {p["title"][5:].replace(" ", "_"): p["imageinfo"][0]["extmetadata"] for p in api("en.wikipedia.org", prop="imageinfo", iiprop="extmetadata", titles=files)["query"]["pages"].values()}
for p in r["pages"].values():
    n = back.get(p["title"]) or (p["title"] if p["title"] in tl else None); 
    if not n or "thumbnail" not in p: print("no photo:", p["title"], p.get("description")); continue
    assert "darts" in p.get("description", ""), p
    e = lic[p["pageimage"]]; time.sleep(1)
    slug = re.sub(r"\W+", "-", n.lower()); im = Image.open(io.BytesIO(get(p["thumbnail"]["source"]))).convert("RGBA")
    bg = Image.new("RGBA", im.size, "#e9d9b0"); bg.alpha_composite(im); im = bg.convert("RGB")
    im.crop((0, 0, im.width, min(im.height, int(im.width * 1.35)))).save(ROOT / f"docs/photos/{slug}.jpg", quality=84)
    out[n] = dict(file=f"photos/{slug}.jpg", by=re.sub("<[^>]*>", "", e["Artist"]["value"]).strip().split(",")[0], lic=e["LicenseShortName"]["value"], src=p["pageimage"])
(ROOT / "data/photos/players.json").write_text(json.dumps(out, indent=1, ensure_ascii=False)); print(len(out), "photos")
