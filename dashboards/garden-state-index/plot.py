#!/usr/bin/env python3
"""Simple scatter of Garden State Index films.
Uses only the standard library + optional matplotlib if present.
"""
import csv
from pathlib import Path

try:
    import matplotlib.pyplot as plt
    HAS_MPL = True
except ImportError:
    HAS_MPL = False

DATA = Path(__file__).with_name("data.csv")

def load():
    rows = []
    with DATA.open() as f:
        for r in csv.DictReader(f):
            r["imdb"] = float(r["imdb"])
            r["riaa_platinum_us"] = float(r["riaa_platinum_us"])
            rows.append(r)
    return rows

def main():
    rows = load()
    if not HAS_MPL:
        print("matplotlib not installed; printing table only")
        for r in rows:
            print(f"{r['film']:25} IMDb {r['imdb']:3.1f}  {r['riaa_platinum_us']:4.0f}×  {r['quadrant']}")
        return
    fig, ax = plt.subplots(figsize=(8, 5))
    for r in rows:
        color = "red" if r["quadrant"] == "Index" else "blue"
        ax.scatter(r["riaa_platinum_us"], r["imdb"], color=color, s=60)
        ax.annotate(r["film"], (r["riaa_platinum_us"], r["imdb"]), fontsize=8, xytext=(4, 4), textcoords="offset points")
    ax.set_xlabel("US RIAA platinum multiples")
    ax.set_ylabel("IMDb rating")
    ax.set_title("Garden State Index: IMDb vs soundtrack commercial strength")
    ax.grid(True, alpha=0.3)
    fig.tight_layout()
    fig.savefig(Path(__file__).with_name("garden_state_index.png"), dpi=120)
    print("Wrote garden_state_index.png")

if __name__ == "__main__":
    main()
