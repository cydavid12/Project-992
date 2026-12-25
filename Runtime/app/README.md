# Project 992 user guide

## What it is
Project 992 is a real-time wallpaper for macOS. It draws a moving 3D scene behind your desktop icons. There is no Dock icon. Everything is in the menu bar under the small car icon. Quit gives you your own desktop picture back.

## What you need
An Apple silicon Mac with macOS 13 or later. The size depends on the places included; the first full Miami build is about 2.5 GB unpacked.

## Install and start
1. Move "Project 992" to the Applications folder.
2. Open it. macOS refuses the first time because the app is not registered with Apple.
3. Open System Settings > Privacy & Security, scroll down, choose "Open Anyway" next to Project 992, then open the app again.
The first start can take a minute while the Mac prepares the graphics. Your own desktop picture stays visible until it is ready.

## The menu, line by line

- "Project 992" (title, cannot be picked)
- separator
- Location: "Automatic (by the clock)", separator, one place per line, "Road trip (all built places in turn)"
- Graphics: "Automatic", "Battery Saver", "Balanced", "High", "Ultra"
- Journal (only when a collection exists)
- "Sound"
- "Show on all displays"
- "Pause on battery"
- "Start at login"
- separator
- "Pause"
- "Run benchmark (3 minutes)"
- "Quit Project 992"

## Where files and settings are
Scenes: one folder each in ~/Library/Application Support/Project 992/worlds
Settings: ~/Library/Application Support/Project 992/settings.cfg

## Remove it completely
Turn off "Start at login", quit, then delete the app and the folder ~/Library/Application Support/Project 992.

## If something goes wrong
- macOS will not open the app: use "Open Anyway" in System Settings > Privacy & Security.
- Menu says "desktop helper missing": the app runs as an ordinary window, not wallpaper.
- Start at login does not work: allow it in System Settings.
- It has never run on a Mac. Expect faults and report them.

## Credits
Map data:
- OpenStreetMap extract - ODbL 1.0 - © OpenStreetMap contributors
- Overture buildings - ODbL 1.0 - Overture Maps Foundation and sources
- USGS 1 m terrain - US public domain - U.S. Geological Survey
- Copernicus GLO-30 - Copernicus DEM licence - DLR, Airbus, ESA
- Sign lettering fonts - SIL OFL / Apache 2.0 - Google Fonts

Textures (CC0-1.0, Poly Haven):
asphalt_04, clay_roof_tiles_02, coast_sand_01, concrete_floor_worn_001, concrete_wall_008, leafy_grass, painted_plaster_wall, palm_tree_bark, rectangular_paving, sparse_grass, tarred_gravel, white_plaster_02

3-D scans (CC-BY-4.0): street barrier scan (SPLEEN VISION), Jerley concrete barrier (hgasco) - Sketchfab
3-D scans (CC0-1.0): concrete road barriers (Amal Kumar) - Poly Haven
Generated plants: Project 992 (generated), leaves and bark from the CC0 scans above.
New York City data (NYC Open Data terms): City of New York - building footprints, roadbed, PLUTO, trees, hydrants.

## What has not been tested
It has never run on a Mac. Everything here is written from documentation and checked only as far as Linux allows.
