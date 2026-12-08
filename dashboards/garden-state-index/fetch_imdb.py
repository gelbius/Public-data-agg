#!/usr/bin/env python3
"""Match streaming_frame.csv to IMDb's official datasets and write streaming_imdb.csv.

Uses IMDb's non-commercial datasets (https://developer.imdb.com/non-commercial-datasets/),
personal and non-commercial use only. Download first:

    curl -O https://datasets.imdbws.com/title.basics.tsv.gz
    curl -O https://datasets.imdbws.com/title.ratings.tsv.gz

Run:  python3 fetch_imdb.py /path/to/dataset/folder

Matching: normalized title (primary or original) + feature film + release year within
one year. Exact year wins; ties go to the most-voted title. Anything not a clean,
single exact-year match is flagged in `match_note` for a human to check.
Manual fixes go in OVERRIDES (film title -> IMDb ID).
"""
import csv
import gzip
import re
import sys
import unicodedata
from pathlib import Path

HERE = Path(__file__).parent
FRAME = HERE / "streaming_frame.csv"
OUT = HERE / "streaming_imdb.csv"

# film title in streaming_frame.csv -> IMDb ID, for matches the rule gets wrong.
OVERRIDES = {
    "Sweeney Todd": "tt0408236",  # IMDb: Sweeney Todd: The Demon Barber of Fleet Street
}


def norm(title):
    t = unicodedata.normalize("NFKD", title).encode("ascii", "ignore").decode().lower()
    t = t.replace("&", " and ")
    t = re.sub(r"^(the|a|an) ", "", t)
    t = re.sub(r"[^a-z0-9]+", " ", t)
    return " ".join(t.split())


def main(folder):
    folder = Path(folder)
    frame = list(csv.DictReader(FRAME.open()))
    wanted = {norm(r["film"]) for r in frame}

    cands = {}  # norm title -> list of (tconst, title, year, genres)
    by_id = {}
    with gzip.open(folder / "title.basics.tsv.gz", "rt", encoding="utf-8") as f:
        next(f)
        for line in f:
            tconst, ttype, primary, original, _adult, start, _end, _rt, genres = line.rstrip("\n").split("\t")
            if ttype != "movie" and tconst not in OVERRIDES.values():
                continue
            year = int(start) if start.isdigit() else None
            rec = (tconst, primary, year, genres.replace("\\N", ""))
            if tconst in OVERRIDES.values():
                by_id[tconst] = rec
            for t in {norm(primary), norm(original)}:
                if t in wanted:
                    cands.setdefault(t, []).append(rec)

    ratings = {}
    with gzip.open(folder / "title.ratings.tsv.gz", "rt", encoding="utf-8") as f:
        next(f)
        for line in f:
            tconst, avg, votes = line.rstrip("\n").split("\t")
            ratings[tconst] = (float(avg), int(votes))

    rows = []
    for r in frame:
        year = int(r["year"])
        note = ""
        if r["film"] in OVERRIDES:
            pick, note = by_id.get(OVERRIDES[r["film"]]), "manual override"
        else:
            pool = [c for c in cands.get(norm(r["film"]), []) if c[2] and abs(c[2] - year) <= 1]
            pool = [c for c in pool if c[0] in ratings]
            pool.sort(key=lambda c: (c[2] != year, -ratings[c[0]][1]))
            pick = pool[0] if pool else None
            if not pick:
                note = "NO MATCH"
            else:
                if pick[2] != year:
                    note = f"year off by {pick[2] - year}"
                rivals = [c for c in pool[1:] if ratings[c[0]][1] >= 0.1 * ratings[pick[0]][1]]
                if rivals:
                    note = (note + "; " if note else "") + "also: " + ", ".join(f"{c[0]} ({c[2]})" for c in rivals)
        tconst, title, iyear, genres = pick if pick else ("", "", "", "")
        avg, votes = ratings.get(tconst, ("", ""))
        rows.append({"film": r["film"], "year": r["year"], "role": r["role"], "imdb_id": tconst,
                     "imdb_title": title, "imdb_year": iyear, "imdb_rating": avg,
                     "imdb_votes": votes, "imdb_genres": genres, "match_note": note})

    with OUT.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    flagged = [r for r in rows if r["match_note"]]
    print(f"wrote {OUT.name}: {len(rows)} films, {len(flagged)} flagged")
    for r in flagged:
        print(f"  {r['film']} ({r['year']}): {r['imdb_id']} {r['imdb_title']} - {r['match_note']}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else ".")
