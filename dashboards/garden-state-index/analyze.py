#!/usr/bin/env python3
"""Garden State Index: do great soundtracks make audiences like a film more than critics do?

Reads data.csv (hand-collected, one source link per row) and computes every
derived number here, so nothing downstream is typed by hand.

Sample (column `role`, see notes.md for the selection rule):
  strong_rule  every film whose soundtrack album the RIAA certified 5x platinum or more
  control      for each year with a strong_rule film, that year's top-grossing US film
               with no music Oscar nomination and no platinum soundtrack
  hand_picked  the original illustrative picks; shown, but kept out of the test

Steps:
  1. Put both ratings on one scale. IMDb bunches up between ~6 and 8, Metacritic
     spreads from ~30 to 100, so each becomes a z-score across the whole sample.
  2. Halo = audience z minus critic z. Positive = audiences like it more than critics.
  3. Grade = halo mapped to F..A+.
  4. Quadrant = film strength (Metascore >= FILM_STRONG_MC) x music strength (role).
  5. Test: is the halo bigger for strong-music films than for controls?
     - difference in means, with a permutation test (shuffle the labels 20,000 times)
     - year-matched pairs: each year's strong-music films vs that year's control
     - correlation between platinum count and halo among strong-music films

Writes results.csv, summary.md and (if matplotlib is installed) garden_state_index.png.
Standard library only, plus optional matplotlib.
"""
import csv
import random
import statistics
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).parent
DATA = HERE / "data.csv"
RESULTS = HERE / "results.csv"
SUMMARY = HERE / "summary.md"
CHART = HERE / "garden_state_index.png"

FILM_STRONG_MC = 70   # Metascore at or above which the film itself counts as strong
THIN_REVIEWS = 10     # flag Metascores built from fewer critic reviews than this
PERMUTATIONS = 20_000
SEED = 7

GRADES = [
    (1.50, "A+"), (1.00, "A"), (0.75, "A-"),
    (0.50, "B+"), (0.25, "B"), (0.00, "B-"),
    (-0.25, "C+"), (-0.50, "C"), (-0.75, "C-"),
    (-1.00, "D"),
]

# Repo palette (site/assets/foundry.css).
COLOR = {"strong_rule": "#B0461A", "hand_picked": "#8C6D00", "control": "#1F64A8"}
LABEL = {"strong_rule": "Soundtrack 5x+ platinum", "hand_picked": "Original hand-picked",
         "control": "Year-matched control"}


def load():
    with DATA.open(newline="") as f:
        rows = list(csv.DictReader(f))
    for r in rows:
        r["year"] = int(r["year"])
        r["imdb"] = float(r["imdb"])
        r["metacritic"] = float(r["metacritic"])
        r["mc_reviews"] = int(r["mc_reviews"])
        r["riaa_platinum_us"] = float(r["riaa_platinum_us"])
    return rows


def zscores(values):
    mean, sd = statistics.fmean(values), statistics.pstdev(values)
    return [(v - mean) / sd for v in values]


def grade(halo):
    for floor, letter in GRADES:
        if halo >= floor:
            return letter
    return "F"


def compute(rows):
    for r, za, zc in zip(rows, zscores([r["imdb"] for r in rows]),
                         zscores([r["metacritic"] for r in rows])):
        r["z_audience"], r["z_critic"] = za, zc
        r["halo"] = za - zc
        r["grade"] = grade(r["halo"])
        film = "strong film" if r["metacritic"] >= FILM_STRONG_MC else "weaker film"
        music = "forgettable music" if r["role"] == "control" else "strong music"
        r["quadrant"] = f"{film}, {music}"
        r["thin_critic_sample"] = r["mc_reviews"] < THIN_REVIEWS
    rows.sort(key=lambda r: r["halo"], reverse=True)
    return rows


def permutation_p(a, b, n, seed):
    """Share of label shuffles whose mean gap is at least as large as the observed one."""
    observed = statistics.fmean(a) - statistics.fmean(b)
    pooled, k = a + b, len(a)
    rng = random.Random(seed)
    hits = 0
    for _ in range(n):
        rng.shuffle(pooled)
        if statistics.fmean(pooled[:k]) - statistics.fmean(pooled[k:]) >= observed:
            hits += 1
    return observed, hits / n


def test(rows):
    strong = [r for r in rows if r["role"] == "strong_rule"]
    control = [r for r in rows if r["role"] == "control"]
    gap, p = permutation_p([r["halo"] for r in strong], [r["halo"] for r in control],
                           PERMUTATIONS, SEED)
    by_year = defaultdict(list)
    for r in strong:
        by_year[r["year"]].append(r["halo"])
    pairs = []
    for c in sorted(control, key=lambda r: r["year"]):
        if by_year[c["year"]]:
            pairs.append((c["year"], statistics.fmean(by_year[c["year"]]) - c["halo"], c["film"]))
    corr = statistics.correlation([r["riaa_platinum_us"] for r in strong], [r["halo"] for r in strong])
    # Robustness: audiences and critics only partly agree, so a film with low critic
    # scores tends to get a positive halo by regression to the mean alone. Use the
    # residual from predicting the audience score with the critic score instead.
    slope, icpt = statistics.linear_regression([r["z_critic"] for r in rows], [r["z_audience"] for r in rows])
    resid = {r["film"]: r["z_audience"] - (slope * r["z_critic"] + icpt) for r in rows}
    rgap, rp = permutation_p([resid[r["film"]] for r in strong], [resid[r["film"]] for r in control],
                             PERMUTATIONS, SEED)
    return {
        "resid_gap": rgap, "resid_p": rp, "slope": slope,
        "n_strong": len(strong), "n_control": len(control),
        "mean_strong": statistics.fmean(r["halo"] for r in strong),
        "mean_control": statistics.fmean(r["halo"] for r in control),
        "gap": gap, "p": p, "pairs": pairs,
        "pairs_positive": sum(1 for _, d, _ in pairs if d > 0),
        "pair_mean": statistics.fmean(d for _, d, _ in pairs),
        "corr_riaa_halo": corr,
    }


def write_results(rows):
    cols = ["film", "year", "role", "imdb", "metacritic", "mc_reviews", "riaa_platinum_us",
            "z_audience", "z_critic", "halo", "grade", "quadrant", "thin_critic_sample"]
    with RESULTS.open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(cols)
        for r in rows:
            w.writerow([round(r[c], 2) if isinstance(r[c], float) else r[c] for c in cols])


def write_summary(rows, t):
    quad = defaultdict(list)
    for r in rows:
        quad[r["quadrant"]].append(r["film"])
    lines = [
        "# Garden State Index: results (generated by analyze.py; do not edit)",
        "",
        f"Sample: {len(rows)} films. {t['n_strong']} with 5x+ platinum soundtracks, "
        f"{t['n_control']} year-matched controls, {len(rows) - t['n_strong'] - t['n_control']} hand-picked (excluded from the test).",
        "",
        "## Does a great soundtrack go with an audience halo?",
        "",
        f"- Mean halo, strong-music films: {t['mean_strong']:+.2f} SD",
        f"- Mean halo, controls: {t['mean_control']:+.2f} SD",
        f"- Gap: {t['gap']:+.2f} SD; permutation p = {t['p']:.3f} (one-sided, {PERMUTATIONS:,} shuffles)",
        f"- Year-matched pairs: strong-music films beat their control in {t['pairs_positive']} of {len(t['pairs'])} years "
        f"(mean pair gap {t['pair_mean']:+.2f} SD)",
        f"- Robustness (residual halo, controls for regression to the mean; slope {t['slope']:.2f}): "
        f"gap {t['resid_gap']:+.2f} SD, p = {t['resid_p']:.3f}",
        f"- Among strong-music films, correlation of platinum count with halo: r = {t['corr_riaa_halo']:+.2f}",
        "",
        "## Year-matched pairs (strong-music halo minus control halo)",
        "",
        "| Year | Gap (SD) | Control |",
        "|--|--|--|",
    ]
    lines += [f"| {y} | {d:+.2f} | {c} |" for y, d, c in t["pairs"]]
    lines += ["", "## Quadrants", ""]
    for q in sorted(quad):
        lines.append(f"- **{q}** ({len(quad[q])}): {', '.join(quad[q])}")
    lines += ["", "## All films, biggest halo first", "",
              "| Film | Year | Role | IMDb | Metascore | Halo | Grade |", "|--|--|--|--|--|--|--|"]
    for r in rows:
        flag = "*" if r["thin_critic_sample"] else ""
        lines.append(f"| {r['film']} | {r['year']} | {r['role']} | {r['imdb']:.1f} | "
                     f"{r['metacritic']:.0f}{flag} | {r['halo']:+.2f} | {r['grade']} |")
    lines += ["", f"\\* fewer than {THIN_REVIEWS} critic reviews on Metacritic", ""]
    SUMMARY.write_text("\n".join(lines))


def plot(rows):
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        print("matplotlib not installed; skipped chart")
        return
    fig, ax = plt.subplots(figsize=(9, 7))
    lim = 2.9
    ax.fill_between([-lim, lim], [-lim, lim], lim, color="#B0461A", alpha=0.06, lw=0)
    ax.plot([-lim, lim], [-lim, lim], color="#6E7A70", lw=1, ls="--")
    ax.text(-lim + 0.1, lim - 0.3, "Audiences like it more than critics", color="#8A3A17", fontsize=9)
    ax.text(lim - 0.1, -lim + 0.15, "Critics like it more", color="#56625A", fontsize=9, ha="right")
    for role in ("control", "strong_rule", "hand_picked"):
        pts = [r for r in rows if r["role"] == role]
        ax.scatter([r["z_critic"] for r in pts], [r["z_audience"] for r in pts],
                   s=[36 + 10 * r["riaa_platinum_us"] for r in pts], color=COLOR[role],
                   alpha=0.85, edgecolor="white", lw=1, label=LABEL[role], zorder=3)
    # Label the hand-picked films and the four biggest halos in each direction.
    keep = {r["film"] for r in rows if r["role"] == "hand_picked"}
    keep |= {r["film"] for r in rows[:4]} | {r["film"] for r in rows[-4:]}
    for r in rows:
        if r["film"] not in keep:
            continue
        right = r["z_critic"] > lim - 1.2
        ax.annotate(f"{r['film']} ({r['grade']})", (r["z_critic"], r["z_audience"]), fontsize=7.5,
                    xytext=(-7 if right else 7, -3), textcoords="offset points",
                    ha="right" if right else "left", color="#17211A")
    ax.set_xlim(-lim, lim)
    ax.set_ylim(-lim, lim)
    ax.set_aspect("equal")
    ax.set_xlabel("Critics (Metacritic, z-score)")
    ax.set_ylabel("Audiences (IMDb, z-score)")
    ax.set_title("Garden State Index: audience vs critic rating\n(dot size = US RIAA platinum multiple)",
                 fontsize=11)
    ax.grid(True, color="#DEE3D5", lw=0.6)
    ax.legend(loc="lower right", fontsize=8, frameon=False, bbox_to_anchor=(1, 0.06))
    fig.tight_layout()
    fig.savefig(CHART, dpi=130)
    print(f"Wrote {CHART.name}")


def main():
    rows = compute(load())
    t = test(rows)
    write_results(rows)
    write_summary(rows, t)
    print(SUMMARY.read_text())
    plot(rows)


if __name__ == "__main__":
    main()
