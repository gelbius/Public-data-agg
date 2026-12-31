"""Macro dashboard: turn the raw public data in data/macro/ into the numbers, chart
series and headline sentences the page shows.

Rule: every number on the page comes out of this file. The HTML template never
contains a hand-typed statistic, so a data refresh can never leave stale prose.
"""
import json
from pathlib import Path

from series import _shift_month, Series, spans, month_label, quarter_label, day_label, btos_next_update, next_update

TITLE = "The Consumer: An Economic State of the Union"
SLUG = "macro"
ORDER = 1
DESCRIPTION = ("Inflation, rates, jobs, wages, credit, wealth and sentiment for the US household, "
               "from public Federal Reserve, BLS, BEA and EIA data.")

# Hero chart phase bands. These labels are an INTERPRETATION of the data (dated from
# Fed rate moves and inflation turning points), not official designations. The page
# says so. "latest" means "through the most recent observation".
PHASES = [
    ("2020-03-01", "2020-04-01", "Pandemic shock"),
    ("2020-05-01", "2021-03-01", "Zero rates & stimulus"),
    ("2021-04-01", "2022-02-01", "Inflation takes off"),
    ("2022-03-01", "2023-07-01", "Rate hikes"),
    ("2023-08-01", "2024-08-01", "Holding high"),
    ("2024-09-01", "2025-12-01", "Rate cuts"),
    ("2026-03-01", "latest", "Energy shock"),
]
HERO_START = "2019-01-01"
WINDOW_START = "2014-01-01"


def pct(v, digits=1):
    return f"{v:.{digits}f}%"


def compute(data_dir):
    data_dir = Path(data_dir)
    S = {sid: Series.load(data_dir, sid) for sid in (
        "UNRATE CPIAUCSL CPILFESL FEDFUNDS MORTGAGE30US TERMCBCCALLNS REVOLSL PSAVERT "
        "TDSP DRCCLACBS UMCSENT USREC GASREGW CES0500000003 DSPIC96").split()}
    meta_raw = json.loads((data_dir / "fetch_meta.json").read_text())

    cpi = S["CPIAUCSL"].yoy_pct()
    core = S["CPILFESL"].yoy_pct()
    wages = S["CES0500000003"].yoy_pct()
    ff, ur = S["FEDFUNDS"], S["UNRATE"]

    out = {"title": TITLE, "slug": SLUG, "description": DESCRIPTION,
           "fetched": meta_raw.get("fetched"), "sections": {}}
    sec = out["sections"]

    # ------------------------------------------------------------------ hero
    cpi_h, core_h, ff_h, ur_h = (s.since(HERO_START) for s in (cpi, core, ff, ur))
    last_cpi = cpi_h.last
    jan = cpi.get(f"{last_cpi[0][:4]}-01-01")
    ff_now = ff.last
    ff_prev_change = _last_change(ff)
    cpi_peak = cpi_h.max()
    ur_peak = ur_h.max()
    phases = [{"start": a, "end": (cpi_h.last[0] if b == "latest" else b), "label": l}
              for a, b, l in PHASES]

    direction = "rising again" if jan is not None and last_cpi[1] > jan + 0.25 else (
        "cooling" if jan is not None and last_cpi[1] < jan - 0.25 else "holding steady")
    hero_head = f"Inflation is {direction}."
    hero_sub = (f"CPI {pct(last_cpi[1])} ({month_label(last_cpi[0])}{', est.' if last_cpi[0] in cpi.est else ''})"
                + (f", from {pct(jan)} in January" if jan is not None and direction != "holding steady" else "")
                + f". Unemployment {pct(ur.last[1])}. Fed funds {pct(ff_now[1], 2)}")
    if ff_prev_change and ff_prev_change.get("previous_same_dir"):
        noun = "rise" if ff_prev_change["direction"] == "up" else "cut"
        hero_sub += f", first {noun} since {month_label(ff_prev_change['previous_same_dir'])}"
    hero_sub += "."
    sec["hero"] = {
        "headline": hero_head, "sub": hero_sub,
        "series": {"cpi": cpi_h.rows(), "core": core_h.rows(), "fedfunds": ff_h.rows(), "unrate": ur_h.rows()},
        "phases": phases,
        "notes": [
            {"date": cpi_peak[0], "value": round(cpi_peak[1], 1), "series": "cpi",
             "text": f"Inflation peaks at {pct(cpi_peak[1])}"},
            {"date": ur_peak[0], "value": ur_peak[1], "series": "unrate",
             "text": f"Unemployment hits {pct(ur_peak[1])}", "position": "right", "offset": [0, 34]},
            {"date": ff_h.max()[0], "value": round(ff_h.max()[1], 2), "series": "fedfunds",
             "text": f"Policy rate tops out at {pct(ff_h.max()[1], 2)}"},
        ],
        "source": _src(S, ["CPIAUCSL", "CPILFESL", "FEDFUNDS", "UNRATE"], meta_raw),
    }

    # ------------------------------------------------------------------ KPIs
    gas = S["GASREGW"]
    tiles = [
        # full = the year-over-year change that earns the strongest color (see viz.deltaBadge)
        _tile("Unemployment rate", ur, "pct1", good_up=False, unit="pp", full=0.6),
        _tile_from_derived("Inflation (CPI, year over year)", cpi, "CPIAUCSL", good_up=False, full=1.5),
        _tile("Fed funds rate", ff, "pct2", good_up=None, unit="pp", full=1.0),
        _tile("30-year mortgage rate", S["MORTGAGE30US"], "pct2", good_up=False, unit="pp", weekly=True, full=1.0),
        _tile("Credit card APR", S["TERMCBCCALLNS"], "pct2", good_up=False, unit="pp", full=1.0),
        _tile("Personal saving rate", S["PSAVERT"], "pct1", good_up=True, unit="pp", full=1.5),
        _tile("Regular gas, per gallon", gas, "usd", good_up=False, unit="pct", weekly=True, full=25),
        _tile("Consumer sentiment", S["UMCSENT"], "num1", good_up=True, unit="pct", full=15),
    ]
    sec["kpis"] = {"headline": "Eight numbers that define the consumer right now.",
                   "tiles": tiles,
                   "source": _src(S, ["UNRATE", "CPIAUCSL", "FEDFUNDS", "MORTGAGE30US", "TERMCBCCALLNS",
                                      "PSAVERT", "GASREGW", "UMCSENT"], meta_raw)}

    # ------------------------------------------------------------------ wages vs prices
    w_h, c_h = wages.since(HERO_START), cpi.since(HERO_START)
    gap = [(d, w - c_h.map[d]) for d, w in w_h.obs if d in c_h.map]
    streak, since = _negative_streak(gap)
    # Pay and CPI are released on different days, so one can run a month ahead of the other.
    # Compare them in the latest month where both exist.
    both = gap[-1][0]
    lw, lc = (both, w_h.map[both]), c_h.map[both]
    if streak >= 2:
        wage_head = f"Real wages have fallen for {streak} straight months."
    elif gap and gap[-1][1] < 0:
        wage_head = "Prices are outrunning paychecks again."
    else:
        wage_head = "Paychecks are outpacing prices."
    wage_sub = f"Pay up {pct(lw[1])} vs prices up {pct(lc)}."
    if streak >= 2 and since:
        wage_sub += f" Longest run since {month_label(since)}."
    # Stimulus checks show up in disposable income, not in hourly wages.
    dpi = S["DSPIC96"]
    mom = [(d, (v / dpi.obs[i - 1][1] - 1) * 100) for i, (d, v) in enumerate(dpi.obs) if i]
    spikes = [(d, round(v, 1)) for d, v in mom if v >= 5]
    sec["wages"] = {
        "headline": wage_head, "sub": wage_sub,
        "series": {"wages": w_h.rows(), "cpi": c_h.rows()},
        "footnote": ("Stimulus checks are not in these lines: this chart is hourly pay only. The checks show up "
                     "in real disposable income instead, which jumped "
                     + ", ".join(f"{v:+.1f}% in {month_label(d)}" for d, v in spikes)
                     + " month over month." + (" There is no such jump in the latest data." if spikes and spikes[-1][0] < "2024-01-01" else "")),
        "source": _src(S, ["CES0500000003", "CPIAUCSL", "DSPIC96"], meta_raw),
    }

    # ------------------------------------------------------------------ the squeeze
    apr, rev, sav = S["TERMCBCCALLNS"], S["REVOLSL"], S["PSAVERT"]
    apr_max = apr.max()
    sav_w = sav.since(WINDOW_START)
    sav_low_since = sav.lowest_since()
    rev_w = rev.since(WINDOW_START)
    # Largest one-month fall since 2022 (the pandemic paydown in 2020 was real, not a data quirk).
    drops = [(d, (v - rev_w.obs[i - 1][1]) / 1000) for i, (d, v) in enumerate(rev_w.obs)
             if i and d >= "2022-01-01"]
    big_drop = min(drops, key=lambda x: x[1])
    squeeze_head = ("Borrowing costs near a record, savings thinning."
                    if apr.last[1] >= apr_max[1] - 1 and sav.last[1] < sav.mean_between("2014-01-01", "2019-12-01")
                    else "Borrowing costs and savings, side by side.")
    squeeze_sub = (f"Card APR {pct(apr.last[1], 2)} (record {pct(apr_max[1], 2)}). Balances ${rev.last[1] / 1e6:.2f}T. "
                   f"Saving rate {pct(sav.last[1])}"
                   + (f", lowest since {month_label(sav_low_since)}." if sav_low_since else ", a record low."))
    sec["squeeze"] = {
        "headline": squeeze_head, "sub": squeeze_sub,
        "panels": [
            {"key": "apr", "title": "Credit card APR", "fmt": "pct2", "rows": apr.since("1994-01-01").rows(),
             "note": {"date": apr_max[0], "value": apr_max[1], "text": f"Record {pct(apr_max[1], 2)}"}},
            {"key": "rev", "title": "Revolving credit outstanding", "fmt": "tn",
             "rows": [[d, round(v / 1e6, 3)] for d, v in rev_w.obs],
             "note": ({"date": big_drop[0], "value": round(rev.get(big_drop[0]) / 1e6, 3),
                       "text": f"-${-big_drop[1]:.0f}B in one month ({month_label(big_drop[0])})"}
                      if big_drop[1] < -30 else None)},
            {"key": "sav", "title": "Personal saving rate", "fmt": "pct1", "rows": sav_w.rows(1),
             "note": {"date": sav_w.max()[0], "value": sav_w.max()[1], "text": f"Pandemic high {pct(sav_w.max()[1])}"}},
        ],
        "source": _src(S, ["TERMCBCCALLNS", "REVOLSL", "PSAVERT"], meta_raw),
    }

    # ------------------------------------------------------------------ delinquency
    dq, tdsp = S["DRCCLACBS"], S["TDSP"]
    dq_streak = dq.decline_streak()
    avg19 = dq.mean_between("2019-01-01", "2019-12-31")
    dq_peak = dq.max()
    if dq_streak >= 2:
        dq_head = f"Card delinquencies have fallen {dq_streak} quarters in a row."
    else:
        dq_head = "Card delinquencies, three decades of context."
    dq_sub = f"{pct(dq.last[1], 2)} 30+ days late ({quarter_label(dq.last[0])}). 2019: {pct(avg19, 2)}."
    tdsp19 = tdsp.mean_between("2019-01-01", "2019-12-31")
    sec["delinq"] = {
        "headline": dq_head, "sub": dq_sub,
        "rows": dq.rows(), "avg2019": round(avg19, 2),
        "note": {"date": dq_peak[0], "value": dq_peak[1], "text": f"Peak {pct(dq_peak[1], 2)}, {quarter_label(dq_peak[0])}"},
        "recessions": spans(S["USREC"].since("1991-01-01")),
        "stats": [
            {"label": "Delinquency rate", "value": pct(dq.last[1], 2), "when": quarter_label(dq.last[0])},
            {"label": "2019 average", "value": pct(avg19, 2), "when": "pre-pandemic baseline"},
            {"label": "Debt payments / disposable income", "value": pct(tdsp.last[1], 1),
             "when": f"{quarter_label(tdsp.last[0])} (2019: {pct(tdsp19, 1)})"},
        ],
        "source": _src(S, ["DRCCLACBS", "TDSP", "USREC"], meta_raw),
    }

    # ------------------------------------------------------------------ sentiment
    um = S["UMCSENT"]
    low = um.min()
    year = um.last[0][:4]
    bottom5 = sorted(um.obs, key=lambda x: x[1])[:5]
    n_this_year = sum(1 for d, _ in bottom5 if d[:4] == year)
    first = um.obs[0][0][:4]
    span_years = int(um.last[0][:4]) - int(first)
    if low[0][:4] >= str(int(year) - 1):
        sent_head = f"Consumer sentiment hit {low[1]:.1f}, the lowest in {span_years} years of records."
    else:
        sent_head = f"{span_years} years of consumer sentiment."
    sent_sub = (f"Record low {low[1]:.1f} ({month_label(low[0])})."
                + (f" {n_this_year} of the 5 lowest came in {year}." if n_this_year >= 2 else "")
                + f" Latest: {um.last[1]:.1f}.")
    sec["sentiment"] = {
        "headline": sent_head, "sub": sent_sub,
        "rows": um.rows(1), "recessions": spans(S["USREC"]),
        "note": {"date": low[0], "value": low[1], "text": f"Record low {low[1]:.1f}"},
        "source": _src(S, ["UMCSENT", "USREC"], meta_raw),
    }

    # ------------------------------------------------------------------ price pipeline (Census BTOS)
    btos_path = data_dir / "btos.json"
    if btos_path.exists():
        sec["prices"] = _prices(json.loads(btos_path.read_text()), meta_raw)

    # ------------------------------------------------------------------ prices by item since 1997
    if all((data_dir / "fred" / f"{sid}.csv").exists() for sid in ITEM_IDS):
        sec["items"] = _items(data_dir, meta_raw)

    # ------------------------------------------------------------------ who owns the wealth (Fed DFA)
    if (data_dir / "dfa_levels.csv").exists():
        sec["wealth"] = _wealth(data_dir, S["USREC"], meta_raw)

    # ------------------------------------------------------------------ housing affordability
    if (data_dir / "zillow_us.csv").exists():
        sec["housing"] = _housing(data_dir, S["MORTGAGE30US"], meta_raw)

    # ------------------------------------------------------------------ household spending (Sankey)
    sec["sankey"] = _sankey(json.loads((data_dir / "bls_ce.json").read_text()), meta_raw)
    _add_inflation_context(sec["sankey"], S["CPIAUCSL"])

    # ------------------------------------------------------------------ methodology
    sources = json.loads((Path(__file__).parent / "sources.json").read_text())
    out["series_index"] = [
        {"id": sid, "name": spec["name"], "latest": meta_raw["fred"].get(sid, {}).get("latest")}
        for sid, spec in sources["fred"].items() if not sid.startswith("_")]
    out["extra_sources"] = [
        {"id": "BTOS", "name": "Census Business Trends and Outlook Survey"},
        {"id": "ZILLOW", "name": "Zillow Research U.S. median sale price"},
        {"id": "CXU…LB0101M", "name": "BLS Consumer Expenditure Survey"},
        {"id": "DFA", "name": "Federal Reserve Distributional Financial Accounts"},
    ]
    out["hub_headline"] = hero_head + " " + wage_head
    # ---- "next update" for every chart, from FRED's release calendar and the Census survey schedule
    rel_path = data_dir / "releases.json"
    releases = json.loads(rel_path.read_text())["series"] if rel_path.exists() else {}
    btos_path = data_dir / "btos.json"
    B = json.loads(btos_path.read_text()) if btos_path.exists() else {}
    btos_last = max(B["national"]["pay_now"]["answers"]["Increased"]) if B else None
    for sec_ in out["sections"].values():
        src = sec_.get("source") if isinstance(sec_, dict) else None
        if src:
            src["next"] = next_update(src["ids"], releases, src.get("latest"), B.get("waves"), btos_last)
    return out


# ---------------------------------------------------------------------- helpers
def _src(S, ids, meta):
    return {"ids": ids, "latest": {i: S[i].last[0] for i in ids}, "fetched": meta.get("fetched")}


def _fmt(v, kind):
    return {"pct1": f"{v:.1f}%", "pct2": f"{v:.2f}%", "usd": f"${v:.2f}", "num1": f"{v:.1f}"}[kind]


def _when(d, weekly):
    return f"week of {day_label(d)}" if weekly else month_label(d)


def _tile(label, s, kind, good_up, unit, weekly=False, full=1.0):
    d, v = s.last
    ago = s.year_ago()
    est = False
    if ago is None and not weekly:  # a year-ago month never published: bridge it with the months either side
        base = f"{int(d[:4]) - 1}{d[4:]}"
        nb = [s.get(_shift_month(base, k)) for k in (-1, 1)]
        if None not in nb:
            ago, est = (base, sum(nb) / 2), True
    delta = None
    if ago:
        if unit == "pp":
            delta = {"value": round(v - ago[1], 2), "text": f"{v - ago[1]:+.2f} pt"}
        else:
            delta = {"value": round((v / ago[1] - 1) * 100, 1), "text": f"{(v / ago[1] - 1) * 100:+.1f}%"}
        if est:
            delta["text"] += " (est.)"
    spark_src = s.monthly_mean() if weekly else s
    spark = [[dd, round(vv, 6)] for dd, vv in spark_src.obs[-25:]]
    if delta:
        delta["full"] = full
    return {"label": label, "value": _fmt(v, kind), "when": _when(d, weekly), "delta": delta,
            "good_up": good_up, "spark": spark, "id": s.id}


def _tile_from_derived(label, yoy, sid, good_up, full=1.0):
    d, v = yoy.last
    base = f"{int(d[:4]) - 1}{d[4:]}"
    ago, est = yoy.get(base), d in yoy.est
    if ago is None:  # a year-ago month never published: bridge it with the months either side
        nb = [yoy.get(_shift_month(base, k)) for k in (-1, 1)]
        if None not in nb:
            ago, est = sum(nb) / 2, True
    delta = ({"value": round(v - ago, 2), "text": f"{v - ago:+.2f} pt" + (" (est.)" if est else ""), "full": full}
             if ago is not None else None)
    return {"label": label, "value": f"{v:.1f}%", "when": month_label(d), "delta": delta,
            "good_up": good_up, "spark": [[dd, round(vv, 6)] for dd, vv in yoy.obs[-25:]], "id": sid}


def _last_change(s):
    """Latest month-over-month move of >= 0.1 pt, and the previous move in the same direction."""
    moves = [(s.obs[i][0], s.obs[i][1] - s.obs[i - 1][1]) for i in range(1, len(s.obs))]
    moves = [(d, m) for d, m in moves if abs(m) >= 0.1]
    if not moves:
        return None
    d, m = moves[-1]
    up = m > 0
    direction = "up" if up else "down"
    # walk back over the current run of same-direction moves
    i = len(moves) - 1
    while i > 0 and (moves[i - 1][1] > 0) == up:
        i -= 1
    run_start = moves[i][0]
    prev = next((pd for pd, pm in reversed(moves[:i]) if (pm > 0) == up), None)
    # only worth saying when the previous same-direction move was more than a year earlier
    months = lambda x: int(x[:4]) * 12 + int(x[5:7])
    gap_ok = prev is not None and months(run_start) - months(prev) > 12
    return {"date": d, "direction": direction, "run_start": run_start,
            "previous_same_dir": prev if gap_ok else None}


def _negative_streak(gap):
    n = 0
    for _, g in reversed(gap):
        if g < 0:
            n += 1
        else:
            break
    if n == 0:
        return 0, None
    rest = gap[:-n]
    # longest earlier run that is at least as long, most recent first
    run = 0
    for i in range(len(rest) - 1, -1, -1):
        if rest[i][1] < 0:
            run += 1
            if run >= n:
                # find the end of this run
                j = i
                while j + 1 < len(rest) and rest[j + 1][1] < 0:
                    j += 1
                return n, rest[j][0]
        else:
            run = 0
    return n, None


def _count_word(n):
    return ["None", "One", "Two", "Three", "Four", "Five"][n]


SANKEY_GROUPS = [
    ("Housing", "CXUHOUSINGLB0101M", [("Shelter", "CXUSHELTERLB0101M"),
                                      ("Utilities & fuels", "CXUUTILSLB0101M")]),
    ("Transportation", "CXUTRANSLB0101M", [("Vehicle purchases", "CXUVEHPURCHLB0101M"),
                                           ("Public & other transport", "CXUPUBTRANSLB0101M")]),
    ("Food", "CXUFOODTOTLLB0101M", [("Groceries", "CXUFOODHOMELB0101M"),
                                    ("Eating out", "CXUFOODAWAYLB0101M")]),
    ("Insurance & pensions", "CXUINSPENSNLB0101M", []),
    ("Healthcare", "CXUHEALTHLB0101M", []),
    ("Entertainment", "CXUENTRTAINLB0101M", []),
    ("Cash gifts & donations", "CXUCASHCONTLB0101M", []),
    ("Clothing", "CXUAPPARELLB0101M", []),
]
# Short names for the phone flow chart, where labels sit under narrow nodes.
SHORT = {"Housing": "Housing", "Transportation": "Transport", "Food": "Food",
         "Insurance & pensions": "Insurance", "Healthcare": "Health", "Entertainment": "Entertainment",
         "Cash gifts & donations": "Gifts", "Clothing": "Clothing", "Everything else": "Everything else",
         "Shelter": "Shelter", "Utilities & fuels": "Utilities", "Furnishings, supplies & services": "Furnishings",
         "Vehicle purchases": "Vehicles", "Public & other transport": "Transit",
         "Gas, upkeep & insurance (derived)": "Gas & upkeep*", "Groceries": "Groceries", "Eating out": "Eating out"}
SMALL_CLUSTER = "Smaller categories"
VS_FULL = 6.0  # points above/below inflation that earn the strongest color

REMAINDER_LABEL = {"Housing": "Furnishings, supplies & services",
                   "Transportation": "Gas, upkeep & insurance (derived)"}


def _sankey(ce, meta):
    total_id = "CXUTOTALEXPLB0101M"
    years = sorted(y for y in ce[total_id] if all(y in ce.get(g[1], {}) for g in SANKEY_GROUPS))
    yr, prev = years[-1], (years[-2] if len(years) > 1 else None)

    def val(sid, y):
        return ce.get(sid, {}).get(y)

    total = val(total_id, yr)

    def chg(v, pv):
        return round((v / pv - 1) * 100, 1) if v is not None and pv else None

    nodes, links, rows = [{"name": "Average household"}], [], []
    named = 0
    for name, sid, kids in SANKEY_GROUPS:
        v = val(sid, yr)
        pv = val(sid, prev) if prev else None
        named += v
        nodes.append({"name": name})
        links.append({"source": "Average household", "target": name, "value": v})
        row = {"name": name, "value": v, "prev": pv, "share": round(v / total * 100, 1), "change": chg(v, pv),
               "children": []}
        if kids:
            kid_sum = kid_prev = 0
            for kname, kid in kids:
                kv = val(kid, yr)
                if kv is None:
                    continue
                kpv = val(kid, prev) if prev else None
                kid_sum += kv
                kid_prev += kpv or 0
                nodes.append({"name": kname})
                links.append({"source": name, "target": kname, "value": kv})
                row["children"].append({"name": kname, "value": kv, "prev": kpv,
                                        "share": round(kv / total * 100, 1), "change": chg(kv, kpv)})
            rem = v - kid_sum
            if name in REMAINDER_LABEL and rem > 0:
                rlabel = REMAINDER_LABEL[name]
                nodes.append({"name": rlabel})
                links.append({"source": name, "target": rlabel, "value": rem})
                rprev = (pv - kid_prev) if pv and kid_prev else None
                row["children"].append({"name": rlabel, "value": rem, "prev": rprev,
                                        "share": round(rem / total * 100, 1), "change": chg(rem, rprev)})
            row["children"].sort(key=lambda c: -c["value"])
        rows.append(row)
    other = total - named
    nodes.append({"name": "Everything else"})
    links.append({"source": "Average household", "target": "Everything else", "value": other})
    ptotal = val(total_id, prev) if prev else None
    pother_note = None
    pother = (ptotal - sum(val(g[1], prev) for g in SANKEY_GROUPS)) if ptotal else None
    rows.sort(key=lambda r: -r["value"])
    rows.append({"name": "Everything else", "value": other, "prev": pother,
                 "share": round(other / total * 100, 1), "change": chg(other, pother), "children": []})  # always last
    big3 = sum(val(g[1], yr) for g in SANKEY_GROUPS[:3]) / total * 100
    return {
        "year": yr, "prev": prev, "total": total, "prev_total": ptotal,
        "headline": f"Where the average household's ${total:,.0f} went in {yr}.",
        "sub": (f"Housing, transport, food: {big3:.0f}%."
                + (f" Spending {((total / ptotal - 1) * 100):+.1f}%." if ptotal else "")),
        "listTitle": "Every category, ranked",
        "nodes": nodes, "links": links, "rows": rows,
        # spending more on a category = costlier for households, so up is "worse"
        "good_up": False, "full": 8,  # superseded by the vs-inflation coloring when CPI is available
        "notes": [f"{REMAINDER_LABEL['Transportation']} is transportation minus vehicle purchases and public & other "
                  "transport. BLS's separate gasoline line has no usable values after 2022.",
                  "\"Everything else\" is total spending minus the named groups (education, personal care, "
                  "reading, tobacco, alcohol and miscellaneous)."],
        "source": {"ids": [total_id] + [g[1] for g in SANKEY_GROUPS], "latest": {total_id: f"{yr} annual"},
                   "fetched": meta.get("bls_ce", {}).get("fetched"), "via": meta.get("bls_ce", {}).get("source")},
    }


def _add_inflation_context(k, cpi):
    """Compare each spending change with inflation (annual-average CPI), and build the
    phone flow story: an overview step, then one step per cluster of sub-categories."""
    yr, prev = k["year"], k["prev"]
    if not prev:
        return

    def avg(y):
        vals = [v for d, v in cpi.obs if d[:4] == y]
        return (sum(vals) / len(vals), len(vals)) if vals else (None, 0)

    a, n = avg(yr)
    b, _ = avg(prev)
    if not (a and b):
        return
    infl = (a / b - 1) * 100
    k["inflation"] = {"value": round(infl, 1), "months": n,
                      "text": f"Prices (CPI, annual average) rose {infl:.1f}% in {yr}"}

    def tag(r):
        r["vs"] = round(r["change"] - infl, 1) if r.get("change") is not None else None
        # dollars above (+) or below (-) what inflation alone would have added to last year's spending
        r["excess"] = round(r["value"] - r["prev"] * (1 + infl / 100)) if r.get("prev") else None
        r["delta"] = round(r["value"] - r["prev"]) if r.get("prev") else None
        r["short"] = SHORT.get(r["name"], r["name"])
        for c in r.get("children", []):
            tag(c)

    for r in k["rows"]:
        tag(r)
    k["vs_full"] = VS_FULL
    total_chg = (k["total"] / k["prev_total"] - 1) * 100 if k.get("prev_total") else None
    faster = sum(1 for r in k["rows"] if r["vs"] is not None and r["vs"] > 0)

    # clusters: groups with sub-categories get their own step; single categories under 7% share
    # are bundled into one "smaller categories" cluster so the overview stays readable
    big = [r for r in k["rows"] if r["children"] or r["share"] >= 7]
    small = [r for r in k["rows"] if r not in big]
    groups = [dict(r) for r in big]
    if small:
        sv = sum(r["value"] for r in small)
        sp = sum(r["prev"] for r in small if r.get("prev"))
        schg = round((sv / sp - 1) * 100, 1) if sp else None
        groups.append({"name": SMALL_CLUSTER, "short": "Smaller", "value": sv, "prev": sp,
                       "excess": round(sv - sp * (1 + infl / 100)) if sp else None,
                       "delta": round(sv - sp) if sp else None,
                       "share": round(sv / k["total"] * 100, 1), "change": schg,
                       "vs": round(schg - infl, 1) if schg is not None else None,
                       "children": [dict(r, children=[]) for r in small]})

    def story(g):
        kids = sorted(g["children"], key=lambda c: -abs(c["vs"] or 0))
        lead = kids[0]
        speed = "faster" if lead["vs"] > 0 else "slower"
        head = (f"{g['name']}: ${g['value']:,.0f}, "
                + (f"{'up' if g['change'] >= 0 else 'down'} {abs(g['change']):.1f}%." if g["change"] is not None else ""))
        return head + (f" {lead['name']} moved most: {lead['change']:+.1f}%, "
                       f"{abs(lead['vs']):.1f} points {speed} than prices.")

    ptot = k["prev_total"]
    dtot = k["total"] - ptot
    from_prices = ptot * infl / 100
    beyond = dtot - from_prices
    gain = sorted((g for g in groups if g.get("delta") is not None), key=lambda g: -g["delta"])
    top = gain[0]
    over = sorted((g for g in groups if g.get("excess") is not None), key=lambda g: -g["excess"])
    under = [g for g in over if g["excess"] < 0]

    steps = [
        {"key": "grow", "title": f"${k['total']:,.0f} a year",
         "text": (f"The average household spent ${k['total']:,.0f} in {yr}, ${dtot:,.0f} more than in {prev} "
                  f"({total_chg:+.1f}%). Prices rose {infl:.1f}% over the same period.")},
        {"key": "overview", "title": "Where it goes",
         "text": (f"Housing alone takes {groups[0]['share']:.0f}% of the budget. {faster} of {len(k['rows'])} categories "
                  f"grew faster than prices (red); the rest grew slower (green).")},
        {"key": "excess", "title": "Beyond inflation",
         "text": (f"If every price had simply risen {infl:.1f}%, each category would cost last year's amount plus "
                  f"inflation. The bars show the gap: {over[0]['name']} ran ${over[0]['excess']:,.0f} over"
                  + (f", while {under[0]['name']} came in ${-under[0]['excess']:,.0f} under." if under else ".")
                  + " Bars are zoomed in to make small gaps visible.")},
    ]
    for i, g in enumerate(groups):
        if g["children"]:
            steps.append({"key": g["name"], "group": i, "title": g["name"], "text": story(g)})
    steps.append({"key": "finale", "title": f"Where the extra ${dtot:,.0f} went",
                  "text": (f"{top['name']} took ${top['delta']:,.0f} of the increase ({top['delta'] / dtot * 100:.0f}%). "
                           f"Overall inflation explains about ${from_prices:,.0f}. The other ~${beyond:,.0f} is growth "
                           f"beyond it: households buying more, or prices in those categories rising faster than "
                           f"average (rent, for example).")})
    k["story"] = {"prev_total": ptot, "delta_total": round(dtot), "from_prices": round(from_prices),
                  "beyond": round(beyond)}

    # desktop companion: where the year-over-year increase went, by category (increases only)
    ups = [r for r in k["rows"] if (r.get("delta") or 0) > 0]
    downs = [r for r in k["rows"] if (r.get("delta") or 0) < 0]
    root = f"+${dtot:,.0f} vs {prev}"
    k["delta_flow"] = {
        "title": f"Where the extra ${dtot:,.0f} went",
        "total": sum(r["delta"] for r in ups),
        "nodes": [{"name": root}] + [{"name": r["name"]} for r in ups],
        "links": [{"source": root, "target": r["name"], "value": r["delta"]} for r in ups],
        "downs": [{"name": r["name"], "delta": r["delta"]} for r in downs],
    }
    k["deltaTitle"] = f"Where the extra ${dtot:,.0f} went"
    k["deltaSub"] = (f"{top['name']} took {top['delta'] / dtot * 100:.0f}%. Inflation explains ~${from_prices:,.0f}."
                     + "".join(f" Not shown: {d['name']} (−${-d['delta']:,.0f})." for d in k["delta_flow"]["downs"]))
    k["flow"] = {"groups": groups, "steps": steps}


# ---------------------------------------------------------------------- price pipeline
def btos_series(answers, answer="Increased"):
    return answers.get(answer, {})


def btos_dated(series_by_code, waves):
    """{wave code: value} -> sorted [[reference-period end date, value]]."""
    out = [[waves[c]["end"], v] for c, v in series_by_code.items() if c in waves and waves[c].get("end")]
    return sorted(out)


def btos_gaps(rows, days=21):
    """Spans with no survey (consecutive waves more than `days` apart), for a 'No survey' band."""
    from datetime import date
    gaps = []
    for (a, _), (b, _) in zip(rows, rows[1:]):
        if (date.fromisoformat(b) - date.fromisoformat(a)).days > days:
            gaps.append({"start": a, "end": b, "label": "No survey"})
    return gaps


def _prices(B, meta):
    W, N = B["waves"], B["national"]
    pay = btos_dated(btos_series(N["pay_now"]["answers"]), W)
    charge = btos_dated(btos_series(N["charge_now"]["answers"]), W)
    pay6 = btos_dated(btos_series(N["pay_6m"]["answers"]), W)
    charge6 = btos_dated(btos_series(N["charge_6m"]["answers"]), W)
    last_end = pay[-1][0]
    last_code = max(c for c in N["pay_now"]["answers"]["Increased"])
    published = W.get(last_code, {}).get("published")

    idx_in = btos_dated(B["index"]["Input prices"], W)
    idx_out = btos_dated(B["index"]["Output prices"], W)
    idx_max = max(idx_in, key=lambda r: r[1])

    # retail (NAICS 44-45): calendar-year average share raising prices
    retail = B["sector"]["charge_now"]["by_sector"].get("44", {}).get("Increased", {})
    by_year = {}
    for c, v in retail.items():
        if c in W and W[c].get("end"):
            by_year.setdefault(W[c]["end"][:4], []).append(v)
    retail_years = [{"year": y, "avg": round(sum(v) / len(v), 1), "waves": len(v)} for y, v in sorted(by_year.items())]

    p_now, p_6, c_now, c_6 = pay[-1][1], pay6[-1][1], charge[-1][1], charge6[-1][1]
    loaded = p_6 >= 50
    head = (f"{p_now:.0f}% of businesses are paying more for what they buy."
            if not loaded else f"The price pipeline is still loaded: {p_6:.0f}% of businesses expect to pay more.")
    sub = (f"Now: {p_now:.0f}% paying more, {c_now:.0f}% raising prices. "
           f"In six months: {p_6:.0f}% and {c_6:.0f}%.")
    full = [r for r in retail_years if r["waves"] >= 20]  # skip the partial first survey year
    if full and retail_years[-1] is not full[0]:
        a, b = full[0], retail_years[-1]
        sub += f" Retail raising prices: {a['avg']:.0f}% ({a['year']}) → {b['avg']:.0f}% ({b['year']})."
    return {
        "headline": head, "sub": sub,
        "next_update": btos_next_update(W, max(N["pay_now"]["answers"]["Increased"])),
        "series": {"pay": pay, "charge": charge, "pay6": pay6, "charge6": charge6},
        "gaps": btos_gaps(pay),
        "stats": [
            {"label": "Input-price index (50 = as many firms see increases as decreases)",
             "value": f"{idx_in[-1][1]:.1f}", "when": f"high {idx_max[1]:.1f} ({day_label(idx_max[0])})"},
            {"label": "Output-price index", "value": f"{idx_out[-1][1]:.1f}", "when": f"two weeks ending {day_label(last_end)}"},
            {"label": "Retail: share raising prices",
             "value": f"{retail_years[-1]['avg']:.1f}%" if retail_years else "n/a",
             "when": " → ".join(f"{r['year']}: {r['avg']:.1f}%" for r in retail_years if r["waves"] >= 10)},
        ],
        "retail": retail_years,
        "source": {"ids": ["BTOS"], "latest": {"BTOS": last_end}, "fetched": meta.get("btos", {}).get("fetched"),
                   "label": "Census Bureau, Business Trends and Outlook Survey (National.xlsx, Sector.xlsx)"
                            + (f" · published {day_label(published)}" if published else "")},
    }


# ---------------------------------------------------------------------- prices by item since 1997
ITEMS_BASE = "1997-12-01"  # the first month every series below exists (the computer index starts here)
ITEMS = [  # (series, name on the page); our selection of everyday things, not the whole CPI basket
    ("CUUR0000SEMD", "Hospital care"), ("CUUR0000SEEB", "School & child care"), ("CUUR0000SETD", "Car repair"),
    ("CUUR0000SEHG", "Water, sewer & trash"), ("CUUR0000SETB01", "Gasoline"), ("CUUR0000SEHA", "Rent"),
    ("CUUR0000SEFV", "Eating out"), ("CUUR0000SEHF01", "Electricity"), ("CUUR0000SAF11", "Groceries"),
    ("CUUR0000SETG01", "Airfare"), ("CUUR0000SETA01", "New vehicles"), ("CUUR0000SETA02", "Used vehicles"),
    ("CPIAPPNS", "Clothing"), ("CUUR0000SEED", "Phone service"), ("CUUR0000SERE01", "Toys"),
    ("CUUR0000SEEE01", "Computers"),
]
PAY_ID, ALL_ID = "AHETPI", "CPIAUCNS"
ITEM_IDS = [sid for sid, _ in ITEMS] + [PAY_ID, ALL_ID]
ITEM_LINES = ["CUUR0000SEMD", "CUUR0000SEEB", "CUUR0000SEHA", "CUUR0000SETA01", "CUUR0000SEEE01"]
WORK_FULL = 60  # % change in hours of work that earns the strongest color


def _items(data_dir, meta):
    raw = {sid: Series.load(data_dir, sid) for sid in ITEM_IDS}
    # pay and CPI come out on different days: compare everything in the latest month they all share
    end = max(set.intersection(*(set(s.map) for s in raw.values())))
    cost = {sid: [(d, v / s.map[ITEMS_BASE] * 100) for d, v in s.obs if ITEMS_BASE <= d <= end] for sid, s in raw.items()}
    now = {sid: c[-1][1] for sid, c in cost.items()}
    pay, everything = now[PAY_ID], now[ALL_ID]
    rows = [{"id": sid, "name": name, "cost": round(now[sid], 2), "work": round((now[sid] / pay - 1) * 100, 1)}
            for sid, name in ITEMS]
    rows += [{"id": PAY_ID, "name": "Average hourly pay", "cost": round(pay, 2), "work": None, "ref": "pay"},
             {"id": ALL_ID, "name": "All prices (CPI)", "cost": round(everything, 2),
              "work": round((everything / pay - 1) * 100, 1), "ref": "all"}]
    rows.sort(key=lambda r: -r["cost"])
    goods = [r for r in rows if not r.get("ref")]
    top, low = goods[0], goods[-1]
    beat = sum(1 for r in goods if r["work"] > 0)
    be = "are" if top["name"].endswith("s") else "is"
    names = dict(ITEMS)
    return {
        "headline": f"{top['name']} {be} {top['cost'] / 100:.1f}× the 1997 price. Hourly pay is {pay / 100:.1f}×.",
        "sub": (f"What cost $100 in {month_label(ITEMS_BASE)}, priced in {month_label(end)}. "
                f"{beat} of {len(goods)} everyday items rose faster than pay. "
                f"All prices together: ${everything:,.0f}. Pay: ${pay:,.0f}."),
        "base": ITEMS_BASE, "end": end, "pay": round(pay, 2), "rows": rows, "work_full": WORK_FULL,
        "lines": [{"key": sid, "name": names[sid], "rows": [[d, round(v, 2)] for d, v in cost[sid]]} for sid in ITEM_LINES],
        "pay_line": [[d, round(v, 2)] for d, v in cost[PAY_ID]],
        "notes": [
            "The badge is hours of work: how many more (or fewer) hours at the average wage it takes to buy the same thing. "
            "Green means it takes less work than in 1997.",
            f"BLS adjusts for quality. {low['name']} at ${low['cost']:,.0f} does not mean a $1,000 machine now sells for "
            f"${low['cost'] * 10:,.0f}. Much of the drop is that the same money buys a far more powerful one.",
            "Hospital care tracks what hospitals are paid by patients and insurers together, not only what a family pays.",
            "Pay is for production and nonsupervisory workers (most private-sector jobs, excluding managers), because that "
            "series reaches back to 1997. The paychecks chart above uses all private workers.",
            "These are categories we picked, not the full CPI basket. BLS did not publish October 2025 prices; lines bridge that gap.",
        ],
        "source": {"ids": ITEM_IDS, "latest": {sid: end for sid in ITEM_IDS}, "fetched": meta.get("fetched"),
                   "label": f"BLS Consumer Price Index ({len(ITEMS)} item series, not seasonally adjusted) · {PAY_ID} · {ALL_ID}"},
    }


# ---------------------------------------------------------------------- who owns the wealth
WEALTH_GROUPS = [  # (key, name, share of households in %, the Fed's own category codes)
    ("top1", "Top 1%", 1, ("TopPt1", "RemainingTop1")), ("next9", "Next 9%", 9, ("Next9",)),
    ("next40", "Next 40%", 40, ("Next40",)), ("bottom50", "Bottom half", 50, ("Bottom50",)),
]
WEALTH_ASSETS = [  # (name on the page, the Fed's columns)
    ("Stocks & mutual funds", ("Corporate equities and mutual fund shares",)),
    ("Private businesses", ("Unincorporated businesses",)),
    ("Pensions & 401(k)s", ("DB pension entitlements", "DC pension entitlements")),
    ("Real estate", ("Real estate",)),
    ("Credit cards, car & student loans", ("Consumer credit",)),
]


def _wealth(data_dir, usrec, meta):
    import csv as _csv
    by_q = {}  # "2026:Q3" -> {category: {column: $ millions}}
    with (data_dir / "dfa_levels.csv").open() as f:
        for r in _csv.DictReader(f):
            by_q.setdefault(r["Date"], {})[r["Category"]] = {k: float(v) for k, v in r.items() if k not in ("Date", "Category")}
    day = lambda q: f"{q[:4]}-{int(q[-1]) * 3 - 2:02d}-01"  # quarter -> its first day, like FRED

    def held(q, cats, cols):
        return sum(by_q[q][c][col] for c in cats for col in cols)

    def shares(q, cols):
        total = held(q, by_q[q], cols)
        return {k: held(q, cats, cols) / total * 100 for k, _, _, cats in WEALTH_GROUPS}

    qs = sorted(by_q)
    hist = [(day(q), shares(q, ("Net worth",))) for q in qs]
    q0, q1 = qs[0], qs[-1]
    first, last = hist[0][1], hist[-1][1]
    when, start = quarter_label(day(q1)), quarter_label(day(q0))
    record = round(last["top1"], 1) >= max(round(s["top1"], 1) for _, s in hist)
    pt1, half = held(q1, ("TopPt1",), ("Net worth",)), held(q1, ("Bottom50",), ("Net worth",))
    stocks = shares(q1, WEALTH_ASSETS[0][1])
    bars = [{"name": "Households", "shares": {k: n for k, _, n, _ in WEALTH_GROUPS}, "ref": True},
            {"name": "All wealth", "shares": {k: round(v, 1) for k, v in last.items()}, "ref": True}]
    bars += [{"name": n, "shares": {k: round(v, 1) for k, v in shares(q1, cols).items()}} for n, cols in WEALTH_ASSETS]
    return {
        "headline": (f"The top 1% hold {pct(last['top1'])} of US household wealth"
                     + (", the most on record." if record else f". The bottom half hold {pct(last['bottom50'])}.")),
        "sub": ((f"The bottom half hold {pct(last['bottom50'])}. " if record else "")
                + f"In {start}: {pct(first['top1'])} and {pct(first['bottom50'])}."),
        "groups": [{"key": k, "name": n, "rows": [[d, round(s[k], 2)] for d, s in hist]} for k, n, _, _ in WEALTH_GROUPS],
        "recessions": spans(usrec.since(day(q0))),
        "barsTitle": f"Who owns what, {when}", "bars": bars,
        "stats": [
            {"label": "Wealth of the top 0.1% vs the entire bottom half", "value": f"{pt1 / half:.1f}×",
             "when": f"${pt1 / 1e6:,.1f}T vs ${half / 1e6:,.1f}T"},
            {"label": "Stocks & mutual funds held by the top 10%", "value": pct(stocks["top1"] + stocks["next9"], 0),
             "when": f"bottom half: {pct(stocks['bottom50'])}"},
            {"label": "Total household wealth", "value": f"${held(q1, by_q[q1], ('Net worth',)) / 1e6:,.0f}T",
             "when": f"{when} · {start}: ${held(q0, by_q[q0], ('Net worth',)) / 1e6:,.0f}T, not adjusted for inflation"},
        ],
        "notes": [
            "Groups rank households by net worth (what they own minus what they owe). They are not the same families from "
            "one year to the next.",
            "These are Federal Reserve estimates that combine national totals with a household survey taken every three years, "
            "so recent quarters get revised.",
            "Real estate is the full value of homes, before subtracting the mortgage. Stocks inside 401(k)s count under "
            "pensions. Social Security is not included.",
        ],
        "source": {"ids": ["DFA"], "latest": {"DFA": when}, "fetched": meta.get("dfa", {}).get("fetched"),
                   "label": "Federal Reserve, Distributional Financial Accounts"},
    }


# ---------------------------------------------------------------------- housing affordability
HOUSING_START = 2000


def _housing(data_dir, mort, meta):
    import csv as _csv
    rows = list(_csv.reader((data_dir / "zillow_us.csv").open()))[1:]
    z = Series("ZILLOW", [(d, float(v)) for d, v in rows])
    cs = Series.load(data_dir, "CSUSHPISA")
    inc = Series.load(data_dir, "MEHOINUSA646N")
    newhome = Series.load(data_dir, "MSPUS") if (data_dir / "fred" / "MSPUS.csv").exists() else None

    def annual(s, y):
        v = [x for d, x in s.obs if d[:4] == str(y)]
        return sum(v) / len(v) if v else None

    # Zillow starts Feb 2008: extend back with Case-Shiller, scaled on the 2009-2011 overlap
    overlap = [y for y in (2009, 2010, 2011) if annual(z, y) and annual(cs, y)]
    ratio = sum(annual(z, y) / annual(cs, y) for y in overlap) / len(overlap)
    first_z = int(z.obs[0][0][:4]) + 1  # first full Zillow year

    def payment(price, rate):  # principal & interest, 30-yr fixed, 20% down
        loan, r = 0.8 * price, rate / 1200
        return loan * r / (1 - (1 + r) ** -360)

    years = []
    for y in range(HOUSING_START, int(z.last[0][:4]) + 1):
        income = inc.get(f"{y}-01-01")
        rate = annual(mort, y)
        price = annual(z, y) if y >= first_z else (annual(cs, y) * ratio if annual(cs, y) else None)
        if not (income and rate and price):
            continue
        row = {"year": y, "price": round(price), "rate": round(rate, 2), "income": round(income),
               "share": round(12 * payment(price, rate) / income * 100, 1),
               "p2i": round(price / income, 2), "estimated": y < first_z}
        new = annual(newhome, y) if newhome else None  # comparison only: Census median for NEW homes
        if new:
            row.update({"new_price": round(new), "new_share": round(12 * payment(new, rate) / income * 100, 1),
                        "new_p2i": round(new / income, 2)})
        years.append(row)

    # latest 12 months: Zillow price and mortgage rate averaged over the same months, latest income year
    last = z.last[0]
    window = [v for d, v in z.obs[-12:]]
    m12 = [v for d, v in mort.obs if z.obs[-12][0][:7] <= d[:7] <= last[:7]]
    inc_last = inc.last
    latest = None
    if len(window) == 12 and m12:
        lp, lr = sum(window) / 12, sum(m12) / len(m12)
        latest = {"label": f"12 months to {month_label(last)}", "date": last, "price": round(lp), "rate": round(lr, 2),
                  "income": round(inc_last[1]), "income_year": inc_last[0][:4],
                  "share": round(12 * payment(lp, lr) / inc_last[1] * 100, 1), "p2i": round(lp / inc_last[1], 2)}

    by = {r["year"]: r for r in years}
    peak = max(years, key=lambda r: r["share"])
    bubble = max((r for r in years if 2004 <= r["year"] <= 2008), key=lambda r: r["share"])
    base = by.get(2019)
    full = years[-1]                     # latest full calendar year: the headline year
    now = latest or full                 # latest 12 months: shown as the newest point
    first_year = years[0]["year"]

    # headline: latest full year vs 2019, then "what changed" (prices vs incomes vs rates)
    head = (f"A typical home's mortgage payment takes {full['share']:.0f}% of median household income"
            + (f", up from {base['share']:.0f}% in 2019." if base else "."))
    sub = ""
    if base:
        p_chg = (full["price"] / base["price"] - 1) * 100
        i_chg = (full["income"] / base["income"] - 1) * 100
        sub = (f"Since 2019: prices {p_chg:+.0f}%, income {i_chg:+.0f}%, rates {base['rate']:.2f}% → {full['rate']:.2f}%. "
               f"Payment ${payment(base['price'], base['rate']):,.0f} → ${payment(full['price'], full['rate']):,.0f}/mo. ")
    sub += (f"{peak['year']} peak {peak['share']:.1f}%"
            + (f", above {bubble['year']}'s bubble." if peak["share"] > bubble["share"] else "."))
    return {
        "headline": head, "sub": sub, "years": years, "latest": latest,
        "peak": {"year": peak["year"], "share": peak["share"]}, "bubble": {"year": bubble["year"], "share": bubble["share"]},
        "first_zillow_year": first_z,
        "full_year": full["year"],
        "stats": [
            {"label": f"Payment as % of median income, {full['year']}", "value": f"{full['share']:.1f}%",
             "when": (f"2019: {base['share']:.1f}% · " if base else "")
                     + (f"{now['label']}: {now['share']:.1f}% (est.)" if latest else "")},
            {"label": f"Price-to-income, {full['year']}", "value": f"{full['p2i']:.2f}×",
             "when": (f"2019: {base['p2i']:.2f}× · " if base else "") + f"{bubble['year']}: {by[bubble['year']]['p2i']:.2f}×"},
            {"label": f"Typical home price, {full['year']} (Zillow median sale)", "value": f"${full['price']:,.0f}",
             "when": f"at {full['rate']:.2f}% average 30-yr rate"},
        ],
        "notes": [
            "Zillow's median runs below the National Association of Realtors' widely cited median existing-home price, "
            "so these levels are conservative; the trend is the same.",
            f"Price = Zillow Research's U.S. median sale price (single-family homes and condos). Years before {first_z} are "
            "estimated by scaling the S&P CoreLogic Case-Shiller national index to Zillow's level.",
            "Payment = principal and interest on a 30-year fixed loan with 20% down, at that year's average Freddie Mac "
            "rate, divided by Census median household income. Taxes and insurance are not included. Income is published "
            f"each September, so the newest point ({now.get('label', '')}) uses {inc_last[0][:4]} income.",
            "The dashed line uses the Census median price of new homes only. New homes are a minority of sales and are "
            "usually pricier, so it sits higher.",
        ],
        "source": {"ids": ["ZILLOW", "CSUSHPISA", "MSPUS", "MEHOINUSA646N", "MORTGAGE30US"],
                   "latest": {"ZILLOW": last, "MEHOINUSA646N": inc_last[0]}, "fetched": meta.get("fetched"),
                   "label": "Zillow Research (median sale price, used with attribution) · CSUSHPISA · MSPUS · MEHOINUSA646N · MORTGAGE30US"},
    }
