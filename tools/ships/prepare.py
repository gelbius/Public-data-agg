"""Turn the CLIWOC 2.1 ship logbooks into the small files dashboard 06 loads.

Usage: python3 tools/ships/prepare.py <work-folder>
  <work-folder>/cliwoc21.gpkg          from https://historicalclimatology.com/cliwoc.html (89 MB zip)
  <work-folder>/ne_50m_land.zip        from https://www.naturalearthdata.com/

Needs numpy, shapely, pyproj, pyogrio, geopandas. Writes to data/ships/:
  tracks.bin    every plotted track: position and date of each log entry (gzip)
  voyages.json  who sailed: ship, captain, owner, from, to
  base.json     coastlines and place names
  stats.json    counts used on the page, and what was left out
"""
import datetime as dt
import gzip
import json
import re
import sqlite3
import sys
from collections import Counter, defaultdict
from pathlib import Path

import geopandas as gpd
import numpy as np
import shapely
from pyproj import Geod, Transformer
from shapely.ops import unary_union

WORK, OUT = Path(sys.argv[1]), Path(__file__).resolve().parents[2] / "data" / "ships"
LAND = sys.argv[2] if len(sys.argv) > 2 else str(WORK / "ne_50m_land.zip")
NATIONS = ["BRITISH", "DUTCH", "SPANISH", "FRENCH"]
START, END = 1750, 1855
LON0 = 11                       # centre of the map; the cut runs through the Bering Strait
CRS = f"+proj=eqearth +lon_0={LON0} +datum=WGS84 +units=m"
Q, X0, Y0 = 600, -17_300_000, -8_400_000   # one step = 600 m
MAX_GAP, MAX_KM_DAY = 10, 500   # break a track after 10 silent days, or faster than about 11 knots all day
INLAND_KM = 60                  # a position further inland than this is an error
geod = Geod(ellps="WGS84")
tf = Transformer.from_crs(4326, CRS, always_xy=True)
wrap = lambda lon: (np.asarray(lon) - LON0 + 180) % 360 - 180 + LON0

# ---------------------------------------------------------------- read
db = sqlite3.connect(f"file:{WORK / 'cliwoc21.gpkg'}?mode=ro", uri=True)
COLS = "ID,ShipName,Nationality,YR,MO,DY,latitude,longitude,Name1,Company,VoyageFrom,VoyageTo,ShipType"
total = db.execute("select count(*) from CLIWOC21").fetchone()[0]
rows = db.execute(f"select {COLS} from CLIWOC21").fetchall()
drop, groups, days = Counter(), defaultdict(list), {}
ships = defaultdict(set)        # (nation, year) -> ship names, from every entry with a position
for r in rows:
    if r[2] not in NATIONS: drop["other_flag"] += 1; continue
    if not START <= r[3] <= END: drop["before_1750"] += 1; continue
    if r[6] is None or r[7] is None: drop["no_position"] += 1; continue
    try: day = (dt.date(r[3], r[4], r[5]) - dt.date(START, 1, 1)).days
    except (ValueError, TypeError): drop["bad_date"] += 1; continue
    groups[r[0], r[1], r[2]].append((day, r[7], r[6], r))

# ---------------------------------------------------------------- land
land = gpd.read_file(LAND)
near = land.to_crs("+proj=eqearth +datum=WGS84")
L = unary_union(land.geometry.make_valid().tolist())
shapely.prepare(L)


def dist(a, b):
    return geod.inv(a[1], a[2], b[1], b[2])[2] / 1000


def ok(a, b):
    return dist(a, b) <= MAX_KM_DAY * max(1, b[0] - a[0]) + 60


def inland(p):
    if not L.contains(shapely.Point(p[1], p[2])): return False
    d = shapely.shortest_line(shapely.Point(p[1], p[2]), L.boundary)
    c = np.array(d.coords)
    return geod.inv(*c[0], *c[1])[2] / 1000 > INLAND_KM


def over_land(a, b):
    """km of the straight line that would cross land (only checked across silent days)"""
    if abs(a[1] - b[1]) > 180: return 0
    g = shapely.LineString([(a[1], a[2]), (b[1], b[2])]).intersection(L)
    return 0 if g.is_empty else geod.geometry_length(g) / 1000


def despike(p):
    """drop positions that jump away from the track and back again"""
    while True:
        bad = set()
        for i in range(len(p)):
            before, after = i > 0 and not ok(p[i - 1], p[i]), i < len(p) - 1 and not ok(p[i], p[i + 1])
            if before and after and ok(p[i - 1], p[i + 1]) and i - 1 not in bad: bad.add(i)
            elif len(p) > 3 and ((i == 0 and after and ok(p[1], p[2])) or (i == len(p) - 1 and before and ok(p[-3], p[-2]))): bad.add(i)
        if not bad: return p
        drop["impossible_jump"] += len(bad)
        p = [v for i, v in enumerate(p) if i not in bad]


# ---------------------------------------------------------------- words
OWNERS = {"RN": "Royal Navy", "EIC": "East India Company", "VOC": "Dutch East India Company", "WIC": "Dutch West India Company",
          "MCC": "Middelburgsche Commercie Compagnie", "HUDSON BAY COMPANY": "Hudson's Bay Company"}
SMALL = {"of", "de", "la", "van", "en", "the", "and", "to", "der", "den", "le", "du", "des", "y", "del", "nr", "op", "et"}


def nice(s):
    s = re.sub(r"\s+", " ", (s or "").strip())
    if not s or s in ("UNKNOWN", "?", "-"): return ""
    w = [x if x in SMALL and i else re.sub(r"(^|[-(.'])(\w)", lambda m: m[1] + m[2].upper(), x) for i, x in enumerate(s.lower().split(" "))]
    return re.sub(r"'S\b", "'s", " ".join(w))


def ship(s): return "Name not recorded" if re.match(r"(DESCONOCID|UNKNOWN|ONBEKEND|INCONNU)", s or "UNKNOWN") else nice(s)


# ---------------------------------------------------------------- tracks
tracks = []
for (i, name, nation), p in groups.items():
    p.sort(key=lambda v: v[0])
    k = [v for v in p if not inland(v)]; drop["inland"] += len(p) - len(k)
    k = despike(k)
    cur = []
    for v in k + [None]:
        if cur and (v is None or v[0] - cur[-1][0] > MAX_GAP or not ok(cur[-1], v) or v[3][10:12] != cur[-1][3][10:12] and v[0] - cur[-1][0] > 3
                    or (v[0] - cur[-1][0] > 1 and over_land(cur[-1], v) > 120)):
            if len(cur) > 1: tracks.append((nation, name, cur))
            else: drop["single_point"] += 1
            cur = []
        if v is not None: cur.append(v)

meta, meta_at, lines = [], {}, []
strings, s_at = [""], {"": 0}
def sid(s):
    if s not in s_at: s_at[s] = len(strings); strings.append(s)
    return s_at[s]
logged = 0
for nation, name, p in tracks:
    # one entry per stretch with the same captain and route; a track keeps the first
    parts, a = [], 0
    for j in range(1, len(p) + 1):
        if j == len(p) or (p[j][3][8], p[j][3][10], p[j][3][11]) != (p[a][3][8], p[a][3][10], p[a][3][11]): parts.append((a, j)); a = j
    for a, b in parts:
        r = p[a][3]
        key = (NATIONS.index(nation), sid(ship(name)), sid(nice(r[8])), sid(OWNERS.get(r[9], "")), sid(nice(r[10])), sid(nice(r[11])))
        if key not in meta_at: meta_at[key] = len(meta); meta.append(key)
        seg = p[max(0, a - 1):b] if a else p[a:b]   # overlap by one so the line stays joined
        logged += b - a
        for v in p[a:b]: ships[nation, v[3][3]].add(name)
        # cut where the line crosses the edge of the map
        lon = wrap([v[1] for v in seg]); cut = [0]
        out, piece = [], [(lon[0], seg[0][2], seg[0][0])]
        for j in range(1, len(seg)):
            if abs(lon[j] - lon[j - 1]) > 180:
                e = LON0 + 180 if lon[j - 1] > LON0 else LON0 - 180
                l2 = lon[j] + (360 if e > LON0 else -360); u = (e - lon[j - 1]) / ((l2 - lon[j - 1]) or 1)
                la, da = seg[j - 1][2] + u * (seg[j][2] - seg[j - 1][2]), seg[j - 1][0] + u * (seg[j][0] - seg[j - 1][0])
                eps = 1e-6; piece.append((e - np.sign(e - LON0) * eps, la, da)); out.append(piece)
                piece = [(-(e - LON0) + LON0 + np.sign(e - LON0) * eps, la, da)]
            piece.append((lon[j], seg[j][2], seg[j][0]))
        out.append(piece)
        for q in out:
            if len(q) > 1: lines.append((meta_at[key], q))

lines.sort(key=lambda l: (meta[l[0]][0], l[1][0][2]))
cnt = np.array([len(q) for _, q in lines]); vid = np.array([m for m, _ in lines])
V = np.array([v for _, q in lines for v in q]); x, y = tf.transform(V[:, 0], V[:, 1])
qx, qy, qt = np.round((x - X0) / Q).astype(int), np.round((y - Y0) / Q).astype(int), np.round(V[:, 2]).astype(int)
for a in (cnt, vid, qx, qy, qt): assert a.min() >= 0 and a.max() < 65536, (a.min(), a.max())


def d16(a):   # differences, split into low and high bytes: squeezes much better
    d = np.diff(a, prepend=0) % 65536
    return (d & 255).astype(np.uint8).tobytes() + (d >> 8).astype(np.uint8).tobytes()


OUT.mkdir(parents=True, exist_ok=True)
with open(OUT / "tracks.bin", "wb") as f:
    f.write(gzip.compress(b"".join(d16(a) for a in (cnt, vid, qx, qy, qt)), 9, mtime=0))
(OUT / "voyages.json").write_text(json.dumps({"s": strings, "v": [v for m in meta for v in m]}, ensure_ascii=False, separators=(",", ":")))

# ---------------------------------------------------------------- base map
cutline = shapely.box(LON0 - 180 + 1e-4, -90, LON0 + 180 - 1e-4, 90)
G = unary_union([shapely.affinity.translate(L, d).intersection(cutline) for d in (-360, 0, 360)])
polys = []
for g in shapely.get_parts(G):
    if g.geom_type != "Polygon": continue
    g = shapely.transform(g.segmentize(1), lambda c: np.c_[tf.transform(c[:, 0], c[:, 1])])
    if g.area < 6e7: continue
    g = shapely.simplify(g, 2500)
    for r in ([g.exterior, *g.interiors] if g.geom_type == "Polygon" else []):
        c = np.round(np.array(r.coords) / 1000).astype(int)
        if len(c) > 3: polys.append(c.ravel().tolist())
edge = [(LON0 - 180 + 1e-6, a) for a in np.linspace(-90, 90, 91)] + [(LON0 + 180 - 1e-6, a) for a in np.linspace(90, -90, 91)]
km = lambda lon, lat: [round(v / 1000) for v in tf.transform(float(wrap(lon)), lat)]
PLACES = [  # name, lon, lat, side of the dot the label prefers; most important first
    ("London", -.1, 51.5, "r"), ("Cape Town", 18.4, -33.9, "r"), ("Batavia", 106.8, -6.1, "b"), ("Havana", -82.4, 23.1, "l"), ("Montevideo", -56.2, -34.9, "l"),
    ("Amsterdam", 4.9, 52.4, "r"), ("La Coruña", -8.4, 43.4, "r"), ("Halifax", -63.6, 44.6, "l"), ("Bombay", 72.8, 18.9, "r"), ("St Helena", -5.7, -15.9, "r"),
    ("Paramaribo", -55.2, 5.8, "l"), ("Elmina", -1.35, 5.08, "r"), ("Canton", 113.3, 23.1, "r"), ("New York", -74, 40.7, "l"), ("Cádiz", -6.3, 36.5, "r"),
    ("Brest", -4.5, 48.4, "r"), ("Madras", 80.3, 13.1, "l"), ("Curaçao", -68.9, 12.1, "l"), ("Barbados", -59.6, 13.1, "r"), ("Manila", 121, 14.6, "r"),
    ("Rio de Janeiro", -43.2, -22.9, "l"), ("Tahiti", -149.4, -17.6, "r"), ("Botany Bay", 151.2, -34, "l"), ("Lima", -77.1, -12.05, "r"), ("Madeira", -16.9, 32.7, "l"),
    ("Middelburg", 3.6, 51.5, "r"), ("Plymouth", -4.1, 50.4, "l"), ("Calcutta", 88.4, 22.6, "r"), ("Kingston", -76.8, 18, "b"), ("Port Louis", 57.5, -20.2, "r"),
    ("York Factory", -92.3, 57, "l"), ("Gibraltar", -5.35, 36.1, "b"), ("Nagasaki", 129.9, 32.7, "r"), ("Surabaya", 112.7, -7.2, "r"), ("Tenerife", -16.5, 28.3, "r"),
    ("Cape Horn", -67.3, -56, "l"), ("Vanikoro", 166.9, -11.7, "r")]
(OUT / "base.json").write_text(json.dumps({"land": polys, "edge": [v for p in edge for v in km(*p)],
    "places": [[n, *km(a, b), s] for n, a, b, s in PLACES]}, ensure_ascii=False, separators=(",", ":")))

# ---------------------------------------------------------------- numbers for the page
years = {str(y): [len(ships[n, y]) for n in NATIONS] for y in range(START, END + 1)}
ent = Counter((n, v[3][3]) for n, _, p in tracks for v in p)
stats = {"source_entries": total, "plotted": logged, "dropped": dict(drop), "nations": NATIONS,
         "ships": [len({s for (n2, _), g in ships.items() if n2 == n for s in g}) for n in NATIONS],
         "tracks": len(tracks), "years": years, "entries": {str(y): [ent[n, y] for n in NATIONS] for y in range(START, END + 1)},
         "map": {"lines": len(cnt), "verts": len(qx), "x0": X0, "y0": Y0, "q": Q, "lon0": LON0}}
(OUT / "stats.json").write_text(json.dumps(stats, separators=(",", ":")))
assert logged + sum(drop.values()) == total, (logged, sum(drop.values()), total)
print(json.dumps({k: v for k, v in stats.items() if k not in ("years", "entries")}, indent=1), len(polys), "land shapes")
for f in ("tracks.bin", "voyages.json", "base.json", "stats.json"): print(f, (OUT / f).stat().st_size // 1024, "KB")
