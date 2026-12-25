# The app on macOS: what is known and what is not
**It has never run on a Mac.** Everything below marked "unproven" is written from documentation and checked only as far as Linux allows.

| Part | How | Checked here | Unproven |
|---|---|---|---|
| App bundle | Godot 4.8 arm64 template, macOS 13+, 28 MB zipped | Bundle is complete; its `.pck` runs on Linux | Launching at all |
| Signature | Godot's built-in ad-hoc signing | Present. `rcodesign verify` complains only that there is no certificate, and calls itself unreliable | Acceptance by macOS. Not notarised: the user must choose "Open Anyway" once |
| Desktop window | `native/p992_native.c`: desktop level, all Spaces, clicks pass through | Compiles, links only to libSystem, loads on Linux through a stub | Every Apple call in it |
| Several displays | Scene drawn once, other windows show the same picture | Window count and lifetime | Picture on the second display, different scales |
| Menu-bar item | Godot `StatusIndicator` and `PopupMenu` | Nothing: Linux run here has no status area | All of it |
| No Dock icon | `LSUIElement` and accessory policy | Key is in Info.plist | Godot may show an icon for a moment at start |
| Start at login | `SMAppService` | Nothing | May need approval in System Settings; may refuse an ad-hoc app |
| Pause and reduce | Covered, display off, locked, heat, battery, Low Power Mode, polled once a second | All rules, with a scripted Mac (`tests/desktop.sh`) | The signals themselves |
| Sleep and restart | Clock gap over 5 s cuts to now; place and position saved every minute | Both | Real sleep |
| Upscaling | MetalFX temporal, FSR 2.2 elsewhere | FSR 2.2 only | MetalFX |
| Shaders | Compiled at first start behind the user's own picture, then cached | Waiting logic | Time it takes. Godot can bake Metal shaders only on a Mac, so not in this build |
| Presets | Starting values in `core/presets.gd` | All four draw without errors | Every frame rate |
| Benchmark | Menu, or `open -n "Project 992.app" --args -- --bench` | Runs, writes one zip | GPU load, memory and heat readings, GPU timestamps on Metal |

Without the helper the app stays an ordinary window and the menu says "desktop helper missing". The helper relies on the arm64 calling convention, so there is no Intel build.
