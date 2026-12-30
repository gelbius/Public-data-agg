"""Dashboard 05 - U.S. railroads, 1827 to today: every line on a map you can zoom and scrub through time.

Inputs (data/railroads/):
  mileage.csv    official yearly route miles (Census, Historical Statistics: Q15 to 1889, Q287 from 1890)
  network.json   facts about the packed map, written by tools/railroads/prepare.py
  rails.bin      the map itself: every line, when it was built, and whether it is in service today
  base.json      state outlines, lakes and cities, written by tools/railroads/basemap.py
  moments.json   the hand-written stops on the timeline

The maps change rarely, so nothing here is refreshed by the daily job.
"""
import csv
import json
from pathlib import Path

TITLE = "Two Hundred Years of American Railroads"
SLUG = "railroads"
ORDER = 5
DESCRIPTION = "Swipe through time and zoom into any town to watch the U.S. rail network get built, peak and shrink."

START = 1827.0           # first railroads on the map
TODAY = 2026.8           # date of the U.S. DOT map (October 19, 2026)
MAP_DATE = "2026-10-19"
EARTH_MILES = 24901      # equator
TENS = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve"]


def fill(text, facts):
    for k, v in facts.items():
        text = text.replace("{" + k + "}", str(v))
    return text


def compute(data_dir):
    d = Path(data_dir)
    net = json.loads((d / "network.json").read_text())
    story = json.loads((d / "moments.json").read_text())
    rows = [(int(r["year"]), r["as_of"], int(r["miles"]), r["series"]) for r in csv.DictReader((d / "mileage.csv").open())]

    q15 = {y: m for y, _, m, s in rows if s == "Q15"}
    q287 = {(y, a): m for y, a, m, s in rows if s == "Q287"}  # 1916 has two readings: June 30 and December 31
    # one continuous record: Q15 (end of year) to 1889, then Q287 (June 30, later December 31)
    series = [[START, 0]] + [[y + 1.0, m] for y, m in sorted(q15.items()) if y <= 1889]
    series += [[y + (1.0 if a == "12-31" else .5), m] for (y, a), m in q287.items() if y >= 1891]
    series.sort()

    peak_t, peak = max(series, key=lambda p: p[1])
    gains = {y: q15[y] - q15[y - 1] for y in q15 if y - 1 in q15}
    best = max(gains, key=gains.get)
    today = net["main_miles"] + net["industrial_miles"]
    share = round(net["share_by_metres"]["300"] * 100)
    last_t = series[-1][0]

    facts = {"best_year": best, "best_gain": f"{gains[best]:,}", "peak": f"{peak:,}", "share": share,
             "laps": TENS[int(peak // EARTH_MILES)]}
    moments = [{**m, "when": fill(m["when"], facts), "text": fill(m["text"], facts)} for m in story["moments"]]
    finale = {k: fill(v, facts) if isinstance(v, str) else v for k, v in story["finale"].items()}

    # the "Show the data" table: every tenth year, plus the peak and today
    at = {}
    for t, m in series[1:]:
        at[int(t - .01)] = m
    at[1890] = q287[(1890, "06-30")]
    table = [[str(y), at[y]] for y in range(1830, 1971, 10) if y in at]
    table.append([f"{int(peak_t)} (peak)", peak])
    table.append(["2026 (our estimate)", round(today, -3)])
    table.sort(key=lambda r: r[0])

    s = net["share_by_metres"]
    return {
        "title": TITLE, "slug": SLUG, "description": DESCRIPTION, "fetched": MAP_DATE,
        "hub_headline": f"The network peaked at {peak:,} miles in {int(peak_t)}. About {share}% of the 1911 map is still in service.",
        "files": ["rails.bin", "base.json"],
        "start": START, "end": TODAY, "peak": [peak_t, peak], "today_miles": today, "last_official": last_t,
        "series": series, "share": share, "moments": moments, "finale": finale, "table": table,
        "map": {k: net[k] for k in ("lines", "verts", "x0", "y0", "q", "t0", "tq", "names", "windows")},
        "method": [
            "<b>Miles.</b> Yearly totals are official figures from 1830 to 1970, with some later years missing. After that the "
            f"line is dashed: it joins the last official figure to about {round(today, -3):,} miles, the main lines and major "
            "industrial track on today's federal map. Definitions changed over time, so compare 1916 and today loosely.",
            "<b>When each line appears.</b> The historical map mostly records the survey in which a line first shows up, and surveys "
            "were up to eight years apart. Between surveys, lines grow outward from existing track at the pace of the official totals. "
            "That order is an estimate.",
            f"<b>Still in service.</b> The 1911 map was compared with today's federal rail map. Track counts as in service if active track "
            f"lies within 300 meters: about {share}%. A stricter 100 meters gives {s['100'] * 100:.0f}%, a looser 1 kilometer gives "
            f"{s['1000'] * 100:.0f}%.",
            "<b>After 1911.</b> Nobody has mapped when each lost line closed, so lost track fades all together. "
            f"About {round(net['new_since_1911_miles'], -3):,} miles of today's main and industrial lines aren't near any 1911 track, and fade in.",
            "<b>Coverage.</b> The lower 48 states. Streetcars and subways are not the subject of these maps.",
        ],
    }
