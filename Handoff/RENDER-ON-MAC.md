# Rendering the places on the Mac
State: tested on Linux with a plain test scene at tiny size. **Nothing here has run on a Mac yet.** The first run there may need a fix.

## Once
1. Download Blender **5.1.2** for Apple Silicon from https://download.blender.org/release/Blender5.1/, drag it to Applications, open it once and quit it.
2. If the Mac has no command line tools: `xcode-select --install`.
3. In the project folder: `Tools/setup-mac.sh`

It checks the Mac, fetches the free assets, renders three real frames at 2560x1664, prints an estimate from them and asks before the long render.
It installs no programs. It needs 50 GB of free space.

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
| no frame finished in two tries | Read `cache/render/<place>/<clip>/render.log`. |
| p992-import is not built | `MacApp/build.sh`, then `Tools/render_mac.sh install`. |

Check by eye on the Mac: `cache/render/<place>/interpolation-check.png` (rendered, interpolated, difference x4) and then wheels, rain, reflections and the
tunnel cuts in the running wallpaper. If interpolation shows in a place, set `"interpolate": False` in its scene.py; it then renders every frame, twice as long.

## Never run so far (Mac only)
Metal rendering and its speed and memory; the Metal denoiser; `Tools/pack_encode_mac.swift` (VideoToolbox; syntax-checked, never compiled); caffeinate; memory-pressure
stop; battery warning; `Tools/setup-mac.sh` after its first check; Blender's Python started directly from the app; p992-import built on macOS.
