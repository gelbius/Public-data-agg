"""Rebuild the calculated tables in data/water/ (volumes.csv is the USGS table, typed in from the source page).

  python3 tools/worlds-water/data_tables.py                          drops.csv (standard library only)
  python3 tools/worlds-water/data_tables.py <work folder>            also the seasonal and sea-level tables
The work folder holds grace/m.h5 (NASA Goddard mascons, RL06 v2.0) and tex/hyps.npy (from hypsometry.py)."""
import csv, math, sys, pathlib
OUT = pathlib.Path(__file__).resolve().parents[2] / 'data' / 'water'
ALL, KM = 1_386_000_000, 1.609344
wide = lambda v: (6 * v / math.pi) ** (1 / 3) / KM          # diameter in miles of a ball holding v cubic km
rain = lambda v: v / 510_072_000 * 1e6                       # millimeters if spread over the whole Earth


def write(name, head, rows):
    with open(OUT / name, 'w', newline='') as f:
        w = csv.writer(f, lineterminator='\n'); w.writerow(head); w.writerows(rows)
    print(name, len(rows), 'rows')


vol = [(r['reservoir'], int(r['volume_km3'])) for r in csv.DictReader(open(OUT / 'volumes.csv'))]
v = dict(vol)
film = [('All water', ALL, 'yes'), ('Liquid fresh water', 10_633_450, 'yes'), ('Fresh lakes and rivers', 93_113, 'yes'), ('Atmosphere', v['Atmosphere'], 'yes'),
        ('All lakes (fresh and saline) and rivers', v['Lakes'] + v['Rivers'], 'no')]
plain = lambda a: f'{a:.0f}' if a >= 100 else f'{a:.1f}'
rows = [(n, x, f'{wide(x):.1f}', plain(rain(x)), plain(ALL / x), used) for n, x, used in film + [(n, x, 'no') for n, x in vol if n != 'Atmosphere']]
write('drops.csv', ['drop', 'volume_km3', 'diameter_miles', 'depth_mm_over_whole_earth', 'one_part_in', 'in_film'], rows)

if len(sys.argv) > 1:
    import h5py, numpy as np
    work = pathlib.Path(sys.argv[1]); f = h5py.File(work / 'grace/m.h5'); g = lambda k: np.array(f[k]).squeeze()
    area, loc, lat, lon = g('mascon/area_km2'), g('mascon/location'), g('mascon/lat_center'), g('mascon/lon_center') % 360
    x, tt = g('solution/cmwe'), g('time/yyyy_doy_yrplot_middle'); t = tt[2]
    land = loc == 80
    box = lambda s, n, w, e: land & (lat > s) & (lat < n) & (((lon - w) % 360) < ((e - w) % 360))
    regions = {'land': land, 'northern_land': land & (lat > 0), 'southern_land': land & (lat < 0), 'amazon': box(-18, 5, -79, -50), 'north_of_45n': land & (lat > 45),
               'south_southeast_asia': box(5, 30, 68, 110), 'southern_africa': box(-20, 0, 10, 40), 'sahel_west_africa': box(4, 16, -17, 40), 'ocean': loc == 90}
    total = {k: (x[m] * area[m, None]).sum(0) * 1e-5 for k, m in regions.items()}          # cm x km2 -> km3
    write('storage_monthly.csv', ['year', 'day_of_year', 'decimal_year'] + [k + '_km3' for k in regions],
          [(int(tt[0, i]), int(tt[1, i]), f'{t[i]:.3f}') + tuple(round(float(total[k][i])) for k in regions) for i in range(len(t))])
    w = 2 * np.pi
    fit = lambda a: np.c_[np.ones_like(a), a - t.mean(), (a - t.mean()) ** 2, np.cos(w * a), np.sin(w * a), np.cos(2 * w * a), np.sin(2 * w * a)]
    import datetime
    day = lambda i: (datetime.date(2015, 1, 1) + datetime.timedelta(int(i))).strftime('%b %-d')
    out = []
    for k, y in total.items():
        b = np.linalg.lstsq(fit(t), y, rcond=None)[0]; c = fit(2015 + np.arange(365) / 365)[:, 3:] @ b[3:]
        out.append((k, round(float(np.ptp(c))), day(c.argmax()), day(c.argmin())))
    write('seasonal_swing.csv', ['region', 'low_to_high_km3', 'wettest', 'driest'], out)
    h = np.load(work / 'tex/hyps.npy')
    write('ocean_left_by_depth.csv', ['sea_level_m', 'share_of_ocean_volume_left'], [(int(a), f'{b:.5f}') for a, b in h.T])
