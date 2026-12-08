#!/usr/bin/env python3
"""Garden State Index: how much do audiences like a film more than critics do?

Reads data.csv (hand-collected, one source link per row) and computes every
derived number here, so nothing downstream is typed by hand:

  1. Put both ratings on the same scale. IMDb scores bunch up between ~6 and 8,
     Metacritic spreads from ~30 to 100, so each is converted to a z-score
     (how many standard deviations above or below the sample average).
  2. Halo = audience z minus critic z. Positive means audiences rate the film
     higher than critics, relative to the rest of the sample.
  3. Grade = the halo mapped to F..A+ (A+ = biggest audience-over-critic gap).
  4. Quadrant = film strength from Metacritic (>= FILM_STRONG_MC is "strong").
     Every film here was picked for its music, so all sit in the strong-music
     column for now (see notes.md, open items).

Writes results.csv and, if matplotlib is installed, garden_state_index.png.
Standard library only, plus optional matplotlib.
"""
import csv
import statistics
from pathlib import Path

HERE = Path(__file__).parent
DATA = HERE / "data.csv"
RESULTS = HERE / "results.csv"
CHART = HERE / "garden_state_index.png"

FILM_STRONG_MC = 70   # Metacritic score at or above which the film itself counts as strong
THIN_REVIEWS = 10     # flag Metacritic scores built from fewer critic reviews than this

# Halo (in standard deviations) -> letter grade, checked top-down.
GRADES = [
    (1.50, "A+"), (1.00, "A"), (0.75, "A-"),
    (0.50, "B+"), (0.25, "B"), (0.00, "B-"),
    (-0.25, "C+"), (-0.50, "C"), (-0.75, "C-"),
    (-1.00, "D"),
]

# Repo palette (site/assets/foundry.css), color-blind-safe pair.
COLOR = {"Garden State Index": "#B0461A", "Transcendent": "#1F64A8"}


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
    mean = statistics.fmean(values)
    sd = statistics.pstdev(values)
    return [(v - mean) / sd for v in values]


def grade(halo):
    for floor, letter in GRADES:
        if halo >= floor:
            return letter
    return "F"


def compute(rows):
    z_aud = zscores([r["imdb"] for r in rows])
    z_crit = zscores([r["metacritic"] for r in rows])
    for r, za, zc in zip(rows, z_aud, z_crit):
        r["z_audience"] = za
        r["z_critic"] = zc
        r["halo"] = za - zc
        r["grade"] = grade(r["halo"])
        r["quadrant"] = "Transcendent" if r["metacritic"] >= FILM_STRONG_MC else "Garden State Index"
        r["thin_critic_sample"] = r["mc_reviews"] < THIN_REVIEWS
    rows.sort(key=lambda r: r["halo"], reverse=True)
    return rows


def write_results(rows):
    cols = ["film", "year", "imdb", "metacritic", "mc_reviews", "riaa_platinum_us",
            "z_audience", "z_critic", "halo", "grade", "quadrant", "thin_critic_sample"]
    with RESULTS.open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(cols)
        for r in rows:
            w.writerow([round(r[c], 2) if isinstance(r[c], float) else r[c] for c in cols])


def print_table(rows):
    print(f"{'Film':22} {'IMDb':>4} {'MC':>4} {'Halo':>6} {'Grade':>5}  Quadrant")
    for r in rows:
        flag = " *" if r["thin_critic_sample"] else ""
        print(f"{r['film']:22} {r['imdb']:4.1f} {r['metacritic']:4.0f} {r['halo']:+6.2f} {r['grade']:>5}  {r['quadrant']}{flag}")
    print(f"* fewer than {THIN_REVIEWS} critic reviews on Metacritic")


def plot(rows):
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        print("matplotlib not installed; skipped chart")
        return
    fig, ax = plt.subplots(figsize=(8.5, 6))
    lim = 2.4
    # Above the diagonal = audiences like it more than critics (the halo).
    ax.fill_between([-lim, lim], [-lim, lim], lim, color="#B0461A", alpha=0.06, lw=0)
    ax.plot([-lim, lim], [-lim, lim], color="#6E7A70", lw=1, ls="--")
    ax.text(-lim + 0.1, lim - 0.25, "Audiences like it more than critics", color="#8A3A17", fontsize=9)
    ax.text(lim - 0.1, -lim + 0.15, "Critics like it more", color="#56625A", fontsize=9, ha="right")
    for quad, color in COLOR.items():
        pts = [r for r in rows if r["quadrant"] == quad]
        ax.scatter([r["z_critic"] for r in pts], [r["z_audience"] for r in pts],
                   s=[40 + 12 * r["riaa_platinum_us"] for r in pts],
                   color=color, alpha=0.85, edgecolor="white", lw=1, label=quad, zorder=3)
    for r in rows:
        right_edge = r["z_critic"] > lim - 1.0  # put labels near the right edge on the left side
        ax.annotate(f"{r['film']} ({r['grade']})", (r["z_critic"], r["z_audience"]),
                    fontsize=8, xytext=(-7 if right_edge else 7, -3), textcoords="offset points",
                    ha="right" if right_edge else "left", color="#17211A")
    ax.set_xlim(-lim, lim)
    ax.set_ylim(-lim, lim)
    ax.set_aspect("equal")
    ax.set_xlabel("Critics (Metacritic, z-score within sample)")
    ax.set_ylabel("Audiences (IMDb, z-score within sample)")
    ax.set_title("Garden State Index: audience rating vs critic rating\n(dot size = US RIAA platinum multiple)", fontsize=11)
    ax.grid(True, color="#DEE3D5", lw=0.6)
    ax.legend(loc="lower left", fontsize=8, frameon=False, bbox_to_anchor=(0, 0.06))
    fig.tight_layout()
    fig.savefig(CHART, dpi=130)
    print(f"Wrote {CHART.name}")


def main():
    rows = compute(load())
    write_results(rows)
    print_table(rows)
    plot(rows)


if __name__ == "__main__":
    main()
