# Rendering the places on the Mac
State: tested on Linux with a plain test scene at tiny size, one patch and one branch event included. No real place has rendered an event yet. **Nothing here has run on a Mac yet.** The first run there may need a fix.

## Once
1. Download Blender **5.1.2** for Apple Silicon from https://download.blender.org/release/Blender5.1/, drag it to Applications, open it once and quit it.
2. If the Mac has no command line tools: `xcode-select --install`.
3. In the project folder, the one command: `Tools/setup-mac.sh`

It checks the Mac, downloads two helper packages, builds and installs the wallpaper app, fetches the free assets (the plant scans alone are about 1.9 GB, of which 257 MB stay), renders three real frames at 2560x1664, prints an estimate and asks
once: everything, base only, or not now. Then it renders and installs. It needs 50 GB of free space.

**Helper packages.** Pillow and SciPy prepare signs, textures and plants; Blender does not include them. They come from pypi.org in fixed versions, are refused if a checksum differs from
`Tools/pack_requirements.txt`, and go into `cache/python` in the project folder only. Nothing is added to macOS or Blender. To remove them, delete that folder.

## Base and events
- The **base** (loop and two tunnel clips per place) is complete by itself. **Events** are optional extra clips. The estimate shows both separately.
- Base first, events on another day: `Tools/render_mac.sh run --base-only`, later `Tools/render_mac.sh run --events-only`. The base is not rendered again.
- Without options `Tools/render_mac.sh` does the base of all places first, then the events. Leave single events out with `--skip-event ID`.
- An event that does not fit the loop is named and left out; its place still works.
- The hours include making the pictures between the rendered ones and encoding, from a picture timed on this Mac, later from finished clips.
- Event times are estimates from the base frame time and picture area until an event has been timed.

## While it renders
- Keep the Mac plugged in, open and well aired. It is kept awake; with the lid closed or on an empty battery it still sleeps. A MacBook Air has no fan and gets
  slower when hot, so the estimate, taken from a cool Mac, is likely to be too low there.
- Stop at any time with Ctrl-C. After a stop, restart or power cut run `Tools/render_mac.sh`: finished frames are kept, only the frame in work is lost.
- `Tools/render_mac.sh status` shows how far it is. Progress lines correct the remaining time as they go.
- All loops are rendered first; each place is installed as soon as its loop is ready. The tunnel clips follow; until then the app fades between places.
- One place that fails does not stop the others. The last line names what failed or has no scene yet, and the end code is then not 0.

## If something stops
| Message | What to do |
|---|---|
| only ... are free | Make room, run the same command again. |
| changed since its frames were rendered | `--fresh` renders that place again; `--keep-frames` goes on with the old frames. |
| helper packages could not be installed | Check the internet connection, run the same command again. |
| event left out / FAILED event | The line says why; the place works without it. |
| no frame finished in two tries | Read `cache/render/<place>/<clip>/render.log`. |
| the app was not built, or p992-import is not built | Read the reason above the message; then `MacApp/build.sh` and `Tools/render_mac.sh install`. |

Check by eye on the Mac: `cache/render/<place>/interpolation-check.png` (rendered, interpolated, difference x4) and then wheels, rain, reflections and the
tunnel cuts in the running wallpaper. If interpolation shows in a place, set `"interpolate": False` in its scene.py; it then renders every frame, twice as long.

## Never run so far (Mac only)
Metal rendering and its speed and memory; the Metal denoiser; `Tools/pack_encode_mac.swift` (VideoToolbox; syntax-checked, never compiled); caffeinate; memory-pressure
stop; battery warning; its new `decode` mode, which every event check needs; `Tools/setup-mac.sh` after its first check, including the Apple-chip packages; Blender's Python started directly from the app; p992-import built on macOS.
