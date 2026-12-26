# Job ship: installer and first start (branch fin/ship)
**On the Mac, from the checkout:** `Runtime/app/tools/make_app_mac.sh` (add `--install` to put it into Applications and open it). Needs the built assets, Godot 4.8 with export templates, Apple's command line tools, python3, rsync. Steps: check inputs, plug in as built (`--rebuild` renews cars and people), helper, export, city, ad-hoc signature, 60 s self test. Last line `READY Runtime/app/build/Project 992.app (fps, preset, scale)`, with "SLOWER THAN THE GOAL OF 30" under 28 (READY itself only means it runs, from 1 fps), or `STOP <reason>`. Logs in `Runtime/app/build/log`, picture `build/selftest.jpg`, numbers `build/selftest.json`.

**The six minutes at alpha 0.** The app hid its window (alpha 0) and waited for five drawn frames. macOS most likely counts a window at alpha 0 as covered, so the app paused itself, nothing was drawn, and the wait never ended; opening the panel switched drawing on, which is what the Mac report saw. Now the window is never see-through, only drawn frames count, and the test helper plays that macOS rule. The cause is read from code and report, not yet seen on the Mac.

**What else changed**
- First picture (`core/first_picture.gd`) goes up in the first lines of `main.gd`, before the city loads: last picture of the drive when it fits the hour, else a plain dusk sky. Cost: one texture read per pixel while it is up.
- The skyline is a normal part (`res://skyline`); before, a packaged app would have had none.
- The packaged app has its own folder (`Project 992 Wallpaper`), so it never reads the project's cache; the city is linked from inside the app.
- Crash: opens itself again when macOS wrote a crash report, light picture after two, gives up after three. Update or deletion while running is noticed within two minutes.
- Fixed from the inherited branch: `wallpaper.gd` did not parse; critical memory pressure (4) was read as a warning; Focus read a pointer as an answer; the painted sea-and-road still is gone.
- Package: only Miami's drives and graph; stops without skyline, helper or matching road graph; `package_mac.sh` (zip) also refuses private paths and unlicensed parts.

**Lines in files of others:** `main.gd` (first picture, skyline, missing city), `Runtime/skyline/skyline.gd` (reads its data from res://), `project.godot`, `export_presets.cfg`, `tools/plug_in.sh`.

**Tests here** (e16ca66 merged): run.gd 160 checks; first_start 45, panel 46, skyline 600 towers, make_app 27, pack_check 20, all 0 failed; `tests/desktop.sh 2` (scripted Mac, two screens, starts covered) 20 checks, 0 failed, run just before that merge. The exported data started on Linux with the helper at alpha 1.

**Not checked:** anything on a Mac: clang build of the helper, codesign, the self test itself, Metal time, login, sleep, second screen, crash reports. The export ran here only without cars, streets, plants, people and with a dummy city. List for the Mac: `Runtime/app/SHIP.md`.

**Switch off:** first picture: delete the `still` line in `main.gd`; crash restart: the `_guard()` call; light mode: `--no-safe`.
