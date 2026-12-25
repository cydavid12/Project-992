# The app on macOS: what is known and what is not
**It has never run on a Mac.** Everything below marked "unproven" is written from documentation and checked only as far as Linux allows. There is no menu. Version one starts as the wallpaper.

| Part | How | Checked here | Unproven |
|---|---|---|---|
| App bundle | Godot 4.8 arm64 template, macOS 13+, ad-hoc sign, not notarised | `tools/package_mac.sh` layout; `pack_check.py` selftest | Launching at all |
| Open it | System Settings, Privacy & Security, Open Anyway, then Open. If that row is missing: Finder, Control-click, Open, Open. Never turn off Gatekeeper or SIP | The words in README.md and package/INSTALL.txt | The dialog macOS actually shows |
| Signature | Godot's built-in ad-hoc signing, resigned with rcodesign after Miami is copied in | `rcodesign verify` complains only that there is no certificate | Acceptance by macOS |
| What is packed | Only `cache/worlds/miami`, and only when world.json, director.p9g and the path files name the same roads. Other cached places are skipped. Sizes go to build/SIZES.txt. Home-directory paths and key material stop the pack. Symlinks are refused | `python3 tools/pack_check.py selftest` | A real export. Path files for other places stay inside the .pck (the export preset is not this job). The engine binary is not string-scanned |
| Desktop window | `native/p992_native.c`: desktop level, all Spaces, clicks pass through, alpha | Compiles, links only to libSystem, loads on Linux through a stub | Every Apple call in it |
| Several displays | One 3D view. After the first reveal, extra windows show the same picture | Window count and lifetime (`tests/desktop.sh`) | The picture on a second display, different scales |
| Controls | No menu and no Dock icon (`LSUIElement`, accessory policy). Open the running app again: Sound, Pause, Quit (`core/panel.gd`) | The panel, headless | Godot may show an icon for a moment at start |
| First picture | While shaders compile, a shader-free still covers the view (`calm_image`). Clear colour is that sky, not black. `--no-calm` goes back to a hidden window | Pixel tests in `tests/first_start.gd`. The boot splash in project.godot is still black for a moment before any script runs | How long Metal takes. Godot can bake Metal shaders only on a Mac, so not in this build |
| Start at login | `SMAppService`, once, on the first start. Status 0 (the person turned it off) is never switched back on. After an update, register again only when the item is gone (status 3) | The rules, with a scripted Mac | May need approval in System Settings; an ad-hoc update may drop the item |
| Pause and reduce | Covered for 2 s, display off, locked, heat, battery, Low Power Mode, polled once a second. Full-screen apps hide a desktop-level window, which is the covered rule | All of those rules (`tests/desktop.sh`) | The signals themselves |
| Focus | `INFocusStatusCenter`. Unknown unless already authorised; the app does not ask. On means quiet (`core/reactions.gd`) | `focus_quiet`: only an answer of 1 | The privacy grant, and that the class exists on macOS 13 |
| Memory | `kern.memorystatus_vm_pressure_level`, raw. Rank 0 and 1 stay normal (1 means opposite things in old and new headers). 2 or 4 reduces. 3 or 8 and above pauses | The ranks (`tests/first_start.gd`) | The number a real kernel returns |
| Sleep and restart | Clock gap over 5 s cuts to now; place and position saved every minute. A wake shows a short tail-lamp dip | Both, scripted | Real sleep |
| Crashes | `user://boot.txt`. An unfinished start counts. Two in a row: battery preset, and Automatic cannot climb, until a start stays up 8 s. A clean quit is not an extra crash. A damaged file is a fresh start. `--safe` forces it, `--no-safe` cancels it | The counting (`tests/first_start.gd`) | A real crash. `main.gd` still quits before the wallpaper exists if the road graph and the drive do not belong together |
| Upscaling | MetalFX temporal, FSR 2.2 elsewhere | FSR 2.2 only | MetalFX |
| Presets | Starting values in `core/presets.gd`. Battery is the light one | All four draw without errors | Every frame rate |
| Benchmark | No menu. `open -n "Project 992.app" --args -- --bench` | The script runs and writes one zip | GPU load, memory and heat readings, GPU timestamps on Metal |

Without the helper the app stays an ordinary window and warns "desktop helper missing". The helper relies on the arm64 calling convention, so there is no Intel build.
