#!/usr/bin/env python3
"""Pull Metascores for the streaming-era sample from Wikidata and write streaming_metascore.csv.

Wikidata (CC0) records Metacritic scores as "review score" (P444) claims qualified by
"review score by: Metacritic" (Q150248), usually with the critic-review count (P7887)
and the date the score was read (P585). This avoids scraping Metacritic directly.

Run after fetch_imdb.py:  python3 fetch_metascore.py
Films Wikidata lacks go in MANUAL with the Metacritic URL they came from.
"""
import csv
import json
import urllib.parse
import urllib.request
from pathlib import Path

HERE = Path(__file__).parent
IMDB = HERE / "streaming_imdb.csv"
OUT = HERE / "streaming_metascore.csv"
ENDPOINT = "https://query.wikidata.org/sparql"
METACRITIC = "Q150248"

# imdb_id -> (metascore, critic_reviews, metacritic_url), for films Wikidata lacks.
MANUAL = {
    "tt0790770": ("64", "39", "https://www.metacritic.com/movie/miles-ahead/"),     # Miles Ahead, read 2026-12-08
    "tt1321510": ("84", "55", "https://www.metacritic.com/movie/in-the-heights/"),  # In the Heights, read 2026-12-08
}

QUERY = """SELECT ?imdb ?item ?mcid ?score ?n ?date WHERE {{
  VALUES ?imdb {{ {ids} }}
  ?item wdt:P345 ?imdb .
  OPTIONAL {{ ?item wdt:P1712 ?mcid }}
  OPTIONAL {{ ?item p:P444 ?st . ?st ps:P444 ?score ; pq:P447 wd:{mc} .
             OPTIONAL {{ ?st pq:P7887 ?n }} OPTIONAL {{ ?st pq:P585 ?date }} }}
}}"""


def main():
    films = list(csv.DictReader(IMDB.open()))
    ids = " ".join(f'"{f["imdb_id"]}"' for f in films)
    body = urllib.parse.urlencode({"query": QUERY.format(ids=ids, mc=METACRITIC), "format": "json"}).encode()
    req = urllib.request.Request(ENDPOINT, data=body,
                                 headers={"User-Agent": "GardenStateIndex/0.1 (personal research script)"})
    rows = json.load(urllib.request.urlopen(req, timeout=120))["results"]["bindings"]

    best = {}  # imdb_id -> latest-dated score claim
    for b in rows:
        v = {k: x["value"] for k, x in b.items()}
        cur = best.get(v["imdb"])
        if cur is None or ("score" in v and v.get("date", "") >= cur.get("date", "")) or "score" not in cur:
            best[v["imdb"]] = v

    out, missing = [], []
    for f in films:
        v = best.get(f["imdb_id"], {})
        if f["imdb_id"] in MANUAL:
            score, n, url = MANUAL[f["imdb_id"]]
            src, date = "metacritic (manual)", "2026-12-08"
        elif "score" in v:
            score = v["score"].split("/")[0]
            n, date, src = v.get("n", ""), v.get("date", "")[:10], "wikidata"
            url = f"https://www.metacritic.com/{v['mcid']}/" if "mcid" in v else ""
        else:
            score = n = date = src = ""
            url = f"https://www.metacritic.com/{v['mcid']}/" if "mcid" in v else ""
            missing.append(f["film"])
        out.append({"film": f["film"], "year": f["year"], "imdb_id": f["imdb_id"],
                    "metascore": score, "critic_reviews": n, "as_of": date,
                    "source": src, "metacritic_url": url,
                    "wikidata": v.get("item", "").rsplit("/", 1)[-1]})

    with OUT.open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(out[0]))
        w.writeheader()
        w.writerows(out)
    print(f"wrote {OUT.name}: {len(out) - len(missing)}/{len(out)} with a Metascore")
    for m in missing:
        print("  missing:", m)


if __name__ == "__main__":
    main()
