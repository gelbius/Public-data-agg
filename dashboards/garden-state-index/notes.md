# Garden State Index

A working exploration of films whose perceived quality appears elevated relative to their cinematic merits, largely because of an exceptional score or soundtrack.

## Core idea

The **Garden State Index** names a class of movies that people rate more highly than the film itself warrants, because the soundtrack is so strong. *Garden State* (2004) is the archetype: a quirky indie that many remember fondly largely because of its curated indie soundtrack (The Shins, Iron & Wine, Coldplay, etc.). Zach Braff won a Grammy for the compilation.

Another candidate is *Home Alone* (1990): a fun kids' Christmas comedy elevated by a John Williams score (Oscar-nominated).

## 2×2 framing

|  | Strong score / soundtrack | Forgettable or weak score |
|--|---------------------------|---------------------------|
| **Strong film** | Transcendent (great movie + great score) | Great film, under-appreciated score |
| **Mediocre / weak film** | **Garden State Index** (overrated because of the music) | Just mediocre / bad |

## Method

All derived numbers come from `analyze.py`; `data.csv` holds only sourced inputs.

- **Audience rating**: IMDb user rating, as entered 2026-12-08 (ratings drift; refresh before publishing).
- **Critic rating (what the film "deserves")**: Metacritic Metascore, a weighted average of professional reviews. Link per film in `data.csv`.
- **Same scale first**: IMDb scores bunch up between ~6 and 8 while Metacritic spreads ~30–100, so both are converted to z-scores (distance from the sample average, in standard deviations) before comparing.
- **Halo** = audience z − critic z. Positive = audiences like the film more than critics do.
- **Grade**: halo mapped to F…A+ (A+ ≥ 1.5 SD of halo, F < −1.0). A+ = the biggest audience-over-critic gap.
- **Quadrant**: film is "strong" if Metascore ≥ 70. Every film in the sample was chosen for its music, so all sit in the strong-music column for now.
- **Music strength (provisional)**: US RIAA platinum multiples of the soundtrack album (dot size on the chart). Works for pop/rock compilations; misses orchestral scores.

Run: `python3 dashboards/garden-state-index/analyze.py` → `results.csv` and `garden_state_index.png` (the PNG is not committed).

## First results (9 films)

- The halo does not yet track the music. *Interstellar* has the largest audience-over-critic gap (A-); *Garden State* itself grades C+ (audiences and critics roughly agree).
- *Saturday Night Fever* moves out of the Index: critics rated it 77, above *Interstellar*. It grades F (critics like it far more than IMDb users do).
- *The Bodyguard* and *Top Gun* show the expected pattern: weak critic scores, audiences more forgiving (B).
- *Home Alone* and *Saturday Night Fever* rest on fewer than 10 critic reviews; treat with caution.

## Caveats

- Z-scores are relative to this hand-picked sample, so grades will shift as films are added.
- Pop compilation soundtracks and original orchestral scores are not the same product.
- Selection started from known strong soundtracks, so the weak-music column is empty.

## Open items

- Cross-check the halo against a second critic source (Rotten Tomatoes average rating, not the Tomatometer %) and Letterboxd.
- Add a second music-strength measure that catches scores (Oscar/Grammy music nominations, streaming counts).
- Grow to 30–50 films picked by a rule (e.g. every platinum soundtrack plus every Best Score nominee), filling all four quadrants, including weak-music controls.
- Score against a broad reference set of films rather than this sample, so grades don't move when a film is added.
- Check Metacritic and Rotten Tomatoes terms before automating any data pulls.
