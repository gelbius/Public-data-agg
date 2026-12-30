"""Dashboard 06 - the age of exploration, 1750 to 1855: European ship logbooks on a map you can scrub through time.

Inputs (data/ships/), all written by tools/ships/prepare.py except moments.json:
  tracks.bin     every plotted track: position and date of each log entry
  voyages.json   ship, captain, owner, from, to
  base.json      coastlines and place names
  stats.json     counts by country and year, and what was left out
  moments.json   the hand-written stops on the timeline

The logbooks don't change, so nothing here is refreshed by the daily job.
"""
import json
from pathlib import Path

TITLE = "The Age of Exploration, Mapped"
SLUG = "ships"
ORDER = 6
DESCRIPTION = "British, Dutch, Spanish and French ships, drawn day by day from the logbooks their crews kept, 1750 to 1855."
FETCHED = "2026-12-30"
START, END = 1750, 1855.99   # the end stop is late December 1855
NAMES = ["British", "Dutch", "Spanish", "French"]
COLORS = ["#0f60fa", "#e38305", "#c50031", "#2cb3b3"]  # passes the color-blind checks, every pair, on the page's black


def fill(v, facts):
    if isinstance(v, str):
        for k, x in facts.items():
            v = v.replace("{" + k + "}", str(x))
    return v


def compute(data_dir):
    d = Path(data_dir)
    st = json.loads((d / "stats.json").read_text())
    story = json.loads((d / "moments.json").read_text())
    drop, ent = st["dropped"], {int(y): v for y, v in st["entries"].items()}
    by_nation = [sum(v[i] for v in ent.values()) for i in range(4)]
    total = sum(by_nation)
    assert total == st["plotted"] == st["source_entries"] - sum(drop.values())
    facts = {"nl_1796": f"{ent[1796][1]:,}", "nl_1800": f"{ent[1800][1]:,}"}
    late = sum(v[1] for y, v in ent.items() if y >= 1830) / sum(sum(v) for y, v in ent.items() if y >= 1830)

    table = [[f"{y}s", *[sum(ent[k][i] for k in range(y, y + 10) if k in ent) for i in range(4)]] for y in range(1750, 1860, 10)]
    table.append(["Total", *by_nation])
    errors = drop["impossible_jump"] + drop["inland"]
    return {
        "title": TITLE, "slug": SLUG, "description": DESCRIPTION, "fetched": FETCHED,
        "hub_headline": f"{total:,} days at sea from {len(st['years'])} years of logbooks, by country.",
        "files": ["tracks.bin", "base.json", "voyages.json"],
        "start": START, "end": END, "names": NAMES, "colors": COLORS,
        "ships": st["ships"], "days": by_nation, "years": [st["years"][str(y)] for y in range(1750, 1856)],
        "moments": [{k: fill(v, facts) for k, v in m.items()} for m in story["moments"]],
        "finale": {k: fill(v, facts) for k, v in story["finale"].items()},
        "table": table, "map": st["map"],
        "method": [
            "<b>This is not all ship traffic.</b> It is the logbooks that survived and that one project chose to digitize. Compare where each "
            "country sailed, not how much. British logs in the collection end in 1829, so "
            f"{late * 100:.0f}% of the entries after that are Dutch.",
            f"<b>What a line is.</b> Crews usually wrote down their position once a day. We join those points, so the path between two days is a straight-line guess. "
            f"The line breaks when a log is silent for more than 10 days, or when joining the dots would cross land or need impossible speed.",
            f"<b>What was left out.</b> The database holds {st['source_entries']:,} entries and we plot {total:,}. Of the rest, {drop['no_position']:,} have no position, "
            f"{drop['other_flag']:,} are not from these four countries (a few Swedish, American, Danish and Hamburg ships), "
            f"{drop['before_1750']:,} are from before 1750, {drop['single_point']:,} stand alone with nothing to join to, and {errors:,} are clear position errors.",
            "<b>Ships each year.</b> We count different ship names with at least one plotted entry that year. Two ships sharing a name count once.",
            "<b>Names.</b> Ships, captains and ports are spelled as the logbooks and the database have them, so one port can appear under several names.",
            "<b>The slave trade.</b> Some of these voyages carried enslaved people. The logs rarely say so, and the map can't show every one that did.",
        ],
    }
