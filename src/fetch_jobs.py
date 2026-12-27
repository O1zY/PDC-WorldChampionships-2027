"""Unpack a Firecrawl batch export (jsonl of raw wikitext pages) into data/raw/wiki/."""
import json, sys
from pathlib import Path
from urllib.parse import urlparse, parse_qs
out = Path(__file__).resolve().parents[1] / "data/raw/wiki"; out.mkdir(parents=True, exist_ok=True)
for f in sys.argv[1:]:
    for l in open(f):
        d = json.loads(l); t = d.get("content") or ""
        name = parse_qs(urlparse(d["url"]).query).get("title", ["?"])[0].replace("/", "_") if "title=" in d["url"] else d["url"].split("/")[-1]
        if len(t) < 3000: print("skip", name, len(t), t[:80].replace("\n", " ")); continue
        (out / f"{name}.txt").write_text(t)
