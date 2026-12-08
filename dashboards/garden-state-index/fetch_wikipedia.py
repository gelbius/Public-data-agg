#!/usr/bin/env python3
"""Wikipedia attention to each film's soundtrack vs. the film itself -> streaming_wikipedia.csv.

The "music outshines the film" measure: English Wikipedia pageviews of the soundtrack
article(s) divided by pageviews of the film article, same window for both
(Jan 2016 - Dec 2025; the pageview API starts mid-2015). Human traffic only ("user").

Articles come from Wikidata (CC0): the film's "soundtrack release" (P406), or any
album item whose "soundtrack of" / "part of" points at the film. A film with several
soundtrack articles (songs album + score album) gets their views summed.
Films with no soundtrack article get a blank ratio and a note, not a zero.

Run after fetch_metascore.py:  python3 fetch_wikipedia.py
"""
import csv
import json
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

HERE = Path(__file__).parent
FRAME = HERE / "streaming_metascore.csv"
OUT = HERE / "streaming_wikipedia.csv"
UA = {"User-Agent": "GardenStateIndex/0.1 (https://github.com/gelbius/public-data-agg)"}
START, END = "20160101", "20251231"
PAUSE = 1.0
NOT_ALBUMS = {"Pi's_Lullaby"}   # single songs Wikidata links as soundtracks
CACHE = Path.home() / ".cache" / "garden_state_pageviews.json"   # resumable; not in the repo

QUERY = """SELECT ?film ?filmArt ?stArt WHERE {{
  VALUES ?film {{ {vals} }}
  OPTIONAL {{ ?filmArt schema:about ?film ; schema:isPartOf <https://en.wikipedia.org/> }}
  OPTIONAL {{ {{ ?film wdt:P406 ?st }} UNION {{ ?st wdt:P1080|wdt:P942 ?film ; wdt:P31/wdt:P279* wd:Q482994 }}
             ?stArt schema:about ?st ; schema:isPartOf <https://en.wikipedia.org/> }}
}}"""


def get(url, data=None):
    for attempt in range(8):
        try:
            req = urllib.request.Request(url, data=data, headers=UA)
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return {}
            wait = e.headers.get("Retry-After")
            time.sleep(int(wait) if wait and wait.isdigit() else min(15 * 2 ** attempt, 300))
        except (urllib.error.URLError, TimeoutError):
            time.sleep(10)
    raise RuntimeError(f"gave up on {url}")


_cache = json.loads(CACHE.read_text()) if CACHE.exists() else {}


def title(article_url):
    return urllib.parse.unquote(article_url.rsplit("/wiki/", 1)[1])


def views(article):
    if article in _cache:
        return _cache[article]
    a = urllib.parse.quote(article.replace(" ", "_"), safe="")
    d = get("https://wikimedia.org/api/rest_v1/metrics/pageviews/per-article/en.wikipedia/"
            f"all-access/user/{a}/monthly/{START}/{END}")
    time.sleep(PAUSE)
    _cache[article] = sum(i["views"] for i in d.get("items", []))
    CACHE.parent.mkdir(parents=True, exist_ok=True)
    CACHE.write_text(json.dumps(_cache))
    return _cache[article]


def main():
    films = list(csv.DictReader(FRAME.open()))
    vals = " ".join("wd:" + f["wikidata"] for f in films)
    body = urllib.parse.urlencode({"query": QUERY.format(vals=vals), "format": "json"}).encode()
    res = get("https://query.wikidata.org/sparql", data=body)["results"]["bindings"]
    arts = {}
    for b in res:
        q = b["film"]["value"].rsplit("/", 1)[-1]
        a = arts.setdefault(q, {"film": None, "st": set()})
        if "filmArt" in b:
            a["film"] = title(b["filmArt"]["value"])
        if "stArt" in b:
            a["st"].add(title(b["stArt"]["value"]))

    rows = []
    for i, f in enumerate(films, 1):
        a = arts.get(f["wikidata"], {"film": None, "st": set()})
        fv = views(a["film"]) if a["film"] else 0
        st = sorted(a["st"] - {a["film"]} - NOT_ALBUMS)
        sv = sum(views(s) for s in st)
        note = "" if st else "no soundtrack article"
        # The pageview API counts the exact title only; a Wikidata sitelink that is now a
        # redirect shows near-zero views. Flag rather than trust it.
        if st and (sv < 2000 or fv < 100_000):
            note, st = "suspect title (likely a redirect); check by hand", []
        rows.append({"film": f["film"], "year": f["year"], "imdb_id": f["imdb_id"],
                     "film_article": a["film"] or "", "film_views": fv,
                     "soundtrack_articles": " | ".join(st), "soundtrack_views": sv if st else "",
                     "wiki_ratio": round(sv / fv, 4) if st and fv else "", "note": note})
        print(f"[{i}/{len(films)}] {f['film']}: film {fv:,}  soundtrack {sv:,}  {note}")

    with OUT.open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print(f"wrote {OUT.name}: {sum(1 for r in rows if r['wiki_ratio'] != '')}/{len(rows)} with a ratio")


if __name__ == "__main__":
    main()
