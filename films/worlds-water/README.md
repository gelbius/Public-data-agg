# The World's Water: a short film

A 54-second vertical film that drains the Earth and rolls all its water into drops, to show how little of it is fresh. Inspired by the USGS "World's Water" graphic. **Status:** finished film with sound: `worlds-water-720p.mp4` (720x1280, 24 frames a second). Not linked from the site yet. The numbers behind it, with more to build on, are in [`data/water/`](../../data/water/).

| Scene | What it shows | Seconds |
|---|---|---|
| 1 | Blue Earth | 4 |
| 2 | The oceans drain into one drop | 10 |
| 3 | All of Earth's water: 860 miles wide, over US state borders (Texas highlighted) | 6 |
| 4 | Liquid fresh water: about 170 miles, 99% underground, sitting on Missouri | 7 |
| 5 | Every freshwater lake and river: about 35 miles, beside New York City (36 miles end to end) | 7 |
| 6 | All the water in the sky: about 18 miles, about an inch of rain if it all fell at once | 5 |
| 7 | One pull-back with two stops, all drops in a row: first the 170-mile drop comes into view, then the 860-mile drop, so all four are side by side. Then out to the whole Earth as the sea returns. About 1 drop in every 15,000 is in a freshwater lake or river | 17 |

A headline, "Earth's water as drops, to scale", stays on screen throughout. A seasonal scene was cut: water on land swings by about 6,800 km³ a year, only 0.06% of liquid fresh water, too small to see. *Calculated from NASA satellite gravity data.*

## What is real and what is artistic
- **To scale:** every drop, sized from USGS volumes: 1,386,000,000 km³ (all water), 10,633,450 (liquid fresh), 93,113 (fresh water in lakes and rivers; salt lakes would make it 43 miles wide), 12,900 (water in the air, which USGS gives as an estimate). The big drop contains the smaller ones.
- **To scale:** state borders and New York City's footprint. The city is 1,082,845 real buildings averaged into 66,726 blocks, each 90 m across.
- **Real data:** land and seafloor height, land color, lake outlines, and clouds from July 15, 2026 (gaps filled from the days either side). While the sea drains, the drop grows by the share of ocean volume removed.
- **Side by side:** in the row of four, every drop is placed the same distance from the camera, so perspective does not flatter any of them. Width ratios measured on screen are within 1% of the true ones.
- **Calculated:** "5x as wide" is 170 / 35 = 4.9 and 860 / 170 = 5.1. "114x the water" is 10,633,450 / 93,113, and "130x" is 1,386,000,000 / 10,633,450. 1 in 15,000 is 1,386,000,000 / 93,113. An inch of rain is 12,900 km³ spread over the whole Earth (25 mm). New York's 36 miles is the longest straight line between two points on the official borough boundaries.
- **Artistic:** the draining and droplets, the drops' positions, the way they shrink away as the sea returns (the big one by exactly the share of ocean refilled), a single rock color for land under ice, and relief exaggerated 11x (8x in the close-ups and the last scene, buildings included). In the last scene the dot is brightened, not enlarged, and a small patch of cloud over it is cleared.

## Rebuild
Needs Blender 5.3, Python with numpy, scipy, pillow, h5py and pyshp, and the Inter font. Scripts are in `tools/worlds-water/`; run them from a work folder with the downloads in `tex/` (file names are at the top of each script's reads).

1. `texprep.py`, `patch.py`, `clouds.py`, `hypsometry.py`: dry-Earth textures, close-up ground, clouds, ocean volume by depth. `city.py ground`, `city.py blocks`, `city.py states`: New York's ground and buildings, US state outlines (downloads in `ny/`)
2. `still.py`: Blender renders, stills or moving shots. Set `LINES=Texas` (scene 3) `LINES=Missouri` (scene 4) or `LINES="New York"` (scene 7, no state highlighted) to render the state borders as a separate see-through layer
3. `sound.py` (helper: `aud.py`): mixes the score and effects to the picture. The finished mix is `soundtrack.m4a`
4. `comp.py`: titles on the stills. `storyboard.py`: all of them on one sheet. `film.py out.mp4 soundtrack.wav`: titles, dissolves, sound and video

## Sources
- Water volumes and drop sizes: [USGS Water Science School](https://www.usgs.gov/water-science-school/science/how-much-water-there-earth) and its [sphere graphic page](https://www.usgs.gov/media/files/all-water-earth-a-sphere-placed-over-a-dry-globe)
- Water in the air: [USGS, The Atmosphere and the Water Cycle](https://www.usgs.gov/water-science-school/science/atmosphere-and-water-cycle)
- Buildings and borough boundaries: [NYC Open Data building footprints](https://data.cityofnewyork.us/d/5zhs-2jue) and [borough boundaries](https://data.cityofnewyork.us/d/gthc-hcne), downloaded December 30, 2026
- Land height around New York: [USGS 3D Elevation Program](https://www.usgs.gov/3d-elevation-program)
- Land and seafloor height: [NOAA ETOPO 2022](https://www.ncei.noaa.gov/products/etopo-global-relief-model)
- Land color: NASA Blue Marble Next Generation, July 2004
- Clouds: VIIRS (NOAA-20) and MODIS (Terra) imagery from [NASA GIBS](https://www.earthdata.nasa.gov/engage/open-data-services-software/earthdata-developer-portal/gibs-api)
- Lakes and state borders: [Natural Earth](https://www.naturalearthdata.com/)
- Seasonal swing: [NASA Goddard GRACE and GRACE-FO mascons](https://earth.gsfc.nasa.gov/geo/data/grace-mascons)
- Sound: score and water effects generated with ElevenLabs, then timed and tuned in code

The USGS graphic itself is not reused; its globe is credited © Jack Cook, Woods Hole Oceanographic Institution.
