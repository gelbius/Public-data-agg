# Earth's water: the numbers behind the film

Research behind [The World's Water](../../films/worlds-water/), kept as plain tables so later work can start from here. Last checked December 31, 2026.

## In short
- All of Earth's water would make one ball **860 miles** wide. Liquid fresh water: **170 miles**. Fresh lakes and rivers: **35 miles**. Water in the air: **18 miles**.
- About **1 drop in every 15,000** is in a freshwater lake or river. Count salt lakes too (the Caspian Sea, for example) and it is 1 in 7,800, a 43-mile ball.
- **99%** of liquid fresh water is underground.
- All the water in the air would fall as about **an inch** of rain (25 mm).
- Water stored on land rises and falls by about **6,800 km³** a year, highest in early April and lowest in early October. That is only 0.06% of liquid fresh water, but 7% of what fresh lakes and rivers hold.

## Tables
| File | What it holds | Fact or calculation |
|---|---|---|
| `volumes.csv` | Every water store on Earth: volume and share | Copied from USGS |
| `drops.csv` | Each store as a ball (width in miles), as a depth over the whole Earth, and as "1 part in N" | Calculated from `volumes.csv` and the USGS ball volumes |
| `storage_monthly.csv` | Water on land and in the ocean, 261 roughly monthly readings from April 2002 to September 2026, with seven regions | Added up from NASA satellite gravity data |
| `seasonal_swing.csv` | Typical low-to-high swing over a year, with the wettest and driest day | Calculated: a yearly cycle fitted to `storage_monthly.csv` |
| `ocean_left_by_depth.csv` | Share of the ocean left if sea level fell to each depth. At 4,000 m down, 12% is left | Calculated from NOAA seafloor heights |

Other measurements used in the film, both calculated from official boundaries: New York City is 36.1 miles end to end, and Texas is about 806 miles at its longest.

## Read this before using the numbers
- **"Lakes and rivers" means fresh water only.** The USGS ball of 93,113 km³ matches fresh lakes (91,000) plus rivers (2,120). Say "freshwater" when quoting it.
- **The volumes are estimates.** USGS calls the table "one estimate", from a 1993 book chapter. Totals differ slightly between USGS pages (the water in the air page gives 1,385 million km³ in its text and 1,386 million in its table).
- **The USGS table counts the same water more than once by design.** `part_of` shows which rows belong to a bigger one, so don't add every row together.
- **Satellite readings are changes, not totals.** They are km³ above or below the dataset's own baseline. "Land" leaves out Greenland, Antarctica and the Gulf of Alaska glaciers. There is a gap of about a year in 2017-18 between the two satellite missions.
- **Regions are simple latitude and longitude boxes,** not river basins. Regions overlap, and their peaks fall in different months, so their swings don't add up to the land total.
- No error ranges have been worked out for the satellite totals yet. The NASA file includes what is needed.

## Ideas to build on
- [ ] Long-run change in water on land since 2002, by region, with error ranges
- [ ] Ice as a drop: glaciers and ice caps make a ball 223 miles wide, larger than all liquid fresh water
- [ ] A drop for what people use each year (needs a source for water withdrawals)
- [ ] Lakes one by one: the Great Lakes, Lake Baikal and the Caspian Sea side by side
- [ ] Real river basins in place of the boxes

## Sources
- Volumes: [USGS, How Much Water is There on Earth?](https://www.usgs.gov/water-science-school/science/how-much-water-there-earth), citing Igor Shiklomanov's chapter in *Water in Crisis* (Peter H. Gleick, editor, 1993)
- Ball sizes: [USGS, all water on Earth as a sphere](https://www.usgs.gov/media/files/all-water-earth-a-sphere-placed-over-a-dry-globe)
- Water in the air: [USGS, The Atmosphere and the Water Cycle](https://www.usgs.gov/water-science-school/science/atmosphere-and-water-cycle)
- Satellite gravity: [NASA Goddard mascons](https://earth.gsfc.nasa.gov/geo/data/grace-mascons), release RL06 v2.0, file `GSFC.glb_.200204_202609_RL06v2.0_OBP-ICE6GD.h5`, downloaded December 30, 2026
- Seafloor height: [NOAA ETOPO 2022](https://www.ncei.noaa.gov/products/etopo-global-relief-model)

## Rebuild
`python3 tools/worlds-water/data_tables.py` redraws `drops.csv` with plain Python. Add a work folder holding the NASA and NOAA files to rebuild the rest (needs numpy and h5py; details at the top of the script).
