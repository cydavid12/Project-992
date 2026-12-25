# Laser scan of Miami
`points.py` reads the NOAA topobathymetric lidar of 2019 (US public domain; credit "NOAA, USGS 3DEP") piece by piece from the public USGS store into `cache/lidar`.
Covered, checked by sampling (points per square metre): Ocean Drive 24, Brickell 17, Brickell Avenue Bridge 49, MacArthur Causeway 39, Venetian Causeway 22, Key Biscayne 11, sea floor included. NOT covered: Julia Tuttle Causeway, Wynwood, I-95 west of downtown, Coral Gables, Surfside; for these use the county scan of 2023, LAZ files in https://rockyweb.usgs.gov/vdelivery/Datasets/Staged/Elevation/LPC/Projects/FL_MiamiDade_D23/ (below).
`county.py` reads that county scan: USGS 3DEP FL_MiamiDade_D23, flown 2024, about 17 points per square metre, only the sheets the set path touches (3 at the edge left out), into 256 m tiles in `cache/lidar/miami`; the raw sheets are deleted.
Alignment (`align.py`): both scans agree with each other within 0.2 m; against the map's footprints the houses lie 0 to 0.5 m east and 0.1 to 1.0 m south (1.0 m in the far north), ground on the roads 0.1 m below the city's terrain (0.4 m at the MacArthur islands). Nothing is corrected.

| Program | Result |
|---|---|
| `decks.py --ramps`, `--ramps --more`, then without | `Runtime/worldgen/districts/miami_measured.json`: height along every bridge, clear width, railing, pier spacing where pulses slipped under the deck, raised approaches, barriers of the MacArthur Causeway |
| `roofs.py` | `roofs_miami.json.gz` (roof, parapet, slope, up to five volumes, large plant; houses within 300 m of the set path) and `heights_miami.json` for the houses that rt/facades builds |
| `prove.py <old state.pkl>`, `sight.py` | errors before and after, bridge profiles, skyline, water seen from the chase camera |

Not in the scans: the Julia Tuttle bridges over open water (only the first 112 m of the west one), the deck widths are recorded but not used by the city factory, piers hidden under wide decks, everything built after July 2024 ("gone" in roofs: a building site or open ground where the map has a house).
