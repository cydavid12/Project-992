# Project 992 user guide

## What it is
Project 992 is a real-time wallpaper for macOS. It draws a moving 3D scene behind your desktop icons. There is no Dock icon. It has no menu; open the app again for Sound, Pause and Quit. Quit gives you your own desktop picture back.

## What you need
An Apple silicon Mac with macOS 13 or later. The size depends on the places included; the first full Miami build is about 2.5 GB unpacked.

## Install and start
1. Move "Project 992" to the Applications folder.
2. Open it. macOS refuses the first time because the app is not registered with Apple.
3. Open System Settings > Privacy & Security, scroll down, choose "Open Anyway" next to Project 992, then open the app again.
The first start can take a minute while the Mac prepares the graphics. Your own desktop picture stays visible until it is ready.

## Using it
There is no menu and no icon. It starts by itself after a restart; place, weather, time of day, speed and quality follow the clock and your Mac.
Open the app again (Applications, Spotlight or Dock) for one small panel: Sound (off at first), Pause, Quit. Escape closes the panel.

## Where files and settings are
Scenes: one folder each in ~/Library/Application Support/Project 992/worlds
Settings: ~/Library/Application Support/Project 992/settings.cfg

## Remove it completely
Open the app again, choose Quit, then delete the app and the folder ~/Library/Application Support/Project 992.

## If something goes wrong
- macOS will not open the app: use "Open Anyway" in System Settings > Privacy & Security.
- Start at login does not work: allow it in System Settings.
- It has never run on a Mac. Expect faults and report them.

## Credits
All sources and licences: `CREDITS.txt` (beside the app and inside it), made from `Runtime/ASSETS.csv` by `python3 Runtime/tech/check_assets.py --write`. The engine and its libraries: `LICENCES.txt`.

## What has not been tested
It has never run on a Mac. Everything here is written from documentation and checked only as far as Linux allows.
