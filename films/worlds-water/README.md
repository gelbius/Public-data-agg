# The World's Water: a short film

A 40-second vertical film that drains the Earth and rolls all its water into drops, to show how little of it is fresh. Inspired by the USGS "World's Water" graphic. **Status:** finished film with sound: `worlds-water-720p.mp4` (720x1280, 24 frames a second). Not linked from the site yet.

| Scene | What it shows | Seconds |
|---|---|---|
| 1 | Blue Earth | 4 |
| 2 | The oceans drain into one drop | 10 |
| 3 | All of Earth's water: 860 miles wide | 6 |
| 4 | Liquid fresh water: about 170 miles, 99% underground | 7 |
| 5 | Every lake and river: about 35 miles | 7 |
| 6 | One pull-back from the 35-mile drop to the whole Earth as the sea returns. About 1 drop in every 15,000 is in a lake or river | 7 |

A seasonal scene was cut (so the last scene is number 7 in the code): water on land swings by about 6,800 km³ a year, only 0.06% of liquid fresh water, too small to see. *Calculated from NASA satellite gravity data.*

## What is real and what is artistic
- **To scale:** every drop, sized from USGS volumes: 1,386,000,000 km³ (all water), 10,633,450 (liquid fresh), 93,113 (lakes and rivers). The big drop contains the smaller ones.
- **Real data:** land and seafloor height, land color, lake outlines, and clouds from July 15, 2026 (gaps filled from the days either side). While the sea drains, the drop grows by the share of ocean volume removed.
- **Calculated:** 1 in 15,000 is 1,386,000,000 / 93,113.
- **Artistic:** the draining and droplets, the drops' positions, a single rock color for land under ice, and relief exaggerated 11x (8x in the close-ups and the last scene). In the last scene the dot is brightened, not enlarged, and a small patch of cloud over it is cleared.

## Rebuild
Needs Blender 5.3, Python with numpy, scipy, pillow, h5py and pyshp, and the Inter font. Scripts are in `tools/worlds-water/`; run them from a work folder with the downloads in `tex/` (file names are at the top of each script's reads).

1. `texprep.py`, `patch.py`, `clouds.py`, `hypsometry.py`: dry-Earth textures, close-up ground, clouds, ocean volume by depth
2. `still.py`: Blender renders, stills or moving shots
3. `sound.py` (helper: `aud.py`): mixes the score and effects to the picture. The finished mix is `soundtrack.m4a`
4. `comp.py`: titles on the stills. `film.py out.mp4 soundtrack.wav`: titles, dissolves, sound and video

## Sources
- Water volumes and drop sizes: [USGS Water Science School](https://www.usgs.gov/water-science-school/science/how-much-water-there-earth)
- Land and seafloor height: [NOAA ETOPO 2022](https://www.ncei.noaa.gov/products/etopo-global-relief-model)
- Land color: NASA Blue Marble Next Generation, July 2004
- Clouds: VIIRS (NOAA-20) and MODIS (Terra) imagery from [NASA GIBS](https://www.earthdata.nasa.gov/engage/open-data-services-software/earthdata-developer-portal/gibs-api)
- Lakes: [Natural Earth](https://www.naturalearthdata.com/)
- Seasonal swing: [NASA Goddard GRACE and GRACE-FO mascons](https://earth.gsfc.nasa.gov/geo/data/grace-mascons)
- Sound: score and water effects generated with ElevenLabs, then timed and tuned in code

The USGS graphic itself is not reused; its globe is credited © Jack Cook, Woods Hole Oceanographic Institution.
