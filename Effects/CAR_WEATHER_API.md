# Car weather API v1
Puts rain, snow, salt, dust and road film on the finished car, throws spray from the tyres, moves the small parts, and carries the car's state from place to place. Vehicle/ is never edited: the loaded car's materials are wrapped once.

```python
import car_weather, car_weather_drive as drive               # Effects/ and Vehicle/ on sys.path; the car is built, Motion is applied
sc.cycles.volume_bounces = 2                                 # needed: with 0, snow powder and dust render as dark smoke
d  = drive.Drive.from_track(track_dir, "loop")               # or "departure", "arrival"
cw = car_weather.CarWeather(bpy.data.objects["P992_Body"], d, "new-york", quality="final")     # once per clip
info = cw.set(f)                                             # in scene.frame(f): clip frame, 0-based. Everything for that frame.
```
`set(f)` depends on `f` only (any order, any gaps); loop frame 1800 equals frame 0. It writes values and meshes directly, so call it before each frame is rendered. Do not use a frame handler.

## Options
- `weather="snow"`: another weather of `WEATHER` (the kinds of the app's catalogue). `previous="rain"`: what the place before was showing, if not its default.
- `mouth=180`: clip frame at the tunnel mouth. Rain, spray and washing follow it. `frame0=1`: Blender frame of clip frame 0.
- `age=0..1`: 1 is the settled loop. A lower value gives an extra loop filmed soon after arrival, for example Amalfi with snow still melting.
- `state=`, `air=` (also in `set`): your own `CarState` / `Air` instead of the table's.
- `layers=`: any of `film beads runs snow spray exhaust wipers wing lamps discs`.
- `Drive(v, a, bend, l=, r=)` takes plain arrays. `indicators(frames, [(frame, "l")])` makes lamp channels that start 2.6 s before a lane change. With `from_track` the lamps stay with Motion/apply.py: put lane changes in the spec's `indicators`.

## Rules
- Do not combine with `car_wet.py`, `spray.py`, `beads.py`, `streams.py` or `exhaust.py` in one scene: this replaces them. It stops with an error if `car_wet` is already on.
- Create `CarWeather` while the body has its rest shape: it may stand anywhere, but the wheels and panels must not be hidden.
- Falling rain and snow, wet roads and snow on the ground are the location's.
- `P992_WingHinge`: a NEGATIVE x rotation lifts the trailing edge. The comment on `travel_rad` in Vehicle/aero_wing.py says otherwise; the blade was checked in Blender.
- Wing: flat above 19 m/s on nearly straight road, 9 degrees otherwise, 26 under braking. Wipers follow the rain rate and close over the loop.
- Disc glow is artistic: braking from road speeds would not make a real disc glow. It is scaled by `night`.

## What the car carries (0..1)
An entry is the exit of the place before, by construction. In between, an arrival melts, washes or packs until loop frame 720. Default weathers:

| Place | Weather | | wet | beads | flow | snow | melt | salt | dust | grime | dry |
|---|---|---|---|---|---|---|---|---|---|---|---|
| nocturne | rain | entry | 0.50 | 0.65 | 0.06 | 0 | 0 | 0 | 0.02 | 0.30 | 0.23 |
|  |  | loop | 0.90 | 0.87 | 0.63 | 0 | 0 | 0 | 0 | 0.30 | 0 |
|  |  | exit | 0.50 | 0.65 | 0.06 | 0 | 0 | 0 | 0 | 0.30 | 0.23 |
| norway | overcast | entry | 0.50 | 0.65 | 0.06 | 0 | 0 | 0 | 0 | 0.30 | 0.23 |
|  |  | loop | 0.05 | 0.01 | 0.01 | 0 | 0 | 0.55 | 0 | 0.24 | 0.47 |
|  |  | exit | 0.03 | 0.01 | 0 | 0 | 0 | 0.55 | 0 | 0.24 | 0.47 |
| iceland | mist | entry | 0.03 | 0.01 | 0 | 0 | 0 | 0.55 | 0 | 0.24 | 0.47 |
|  |  | loop | 0.23 | 0.34 | 0.04 | 0 | 0 | 0.55 | 0.05 | 0.19 | 0.35 |
|  |  | exit | 0.12 | 0.25 | 0 | 0 | 0 | 0.55 | 0.05 | 0.19 | 0.35 |
| swiss-alps | snow | entry | 0.12 | 0.25 | 0 | 0 | 0 | 0.55 | 0.05 | 0.19 | 0.35 |
|  |  | loop | 0.20 | 0.10 | 0 | 0.80 | 0.10 | 0.55 | 0.02 | 0.25 | 0 |
|  |  | exit | 0.11 | 0.08 | 0 | 0.73 | 0.16 | 0.55 | 0.02 | 0.25 | 0.05 |
| amalfi | clear | entry | 0.11 | 0.08 | 0 | 0.73 | 0.16 | 0.55 | 0.02 | 0.25 | 0.05 |
|  |  | loop | 0 | 0 | 0 | 0 | 0 | 0.30 | 0.12 | 0.20 | 0.47 |
|  |  | exit | 0 | 0 | 0 | 0 | 0 | 0.30 | 0.12 | 0.20 | 0.47 |
| elysium | clear | entry | 0 | 0 | 0 | 0 | 0 | 0.30 | 0.12 | 0.20 | 0.47 |
|  |  | loop | 0 | 0 | 0 | 0 | 0 | 0.24 | 0.19 | 0.16 | 0.35 |
|  |  | exit | 0 | 0 | 0 | 0 | 0 | 0.24 | 0.19 | 0.16 | 0.35 |
| miami | broken-cloud | entry | 0 | 0 | 0 | 0 | 0 | 0.24 | 0.19 | 0.16 | 0.35 |
|  |  | loop | 0 | 0 | 0 | 0 | 0 | 0.19 | 0.20 | 0.13 | 0.26 |
|  |  | exit | 0 | 0 | 0 | 0 | 0 | 0.19 | 0.20 | 0.13 | 0.26 |
| dubai | clear | entry | 0 | 0 | 0 | 0 | 0 | 0.19 | 0.20 | 0.13 | 0.26 |
|  |  | loop | 0 | 0 | 0 | 0 | 0 | 0.15 | 0.66 | 0.10 | 0.20 |
|  |  | exit | 0 | 0 | 0 | 0 | 0 | 0.15 | 0.66 | 0.10 | 0.20 |
| new-york | rain | entry | 0 | 0 | 0 | 0 | 0 | 0.15 | 0.66 | 0.10 | 0.20 |
|  |  | loop | 0.90 | 0.87 | 0.63 | 0 | 0 | 0.02 | 0.10 | 0.30 | 0 |
|  |  | exit | 0.50 | 0.65 | 0.06 | 0 | 0 | 0.02 | 0.10 | 0.30 | 0.23 |
| tokyo | rain | entry | 0.50 | 0.65 | 0.06 | 0 | 0 | 0.02 | 0.10 | 0.30 | 0.23 |
|  |  | loop | 0.90 | 0.87 | 0.63 | 0 | 0 | 0 | 0.02 | 0.30 | 0 |
|  |  | exit | 0.50 | 0.65 | 0.06 | 0 | 0 | 0 | 0.02 | 0.30 | 0.23 |

## Files
`car_weather.py` the one call; `_state` table and hand-over; `_drive` speed, wing, wipers, heat, flash; `_film` materials; `_geo` beads, runs, packed snow; `_spray` tyres and exhaust.
`python3 Effects/car_weather_check.py` checks the numbers; `Tools/bl light Effects/car_weather_check.py -- [car.blend]` also checks the car. `car_weather_sheet.py` renders previews.

## Report
Sheet: `Handoff/renders/carweather/carweather.jpg` (640x416 frames, plain ground, CC0 skies; not in a finished location).

Works: all states on both views, hand-over between the ten places, spray gone at standstill, loop closure, frames in any order, blade and wiper clearance (lip within 1.2 mm of the glass).

Weak or wrong:
- Beads barely show on silver paint at night; they read on black trim and bonnet.
- Rain cuts only faint streaks through dust.
- Sprayed snow and dust need `volume_bounces` 2.
- Disc glow and flash are artistic.
- Snow melts within one 12 s arrival, which is faster than life.
- Bent wiper blades have motion blur only from the pivot.

Never checked: moving footage, a location scene, full size, `quality="final"`, the Mac. Indicators are checked as numbers, not in a picture. Drives were tested on a made-up minute, and Motion's `city_stop` track only as numbers.

Measured on 4 cores: peak 2.7 GB with the draft car; build 1-8 s a clip; `set` about 0.1 s a frame. Small chase view, night rain: 6.0 s with everything, 3.2 s with the film alone.

Bug elsewhere: `car_wet.py` uses world normals, so its runs change when the car turns.
