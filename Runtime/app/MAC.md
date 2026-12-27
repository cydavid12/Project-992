# The app on macOS: what is known and what is not
Run once from the project on an M5, macOS 27 (`Runtime/mac/REPORT.md`): the window sits at the desktop level, a second start brings the panel, the login item switches on. The packaged app has not run on a Mac yet; "unproven" is written from documentation. There is no menu.

**Make it:** `Runtime/app/tools/make_app_mac.sh` on the Mac (`--install` also puts it into Applications and opens it). Last line READY or STOP with the reason. `tools/package_mac.sh` makes the zip with the strict checks. An app built on the same Mac is not quarantined, so macOS asks nothing.

| Part | How | Checked here | Unproven |
|---|---|---|---|
| App bundle | Godot 4.8 arm64 template, macOS 13+, ad-hoc sign, not notarised | `tools/package_mac.sh` layout; `pack_check.py` selftest | Launching at all |
| Open it | Only for a downloaded zip: System Settings, Privacy & Security, Open Anyway. Control-click works on macOS 13 and 14 only. From the hidden place macOS uses for apps left in Downloads the app asks to be moved and stops. Never turn off Gatekeeper or SIP | The path rule | The dialogs |
| Signature | Godot's built-in ad-hoc signing, signed again (codesign on the Mac, rcodesign on Linux) after Miami is copied in | `rcodesign verify` complains only that there is no certificate | Acceptance by macOS |
| What is packed | Only `cache/worlds/miami`, and only when world.json, director.p9g and the path files name the same roads. Other cached places are skipped. Sizes go to build/SIZES.txt. Home-directory paths and key material stop the pack. Symlinks are refused | `python3 tools/pack_check.py selftest` | A real export. Path files for other places stay inside the .pck (the export preset is not this job). The engine binary is not string-scanned |
| Desktop window | `native/p992_native.c`: desktop level, all Spaces, clicks pass through, alpha | Compiles, links only to libSystem, loads on Linux through a stub | Every Apple call in it |
| Several displays | One 3D view. After the first reveal, extra windows show the same picture | Window count and lifetime (`tests/desktop.sh`) | The picture on a second display, different scales |
| Controls | No menu and no Dock icon (`LSUIElement`, accessory policy). Open the running app again: Sound, Pause, Quit (`core/panel.gd`) | The panel, headless | Godot may show an icon for a moment at start |
| First picture | `core/first_picture.gd`, raised in the first lines of `main.gd`, before the city loads: the last picture of the drive if it fits the hour, else a plain dusk sky. The window is never see-through: at alpha 0 macOS counts it as covered, nothing is drawn and the wait never ends (the six minutes of round 2). Only drawn frames count toward the wait | `tests/first_start.gd`, `tests/desktop.sh` starts covered | How long Metal takes; a short flash of a dark blue window before the script runs |
| Start at login | `SMAppService`, once, on the first start. Status 0 (the person turned it off) is never switched back on. After an update, register again only when the item is gone (status 3) | The rules, with a scripted Mac | May need approval in System Settings; an ad-hoc update may drop the item |
| Pause and reduce | Covered for 2 s, display off, locked, heat, battery, Low Power Mode, polled once a second. Full-screen apps hide a desktop-level window, which is the covered rule | All of those rules (`tests/desktop.sh`) | The signals themselves |
| Focus | `INFocusStatusCenter`. Unknown unless already authorised; the app does not ask. On means quiet (`core/reactions.gd`) | `focus_quiet`: only an answer of 1 | The privacy grant, and that the class exists on macOS 13 |
| Battery below 20 % | `IOPSCopyPowerSourcesList`, no permission needed: slower, fewer extras (`core/reactions.gd`) | The rule, with a scripted Mac (`tests/alive.gd`) | The number itself |
| Music, films, calls | Core Audio's public list of audio processes (macOS 14.2 and later) says that another app plays, never what; no sound is read, so no question is asked. Music that lasts 8 s: our sound goes to half. A call: quiet. Older systems: unknown, nothing happens | The rule | The list on a real Mac, and that no dialog comes |
| Birthday | Optional: a text file `birthday.txt` in the app's own folder (`~/Library/Application Support/Project 992 Wallpaper/`) with one line, `MM-DD` and if wanted a first name, e.g. `06-21 Ana`. Once that evening drones write it over the city. It is only read, never logged | `tests/alive.gd` | |
| Memory | `kern.memorystatus_vm_pressure_level`: 2 reduces, 4 pauses; relief counts after a minute | The rules | The number under real pressure |
| Sleep and restart | Clock gap over 5 s cuts to now; place and position saved every minute. A wake shows a short tail-lamp dip | Both, scripted | Real sleep |
| Crashes | `user://boot.txt` counts starts that did not last ten minutes. Two in a row: battery preset for that session. A small shell opens the app again when macOS wrote a crash report; after three it stops. `--safe`, `--no-safe` | The counting, the shell with played files | A real crash report |
| Update and removal | The running app looks once a minute whether it was replaced (opens the new one) or deleted (quits) | The rule | The real move in Finder |
| Own folder | The packaged app keeps its files in `Project 992 Wallpaper`, apart from runs out of the project; the city is linked from inside the app | The exported data started on Linux | |
| Upscaling | MetalFX temporal, FSR 2.2 elsewhere | FSR 2.2 only | MetalFX |
| Presets | Starting values in `core/presets.gd`. Battery is the light one | All four draw without errors | Every frame rate |
| Benchmark | No menu. `open -n "Project 992.app" --args -- --bench` | The script runs and writes one zip | GPU load, memory and heat readings, GPU timestamps on Metal |

Without the helper the app stays an ordinary window and warns "desktop helper missing". The helper relies on the arm64 calling convention, so there is no Intel build.
