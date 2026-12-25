# Project 992 user guide

## What it is
Project 992 is a real-time wallpaper for macOS. It draws a moving 3D scene behind your desktop icons. There is no Dock icon and no menu. Open the app again for Sound, Pause and Quit. Quit gives you your own desktop picture back.

## What you need
An Apple silicon Mac with macOS 13 or later. The size depends on the places included; the first full Miami build is about 2.5 GB unpacked.

## Install and the first open
1. Unzip the download and move "Project 992" to the Applications folder.
2. Open it. macOS says it cannot check the app, because this copy is not registered with Apple. Click Done. Do not turn off any security setting.
3. Open System Settings, then Privacy & Security, scroll down, and choose Open Anyway next to Project 992. Choose Open.
4. If Open Anyway is not there: in Finder, hold Control and click the app, choose Open, then choose Open. You only do this once.
The first start can take a minute while the Mac prepares the graphics. A calm still picture (sky, sea, road) stays on screen until the drive is ready. It then opens into the scene. It should not sit on a black or frozen window.

## Day to day
There is no menu and no Dock icon. Place, weather, time of day, speed and quality follow the clock and the Mac.
Open the app again (Applications, Spotlight or Launchpad) for one small panel: Sound (off at first), Pause, Quit. Escape closes the panel.
It starts at login. The first start turns that on. If System Settings asks you to allow it, allow it. If you turn it off there, it stays off.
Closing the lid or sleeping the Mac: when it wakes, the scene jumps to the right time of day. A full-screen app covers it, and the drive pauses until that app is gone. A second screen shows the same picture behind the icons.
On battery, or in Low Power Mode, the picture gets lighter so the Mac stays cool. Plugged in and cool, it returns. If the Mac is hot it slows, and if it is too hot it pauses. A memory warning does the same. Focus, once you have allowed it, quiets the drive. It never asks for that by itself.
If the app is killed twice in a row, the next start uses that light picture and stays there. A start that runs for a few seconds clears it. Replacing the app with a newer copy may need Open Anyway once more. If the login item disappeared, the new copy puts it back. If you had turned it off, it stays off.

## Where files and settings are
Scenes: one folder each in ~/Library/Application Support/Project 992/worlds
Settings: ~/Library/Application Support/Project 992/settings.cfg
Start record: ~/Library/Application Support/Project 992/boot.txt

## Remove it completely
1. System Settings, then General, then Login Items, and turn Project 992 off.
2. Open the app again and choose Quit.
3. Delete the app, then delete the folder ~/Library/Application Support/Project 992.

## If something goes wrong
- macOS will not open the app: use Open Anyway, as above. If that row is missing, Control-click the app and choose Open.
- The first picture is the calm still, then the drive. A black flash before that still is the Mac opening the app.
- Start at login does not work: allow it in System Settings. Turning it off there is kept.
- A broken settings file comes back as the defaults. A broken start record is treated as a first start, not the light mode.
- A place whose roads and city do not belong together is not put in the download. If those files are damaged later, the app stops rather than drive through the air. A missing optional part uses a stand-in and keeps going.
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
