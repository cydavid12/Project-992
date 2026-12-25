# Rendering the places on the Mac
State: tested on Linux with a plain test scene at tiny size, one patch and one branch event included. No real place has rendered an event yet. **Nothing here has run on a Mac yet.** The first run there may need a fix.

Films are the fallback now that the wallpaper is becoming a real-time simulation.

## Once
1. Download Blender **5.1.2** for Apple Silicon from https://download.blender.org/release/Blender5.1/, drag it to Applications, open it once and quit it.
2. If the Mac has no command line tools: `xcode-select --install`.
3. In the project folder, the one command: `Tools/setup-mac.sh`

It checks the Mac, downloads two helper packages, builds and installs the wallpaper app, reads the size of your main display, builds the screen saver, fetches the free assets (the plant scans alone are about 1.9 GB, of which 257 MB stay), renders three real frames at your display's size, prints an estimate and asks
once: everything, base only, or not now. Then it renders and installs. It needs 70 GB of free space, more for a 4K display; it says how much. The screen saver is optional: if it cannot be built, everything
else goes on. `--no-saver` leaves it out.

## Chapters
A place with a route is filmed in stretches of 1 to 5 minutes, the most important first. One is enough to start; each further one makes the drive longer and appears without restarting the app. Missing stretches are bridged by a slow blend.
- `Tools/render_mac.sh plan` shows what is left and, once a frame has been timed, the hours. `run --hours 8` stops by itself. `run --chapter new-york/ch03` makes only that one.
- An hour of film is 108,000 pictures. The time for one on your Mac is **not known until it is timed**; at one minute each, an hour of route would take 75 days. Finished films take about 54 GB an hour at 2560x1664.
- `--interpolate` renders only every second picture and works out the rest. That is an approximation and therefore off.

## Picture size: why nothing looks pixelated
The films are made with exactly as many pixels as your **main display** has (the one with the menu bar, built-in or external). The script prints which display
it chose. The app then shows one film pixel on one display pixel.

- **Another size**: `Tools/setup-mac.sh --size 3840x2160`, or `Tools/render_mac.sh size --size 3840x2160`. `--size auto` goes back to the display.
- **What 4K would change**: 3840x2160 has 1.95 times the pixels of a 13-inch MacBook Air (2560x1664). Rendering takes about twice as long, the finished films
  about twice the space (2.5 GB instead of 1.3 GB per place), and more memory is needed. On the Air's own screen you would see no gain. It is worth it only if
  a 4K display is the one you look at.
- **Displays above 4K** (5K, 6K): the films are made at 4K size and enlarged smoothly, 1.33 times on a 5K display. That is a little softer than the display
  could be, without visible squares. The script says so. This limit keeps the rendering possible.
- **Two displays**: one set of films serves both. The one it was not made for shows it enlarged or reduced.
- **macOS scaling**: many MacBooks are set to draw more pixels than the display has and shrink the result. The script tells you, and names the setting for exact pixels.
- **Changing the size later**: a place is rendered in one size only. After a change each finished or half-finished place stops with a message until you add
  `--fresh`, which renders it again from the start.

## Compression
The films use 120 megabits a second at 2560x1664, in proportion for other sizes (4K: 233). After each film ten pictures are compared with what was rendered.
If blocks, steps in the sky or smeared rain are found, the film is made again with half as many bits more, twice at most; if that is not enough you get a WARNING
line. The rate was chosen with the Linux encoder on stills of five places with artificial motion, rain and snow (`Tools/pack_quality.py`; there 60 failed the limits in rain and in snow, 120 passed everywhere). **Apple's own encoder has not been measured**; the check after each film is there for that reason.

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
| rendered at ..., but the size is now ... | `--fresh` renders that place again in the new size, or set the old size back with the command shown. |
| WARNING ... still so at the highest rate | Look at that film closely: rain, night sky, smooth walls. It is installed all the same. |
| are not cut together, a slow dissolve is used | Two chapters do not fit exactly. Nothing is broken. |
| changed since its frames were rendered | `--fresh` renders that place again; `--keep-frames` goes on with the old frames. |
| helper packages could not be installed | Check the internet connection, run the same command again. |
| event left out / FAILED event | The line says why; the place works without it. |
| no frame finished in two tries | Read `cache/render/<place>/<clip>/render.log`. |
| the app was not built, or p992-import is not built | Read the reason above the message; then `MacApp/build.sh` and `Tools/render_mac.sh install`. |

Check by eye on the Mac: `cache/render/<place>/interpolation-check.png` (rendered, interpolated, difference x4) and then wheels, rain, reflections and the
tunnel cuts in the running wallpaper. If interpolation shows in a place, set `"interpolate": False` in its scene.py; it then renders every frame, twice as long.

## Never run so far (Mac only)
Metal rendering and its speed and memory; joining the pieces of a chapter (`join`); the moving blend between chapters; the Metal denoiser; `Tools/pack_encode_mac.swift` (VideoToolbox; syntax-checked, never compiled); caffeinate; memory-pressure
warning; battery warning; its `decode` mode, which every event check and the check of each film needs; its `displays` mode, which reads the display size;
the making of the Shortcuts actions with Xcode; the screen saver build; `Tools/setup-mac.sh` after its first check, including the Apple-chip packages; Blender's Python started directly from the app; p992-import built on macOS.
