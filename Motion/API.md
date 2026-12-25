# Motion API v2 (w30)
Seamless vehicle and chase-camera tracks. Signs as in World/ROAD_API.md (left turn, uphill, right side lower = positive). `s` = plan distance.

```
python3 Motion/check.py spec.json            # numbers, exit 1 on failure
python3 Motion/track.py spec.json out_dir    # loop.npz departure.npz arrival.npz track.json (regenerate; do not commit)
```
In Blender, after `common.build_car()`: `import apply; info = apply.apply(out_dir, "loop", frame0=1, origin=(0,0,0), running=1)`.
It adds `P992_Ego` (road pose) above `P992_Body`, keys body, hubs, spins, steering wheel, lamps and `P992_ChaseCam`, sets 30 fps and
motion blur, and returns `frames` (Blender frames to render), `camera`, `meta`. Set `origin` to rebase the world the same way.

## Spec (see examples/)
`id, points | file+segments (p992.route/1), duration 60, speed_limit (number or [[s,v]..]), surface dry|wet|snow, mood calm|flow|brisk|sporty, seed`
Optional: `yaw_step, bank, stops [{s, hold}] (s = rear axle, hold = seconds truly still), indicators [{side l|r, s0, s1}], joints [s..], roughness, smooth 4.0` (m of smoothing on the points; use 0.8 when the points already follow a built road),
`tunnel {speed 22.2, departure|arrival {blend 40, kappa [[m,v]..], grade [[m,v]..]}, departure_distance, arrival_distance}`.
Not supported: lane changes as an option (draw them into `points`), traffic simulation, wing and wiper channels.

## Loop rules for route authors
- The last point is the image of the first: the same point (circuit), or one period further on, where the WORLD MUST REPEAT exactly.
- Length sets the pace: about 750-900 m for 60 s. Too long or short raises an error with the time needed.
- The app leaves the loop at frame 0 and enters it at frame 720 (24 s). Keep both at 10 m/s or more, on nearly straight road, with no
  indicator or stop within 3 s after frame 0 or before frame 720 in the clip that is cut in.
- Departure and arrival are 12 s each: 6 s of open road, then (or after) 6 s inside. `track.json mouth_from_join` gives the distance from the
  join to the mouth (about 80-130 m), so frame 0 lies that far BEFORE a mouth and frame 720 that far AFTER one. The tunnel part is about
  130 m from mouth to the dark join, as ROAD_API asks. `track.json branches` lists each lead's path every 1/6 s, to build the road under it.
- The world at departure frame 0 must look like the loop's at frame 0: hide the far end of a short tunnel (sag, bend or smoke curtain).
- Vehicle ahead that also loops: `s_lead(t) = s_ego(t + tau) + gap`, periodic, with tau about 2 s.

## Long routes in chapters (`Motion/route.py`)
`python3 Motion/route.py route.json out_dir [--check]` drives the whole route once and cuts it into chapters on whole frames, so neighbours match in every channel. Exit code 1 if a joint or limit fails. See `examples/grid_route.json`, `ring_route.json`.
- `points` in metres; with `turn_radius` a coarse street plan is enough. `chapters [{id, title, priority, s0, s1}]` in metres on that line, last `s1` may be `"end"`.
- `stops [{s, hold}]`, `lanes [{s0, s1, side, metres}]`, `indicators` `"auto"` or a list, `traffic {density, seed}`, `slow [{s0, s1, speed}]`, `tunnels [{s0, s1}]`, `bridges [{id, s0, s1, after?, before?}]`.
- `departure_after: id`, `arrival_into: {chapter, seconds}`: straight road, 5 m/s or more, no turn signal.
- track.json: `clips.<id>` (`route_frame, calm, stops, joins_next`) and `line` (s, x, y, z, yaw, v every 0.5 s). `RoutePath`, `traffic`, `plan` and `drive` can also be used alone.
- Road added at the end of an open route leaves what comes before exactly as it was.

## Rendering every second frame
Only with `--interpolate`; otherwise every frame is rendered.
- `clips.<name>.render` is the list. Even frames always; odd ones too where interpolation would show false wheel rotation.
- Shutter is 1.0 frame at 30 fps (1/30 s, centred) for ALL frames: 180 degrees at the rendered 15 fps, and the same blur on every frame.
- Aliasing: the 7-spoke wheel repeats every 51.4 degrees. Below about 2.3 m/s it turns less than half of that between rendered frames, so
  interpolation is unambiguous. Above about 9.2 m/s the shutter smears a full pitch into a disc. In between every frame is rendered.
- `after_last` names the picture after the last frame (loop: frame 0; arrival: loop frame 720), needed to interpolate the final odd frame.
- npz keys are at 60 Hz, so shutter open and close land on exact keys. Two guard frames exist on both sides.

## Channels
`frame s v a x y z yaw road_pitch road_roll heave pitch roll steer steer_FL/FR spin_* road_* brake indicator_l/r gear rpm cam_x/y/z/yaw/pitch`.
`spin` is forward-positive (Blender x rotation = -spin). Gear ratios are stand-ins for sound, not manufacturer data.

## Branch events (`Motion/events.py`)
`python3 Motion/events.py spec.json event.json out_dir` adds `<id>.npz` and `track.json clips.<id>` (`exitFrame, rejoinFrame, after_last, report`). The pipeline calls it.
The clip replaces loop frames from `exitFrame` on and is back at `(exitFrame + frames) % loop frames`. It covers the same road in the same time, so any gain is given back within
the clip: "spirited" eases off first, "brake" arrives a little faster first. `motion` is one object or a list:
- `{"type": "spirited", "accel": 4.5, "at": s, "seconds": 2.4}`: kicks down, accelerates around `at`, settles.
- `{"type": "brake", "decel": 5.0, "at": s, "seconds": 2.4}`: brakes around `at`, returns to the loop. Brake lamps follow.
- `{"type": "steer", "side": "l|r", "metres": 1.2, "from": s, "to": s, "ramp": 2.2, "indicate": false}`: moves over, holds, moves back. The road must be wide enough: not checked here.

`at` defaults to the middle. The first 0.2 s and last 3.5 s follow the loop, so that springs and camera settle. Optional `max_speed` (default 1.5 x the highest limit).
Limits (accel/brake/lateral m/s2, jerk m/s3): dry 5.5/7/4/9, wet 3.5/5/2.6/6, snow 1.5/2/1.2/3. The extra acceleration is weakened until all hold; below 40 % of what was asked, or
if the loop stands or crawls in between, it is refused. `report` gives speeds, limits reached, `ahead_of_loop` (metres) and `wheel_trim`: a detour is longer than the lap, so the wheels are
closed on whole turns by slipping up to 2.5 % of the speed. The added change is checked at exit and rejoin for value and slope of every channel.
