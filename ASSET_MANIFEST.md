# Where the assets come from
Full table, one row per asset with source, author, licence and change: `Runtime/ASSETS.csv`. Shown to users: `Runtime/app/CREDITS.txt`. Check: `python3 Runtime/tech/check_assets.py`.

| Kind | What | Status |
|---|---|---|
| GTA VI files | none | No official free asset found (26 December 2026). Leaked and ripped files are not used |
| Forza files | none | The same |
| Porsche 911 GT3 RS (992) | own model, built by code in this project | original work, not from Forza |
| Forza weather | none | own weather system of this project |
| Streets, house outlines, heights | real Miami map data and laser scans | converted, open licences |
| Road, plaster, bark, leaf and ground textures | free scans (Poly Haven, ambientCG and others) | converted, CC0 or CC BY |
| Street things and rocks | free 3D scans | converted, CC0 or CC BY |
| Murals | 34 pictures from Grok's image tool | generated; that tool's terms were not opened |
| Houses, traffic, signs, people's clothes and props, sounds | made by this project's code | original work |

Read from the asset table; whether every item shows up correctly in the finished app is checked on the Mac, see `PROGRESS.md`.
