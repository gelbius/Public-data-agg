#!/usr/bin/env python3
"""Garden State Index: do great soundtracks make audiences like a film more than critics do?

Reads data.csv (hand-collected, one source link per row) and computes every
derived number here, so nothing downstream is typed by hand.

Sample (column `role`; selection rules in notes.md):
  strong_platinum  soundtrack album certified 5x platinum or more by the RIAA
  strong_score     Best Original Score Oscar winner, 1977-2000
  control          for each year with a strong-music film, that year's top-grossing US
                   film with no music Oscar nomination and no platinum soundtrack
  hand_picked      the original illustrative picks; shown, but kept out of every test

Steps:
  1. Put both ratings on one scale: z-scores across the whole sample.
  2. Halo = audience z minus critic z. Positive = audiences like it more than critics.
  3. Grade = halo mapped to F..A+.
  4. Tests (strong-music vs controls):
     a. raw gap in mean halo, permutation test
     b. year-matched pairs
     c. regression that holds other causes of audience/critic divergence fixed:
        genre (comedy, action, family vs drama), sequel, decade; then again adding a
        "musical" flag (risk: musicals ARE the music, so this can over-control)
     d. robustness: residual halo (controls for regression to the mean)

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

FILM_STRONG_MC = 70
THIN_REVIEWS = 10
PERMUTATIONS = 10_000
SEED = 7
GENRES = ["comedy", "action", "family"]   # drama is the baseline

GRADES = [
    (1.50, "A+"), (1.00, "A"), (0.75, "A-"),
    (0.50, "B+"), (0.25, "B"), (0.00, "B-"),
    (-0.25, "C+"), (-0.50, "C"), (-0.75, "C-"),
    (-1.00, "D"),
]

# Repo palette (site/assets/foundry.css).
COLOR = {"strong_platinum": "#B0461A", "strong_score": "#7A45A8",
         "control": "#1F64A8", "hand_picked": "#8C6D00"}
LABEL = {"strong_platinum": "Soundtrack 5x+ platinum", "strong_score": "Best Score Oscar winner",
         "control": "Year-matched control", "hand_picked": "Original hand-picked"}


# ---------- data ----------

def load():
    with DATA.open(newline="") as f:
        rows = list(csv.DictReader(f))
    for r in rows:
        r["year"] = int(r["year"])
        r["imdb"] = float(r["imdb"])
        r["metacritic"] = float(r["metacritic"])
        r["mc_reviews"] = int(r["mc_reviews"]) if r["mc_reviews"] else None
        r["riaa_platinum_us"] = float(r["riaa_platinum_us"])
        r["musical"] = int(r["musical"])
        r["sequel"] = int(r["sequel"])
        r["strong"] = r["role"].startswith("strong")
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
        music = "strong music" if r["role"] != "control" else "forgettable music"
        r["quadrant"] = f"{film}, {music}"
        r["thin_critic_sample"] = r["mc_reviews"] is None or r["mc_reviews"] < THIN_REVIEWS
    rows.sort(key=lambda r: r["halo"], reverse=True)
    return rows


# ---------- stats helpers (standard library only) ----------

def solve(a, b):
    """Solve a x = b by Gaussian elimination with partial pivoting."""
    n = len(a)
    m = [row[:] + [b[i]] for i, row in enumerate(a)]
    for c in range(n):
        p = max(range(c, n), key=lambda i: abs(m[i][c]))
        m[c], m[p] = m[p], m[c]
        for i in range(n):
            if i != c:
                f = m[i][c] / m[c][c]
                m[i] = [x - f * y for x, y in zip(m[i], m[c])]
    return [m[i][n] / m[i][i] for i in range(n)]


def inverse(a):
    n = len(a)
    cols = [solve(a, [1.0 if i == j else 0.0 for i in range(n)]) for j in range(n)]
    return [[cols[j][i] for j in range(n)] for i in range(n)]


def ols(x, y):
    """Coefficients and classical standard errors."""
    k = len(x[0])
    xtx = [[sum(r[i] * r[j] for r in x) for j in range(k)] for i in range(k)]
    xty = [sum(r[i] * yi for r, yi in zip(x, y)) for i in range(k)]
    beta = solve(xtx, xty)
    resid = [yi - sum(b * xi for b, xi in zip(beta, r)) for r, yi in zip(x, y)]
    s2 = sum(e * e for e in resid) / (len(y) - k)
    inv = inverse(xtx)
    se = [(s2 * inv[i][i]) ** 0.5 for i in range(k)]
    return beta, se


def design(rows, with_musical):
    names = ["intercept", "strong_music"] + [f"genre_{g}" for g in GENRES] + ["sequel", "decade"]
    if with_musical:
        names.append("musical")
    x = []
    for r in rows:
        v = [1.0, float(r["strong"])] + [float(r["genre"] == g) for g in GENRES]
        v += [float(r["sequel"]), (r["year"] - 1990) / 10]
        if with_musical:
            v.append(float(r["musical"]))
        x.append(v)
    return names, x


def regression(rows, with_musical, rng):
    names, x = design(rows, with_musical)
    y = [r["halo"] for r in rows]
    beta, se = ols(x, y)
    # Permutation test for the music coefficient: shuffle which films are "strong music".
    labels = [row[1] for row in x]
    hits = 0
    for _ in range(PERMUTATIONS):
        rng.shuffle(labels)
        xp = [row[:1] + [lab] + row[2:] for row, lab in zip(x, labels)]
        if ols(xp, y)[0][1] >= beta[1]:
            hits += 1
    return dict(zip(names, beta)), dict(zip(names, se)), hits / PERMUTATIONS


def permutation_gap(a, b, rng):
    observed = statistics.fmean(a) - statistics.fmean(b)
    pooled, k = a + b, len(a)
    hits = 0
    for _ in range(PERMUTATIONS):
        rng.shuffle(pooled)
        if statistics.fmean(pooled[:k]) - statistics.fmean(pooled[k:]) >= observed:
            hits += 1
    return observed, hits / PERMUTATIONS


# ---------- analysis ----------

def test(rows):
    rng = random.Random(SEED)
    test_rows = [r for r in rows if r["role"] != "hand_picked"]
    control = [r["halo"] for r in test_rows if r["role"] == "control"]
    groups = {
        "All strong-music films": [r["halo"] for r in test_rows if r["strong"]],
        "Soundtrack 5x+ platinum": [r["halo"] for r in test_rows if r["role"] == "strong_platinum"],
        "Best Score Oscar winners": [r["halo"] for r in test_rows if r["role"] == "strong_score"],
    }
    gaps = {k: (len(v), statistics.fmean(v), *permutation_gap(v, control, rng)) for k, v in groups.items()}

    by_year = defaultdict(list)
    for r in test_rows:
        if r["strong"]:
            by_year[r["year"]].append(r["halo"])
    pairs = [(c["year"], statistics.fmean(by_year[c["year"]]) - c["halo"], c["film"])
             for c in sorted((r for r in test_rows if r["role"] == "control"), key=lambda r: r["year"])
             if by_year[c["year"]]]

    slope, icpt = statistics.linear_regression([r["z_critic"] for r in rows], [r["z_audience"] for r in rows])
    resid = {r["film"]: r["z_audience"] - (slope * r["z_critic"] + icpt) for r in rows}
    rgap, rp = permutation_gap([resid[r["film"]] for r in test_rows if r["strong"]],
                               [resid[r["film"]] for r in test_rows if r["role"] == "control"], rng)

    return {
        "n_control": len(control), "mean_control": statistics.fmean(control), "gaps": gaps,
        "pairs": pairs, "pairs_positive": sum(1 for _, d, _ in pairs if d > 0),
        "pair_mean": statistics.fmean(d for _, d, _ in pairs),
        "resid_gap": rgap, "resid_p": rp,
        "reg": regression(test_rows, False, rng),
        "reg_musical": regression(test_rows, True, rng),
        "n_test": len(test_rows),
    }


# ---------- outputs ----------

def write_results(rows):
    cols = ["film", "year", "role", "genre", "musical", "sequel", "imdb", "metacritic", "mc_reviews",
            "riaa_platinum_us", "z_audience", "z_critic", "halo", "grade", "quadrant", "thin_critic_sample"]
    with RESULTS.open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(cols)
        for r in rows:
            w.writerow([round(r[c], 2) if isinstance(r[c], float) else r[c] for c in cols])


def reg_table(name, beta, se, p):
    lines = [f"**{name}** (music permutation p = {p:.3f})", "", "| Term | Effect on halo (SD) | Std. error |", "|--|--|--|"]
    for k in beta:
        if k != "intercept":
            lines.append(f"| {k} | {beta[k]:+.2f} | {se[k]:.2f} |")
    return lines + [""]


def write_summary(rows, t):
    lines = [
        "# Garden State Index: results (generated by analyze.py; do not edit)", "",
        f"Sample: {len(rows)} films. Tests use {t['n_test']} (hand-picked films excluded).", "",
        "## 1. Raw comparison with year-matched controls", "",
        f"Controls (n = {t['n_control']}): mean halo {t['mean_control']:+.2f} SD", "",
        "| Group | n | Mean halo | Gap vs controls | Permutation p |", "|--|--|--|--|--|",
    ]
    for k, (n, mean, gap, p) in t["gaps"].items():
        lines.append(f"| {k} | {n} | {mean:+.2f} | {gap:+.2f} | {p:.3f} |")
    lines += [
        "",
        f"- Year-matched pairs: strong-music films beat their control in {t['pairs_positive']} of {len(t['pairs'])} years "
        f"(mean pair gap {t['pair_mean']:+.2f} SD)",
        f"- Robustness (residual halo, removes regression to the mean): gap {t['resid_gap']:+.2f} SD, p = {t['resid_p']:.3f}",
        "",
        "## 2. Holding other causes fixed (regression)", "",
        "Other things that make audiences and critics disagree, measured as tags: genre (drama is the baseline), "
        "sequel, and decade. The music effect below is what's left after those are accounted for.", "",
    ]
    lines += reg_table("Model A: music + genre + sequel + decade", *t["reg"])
    lines += reg_table("Model B: Model A + musical flag (may over-control)", *t["reg_musical"])
    lines += ["## 3. Year-matched pairs", "", "| Year | Gap (SD) | Control |", "|--|--|--|"]
    lines += [f"| {y} | {d:+.2f} | {c} |" for y, d, c in t["pairs"]]
    lines += ["", "## 4. All films, biggest halo first", "",
              "| Film | Year | Role | Genre | IMDb | Metascore | Halo | Grade |", "|--|--|--|--|--|--|--|--|"]
    for r in rows:
        flag = "*" if r["thin_critic_sample"] else ""
        lines.append(f"| {r['film']} | {r['year']} | {r['role']} | {r['genre']} | {r['imdb']:.1f} | "
                     f"{r['metacritic']:.0f}{flag} | {r['halo']:+.2f} | {r['grade']} |")
    lines += ["", f"\\* fewer than {THIN_REVIEWS} critic reviews on Metacritic (or count unknown)", ""]
    SUMMARY.write_text("\n".join(lines))


def plot(rows):
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        print("matplotlib not installed; skipped chart")
        return
    fig, ax = plt.subplots(figsize=(9, 7.5))
    lim = 3.0
    ax.fill_between([-lim, lim], [-lim, lim], lim, color="#B0461A", alpha=0.06, lw=0)
    ax.plot([-lim, lim], [-lim, lim], color="#6E7A70", lw=1, ls="--")
    ax.text(-lim + 0.1, lim - 0.3, "Audiences like it more than critics", color="#8A3A17", fontsize=9)
    ax.text(lim - 0.1, -lim + 0.15, "Critics like it more", color="#56625A", fontsize=9, ha="right")
    for role in ("control", "strong_score", "strong_platinum", "hand_picked"):
        pts = [r for r in rows if r["role"] == role]
        ax.scatter([r["z_critic"] for r in pts], [r["z_audience"] for r in pts], s=46, color=COLOR[role],
                   alpha=0.85, edgecolor="white", lw=1, label=LABEL[role], zorder=3)
    keep = {r["film"] for r in rows if r["role"] == "hand_picked"}
    keep |= {r["film"] for r in rows[:4]} | {r["film"] for r in rows[-4:]}
    placed = []
    for r in rows:
        if r["film"] in keep:
            x, y = r["z_critic"], r["z_audience"]
            dy = -3
            while any(abs(x - px) < 1.2 and abs(y + dy / 40 - py) < 0.12 for px, py in placed):
                dy -= 9   # nudge down until it clears an earlier label
            placed.append((x, y + dy / 40))
            right = x > lim - 1.3
            ax.annotate(f"{r['film']} ({r['grade']})", (x, y), fontsize=7.5,
                        xytext=(-7 if right else 7, dy), textcoords="offset points",
                        ha="right" if right else "left", color="#17211A")
    ax.set_xlim(-lim, lim)
    ax.set_ylim(-lim, lim)
    ax.set_aspect("equal")
    ax.set_xlabel("Critics (Metacritic, z-score)")
    ax.set_ylabel("Audiences (IMDb, z-score)")
    ax.set_title(f"Garden State Index: audience vs critic rating ({len(rows)} films)", fontsize=11)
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
