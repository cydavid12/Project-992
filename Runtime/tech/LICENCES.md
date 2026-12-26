# Licences
`python3 Runtime/tech/check_assets.py` passes (0 faults, 25 December 2026; it had 18). `--write` makes `Runtime/app/CREDITS.txt` again, `--online` opens the model pages. `validate.py` and `package_mac.sh` stop on a fault. Proof of the check itself: `python3 Runtime/tech/test_assets.py`. File reads only: 0 texture reads, passes and triangles.

## The rules
- One table, one header: `Runtime/ASSETS.csv`. Programs write rows only with `assets.put(track, rows)` (`Runtime/tech/assets.py`). A row is known by name and track. After any change: `check_assets.py --write`.
- **After a merge conflict in the table or in CREDITS.txt**: take one whole side, add the missing rows, run `--write`. Never keep two headers.
- New picture, model or font in `Runtime` that git keeps: a row first, or the package stops. A row may speak for a folder: "34 pictures (Runtime/facades/mural_src)"; the number has to be right.
- Free map licences only with their notice: Copernicus DEM (two sentences), Sentinel ("Contains modified Copernicus Sentinel data [Year]"), swisstopo ("©swisstopo"), Japan PDL.
- Real hotel, sponsor and brand names are refused in path labels and in the sign word lists named in `SIGNS`.

## What became of the 18
| Fault | Now |
|---|---|
| 10 scans carrying product names (8 faults) | on licence hold in `review.tsv`: out of catalogue, table, build and credits; the picks stay. No part placed any of them. Scooters: `Runtime/vehicle` has unbranded ones |
| six tables, 18 shifted aerial rows, repeated names (4) | one table, 794 rows became 440; no source was lost |
| Copernicus notice, font authors (2) | whole notice; one row per font with its designer and copyright line from the font's own file |
| no rows for murals and skyline (2) | rows added. Origin of the 34 paintings: drawn for this project with the image tool of the Grok helper (`Shared/STATE.md`, 19:21 UTC). All 34 and their lower corners at full size looked at: no signature, logo, lettering or known character |
| Fontainebleau in two path files (2) | neutral labels, also for Carlyle, Kaseya, Biltmore, One Thousand Museum, CocoWalk, Burj Al Arab, Atlantis, Grimsel Hospiz |

Found besides: three more scans with other people's street art or posters (held); shop sign "ROYAL PALM" and magazine "TIDES" are real hotels of Miami Beach (renamed); no rows for Open-Meteo weather (CC BY 4.0, so a credit is due), star catalogue, Terrain Tiles, NOAA sea floor, DejaVu letters and the land data of other places (added); `nature/refs.py` let CC BY-SA pass (fixed, look-only pictures).

## Still open, honestly
- The Bright Star Catalogue's page names no licence. Only facts are used (positions, brightness), with credit. The owner accepted the New York data (no named licence) on 25 December 2026.
- Who owns pictures of an image tool is not settled everywhere; private use is not affected as far as known. The tool's terms were not opened here.
- Not opened again here (hosts closed): Sketchfab, Poly Haven, Copernicus, Open-Meteo and NOAA pages. The earlier `--online` run matched all 223 models. The Open-Meteo, ERA5 and EOX lines rest on what our own fetch files state.
- The links in the credits of CC BY models hold the makers' own titles; that is asked for by the licence.
- The name lists know what was written into them; they cannot see a name painted inside a scan. The built city was not here.
- CC BY-SA photographs in `Runtime/reference/sequences.csv`, `light/test/sheet.py`, `recon/refs_fetch.py`, `streets/REPORT.md` are for looking only. Never bake them.
- `World/geo_sources.json` records real hotel names as map facts: never letter them.
