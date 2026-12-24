# Scene API v1: what `Locations/<slug>/scene.py` provides
The render pipeline knows a location only through this file. `python3 Tools/prepare_scenes.py` lists what is missing (no Blender needed);
`Tools/render_mac.sh --only <slug> --time` builds it, renders loop frames 0, 1, 2 and times them.

```python
SCENE = {"api": 1,                                   # a plain literal: it is read without running the file
         "weather": ["rain"], "light": ["night"],    # words from Shared/schema/manifest.schema.json
         "track": "track_spec.json"}                 # Motion spec beside this file; leave out if prepare() writes the track
# optional keys: "samples" 64, "threshold" 0.015 (defaults: Effects/settings.json), "interpolate" True, "movers_note" text

def prepare(track_dir): ...                          # optional, run inside Blender: write loop/departure/arrival.npz and track.json (Motion/API.md)

def build(clip, track_dir, quality, events=()):      # `events` only if the place declares any; other extra parameters need defaults. clip "loop" | "departure" | "arrival"; quality "draft" | "final"
    ...                                              # clear the file, build place + car, call Motion apply.apply(track_dir, clip, frame0=1)
    return scene_object

scene_object.frame(f)                                # required: set EVERYTHING for clip frame f (0-based). Blender frame = f + 1.
scene_object.movers()                                # optional: root objects that move over the ground, apart from the car
```

## Rules
- Importing the file must do nothing but define things. Do not parse `sys.argv`, render, or write outside `track_dir`.
- `frame(f)` depends on `f` only. Frames arrive in any order, after a restart, and with gaps; no state carried from the last call.
- `frame(1800)` equals `frame(0)` relative to the camera. The picture after the arrival's last frame is loop frame 720, so `frame(360)` of
  `arrival` must look like loop frame 720, and `frame(0)` of `departure` like loop frame 0. The departure must end dark, the arrival start dark.
- `build` must be deterministic (seed everything, never use `hash()` of strings) and need only files in git plus `cache/polyhaven`.
- Files the place needs beyond `World/assets.json` come from an optional `fetch_assets.py` beside scene.py: CC0 or OFL only, checksums verified,
  no arguments, exit 0 when complete. Allowed: what Blender's Python has, plus Pillow and SciPy (`cache/python`, see Tools/pack_requirements.txt).
- The pipeline notes every project `.py` and `.json` the scene opens; if one changes later, rendering stops until the user chooses.
- The scene owns world, lights, colour management (view transform, look, exposure), depth of field, compositor and light bounces.
- The pipeline owns engine, device, resolution, samples, denoiser, passes, file output, `pass_index` and the frame list. Do not set them.
  Motion blur comes from `apply.apply`; do not change the shutter, and leave `P992_ChaseCam` the active camera.
- Budget on the 16 GB Mac: under 9 GB peak including textures. Instance meshes, drop detail by distance, release build-time data.

## Interpolated frames
Motion lists the frames to render; the others are made from the two neighbours by re-projecting them through depth and known motion. That is
right for the ground, buildings, the car and everything in `movers()`; it is approximate for reflections and shadows, and wrong for falling rain and
snow and for swinging or walking shapes, which are then only cross-faded.
- `movers()` returns objects whose rigid transform carries a vehicle, train or person (children follow). Stable unique names; at most 200.
  Things drawn through collection instances cannot be told apart from the ground: use objects that share meshes.
- A mover that jumps (recycled out of sight) must be hidden from the render in the frames around the jump.
- `--time` also compares an interpolated frame 1 with a rendered one and prints the difference. If the place fails by eye, set `"interpolate": False`:
  every frame is then rendered, which doubles the time.

## Events (optional; can be added after the base is rendered)
`SCENE["events"] = "render_events.json"`: a JSON list beside scene.py. **Name the file in SCENE from the start** (an empty list is fine) and keep event
code in its own module, imported only when `events` is not empty: then adding or changing events never makes the finished base count as changed.
Do not open the JSON file in a base build either.
```json
[{"id": "heron", "form": "patch", "rarity": "uncommon", "tags": ["wildlife"], "f0": 400, "f1": 520, "rect": [1500, 500, 700, 420], "feather": 48,
  "hours": {"from": 5, "to": 21}, "sound": {"name": "wing_flap_far", "distance": 60}},
 {"id": "sprint", "form": "branch", "kind": "spirited", "rarity": "uncommon", "exitFrame": 900, "frames": 360, "motion": {"type": "spirited"}}]
```
Common keys: `id form kind rarity tags sound weather light note enabled` and the gates `hours months seasons moon occasion minimumGap chance secret unlocks requires
requiresWithin` (meaning: Sources/P992Core/API.md). `"enabled": false` or `--skip-event ID` leaves one out of the next build of the pack.
- **patch**: loop frames `f0..<f1` (may run over the end of the loop), `rect [x, y, width, height]` in pixels of the 2560x1664 picture from the top left, at least
  160x160, `feather` at least 16. The pipeline calls `build("loop", track_dir, quality, events=(id,))` and `frame(f)` with f in 0..1799; the event's own time is
  `(f - f0) % 1800`. Add the event to the unchanged loop: same seed, car, traffic and light. Include its shadow, glow and reflection in `rect`.
  Its first and last three frames must show nothing of it. `frame()` is also called one frame outside the range.
- **branch**: `exitFrame`, `frames` (180 to 900), `motion` (Motion/API.md). `build(id, track_dir, quality, events=(id,))`; `track_dir` holds `<id>.npz` and its entry in
  track.json, so `apply.apply(track_dir, clip)` works as usual. Traffic, lights and weather follow loop frame `(exitFrame + f) % 1800`. The car is up to
  `report.ahead_of_loop` metres ahead of or behind its place in the loop: leave that room to other vehicles. Nothing of the event may be in view in the first and last picture.
  A place whose `prepare()` writes the track must also write the Motion spec to `track_dir/spec.json`.
- `movers()` must include the event's rigid moving objects.

What the pipeline checks against the loop's finished video: patch: first and last three pictures inside `rect`, and the feather band in every picture. If something reaches the
band the rectangle is widened (three times at most, up to 70 % of the picture), otherwise the event is reported and left out. Branch: first and last picture. "Equal" means less than about 1 % of
the brightness range in squares of 8x8 pixels averaged over 3x3. A place without a certain event is still complete.
