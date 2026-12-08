#!/usr/bin/env python3
"""Look up each streaming-era film's soundtrack album on Last.fm and write streaming_lastfm.csv.

This is the "music outshines the film" measure: soundtrack listeners on Last.fm,
compared later with the film's IMDb vote count (both are rough "how many people
engaged with it" counts).

Needs a free Last.fm API key (https://www.last.fm/api/account/create). Never commit it.
    export LASTFM_API_KEY=...        # or put it in a gitignored .env and source it
    python3 fetch_lastfm.py

Matching, per film:
  1. album.search for "<film>" and "<film> soundtrack".
  2. Keep albums whose name contains the film title and looks like a soundtrack
     (soundtrack, motion picture, music from, score, OST...) or whose artist is
     "Various Artists".
  3. album.getInfo on up to 5 of those; take the one with the most listeners.
Anything without a clean pick is flagged in `match_note`. Manual picks go in OVERRIDES.
"""
import csv
import json
import os
import re
import sys
import time
import unicodedata
import urllib.parse
import urllib.request
from pathlib import Path

HERE = Path(__file__).parent
FRAME = HERE / "streaming_imdb.csv"
OUT = HERE / "streaming_lastfm.csv"
API = "https://ws.audioscrobbler.com/2.0/"
PAUSE = 0.25          # Last.fm asks for well under 5 requests a second
MAX_INFO = 5

SOUNDTRACK_WORDS = ("soundtrack", "motion picture", "music from", "music inspired", "score",
                    "ost", "original cast", "songs from", "film")

# film title -> (artist, album) exactly as on Last.fm, for picks the rule gets wrong.
OVERRIDES = {}


def norm(s):
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower().replace("&", " and ")
    return " ".join(re.sub(r"[^a-z0-9]+", " ", s).split())


def call(key, **params):
    params.update(api_key=key, format="json", autocorrect=1)
    url = API + "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={"User-Agent": "GardenStateIndex/0.1 (personal research script)"})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                data = json.load(r)
            time.sleep(PAUSE)
            if "error" in data:
                if data["error"] == 29:          # rate limited
                    time.sleep(5)
                    continue
                return {}
            return data
        except Exception:
            time.sleep(2 * (attempt + 1))
    return {}


def info(key, artist, album):
    a = call(key, method="album.getinfo", artist=artist, album=album).get("album", {})
    if not a:
        return None
    return {"lfm_artist": a.get("artist", artist), "lfm_album": a.get("name", album),
            "lfm_listeners": int(a.get("listeners", 0) or 0),
            "lfm_playcount": int(a.get("playcount", 0) or 0), "lfm_url": a.get("url", "")}


def lookup(key, film):
    if film in OVERRIDES:
        hit = info(key, *OVERRIDES[film])
        return hit, "manual override" if hit else "override not found"
    title = norm(film).removeprefix("the ")
    seen, cands = set(), []
    for q in (film, f"{film} soundtrack"):
        res = call(key, method="album.search", album=q, limit=30)
        for a in res.get("results", {}).get("albummatches", {}).get("album", []):
            name, artist = a.get("name", ""), a.get("artist", "")
            k = (artist.lower(), name.lower())
            if k in seen or title not in norm(name):
                continue
            seen.add(k)
            if any(w in norm(name).split() or w in norm(name) for w in SOUNDTRACK_WORDS) \
                    or artist.lower() == "various artists":
                cands.append((artist, name))
    hits = [h for h in (info(key, a, n) for a, n in cands[:MAX_INFO]) if h]
    if not hits:
        return None, "NO MATCH" if not cands else "candidates had no info"
    hits.sort(key=lambda h: -h["lfm_listeners"])
    best, note = hits[0], ""
    if len(hits) > 1 and hits[1]["lfm_listeners"] >= 0.5 * best["lfm_listeners"]:
        note = f"close second: {hits[1]['lfm_artist']} - {hits[1]['lfm_album']} ({hits[1]['lfm_listeners']:,})"
    return best, note


def main():
    key = os.environ.get("LASTFM_API_KEY")
    if not key:
        sys.exit("Set LASTFM_API_KEY first (see the docstring).")
    films = list(csv.DictReader(FRAME.open()))
    rows = []
    for i, f in enumerate(films, 1):
        hit, note = lookup(key, f["film"])
        row = {"film": f["film"], "year": f["year"], "imdb_id": f["imdb_id"],
               "lfm_artist": "", "lfm_album": "", "lfm_listeners": "", "lfm_playcount": "", "lfm_url": ""}
        row.update(hit or {})
        row["match_note"] = note
        rows.append(row)
        print(f"[{i}/{len(films)}] {f['film']}: {row['lfm_album'] or '-'} {row['lfm_listeners']} {note}")
    with OUT.open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    flagged = sum(1 for r in rows if r["match_note"])
    print(f"wrote {OUT.name}: {len(rows)} films, {flagged} flagged for review")


if __name__ == "__main__":
    main()
