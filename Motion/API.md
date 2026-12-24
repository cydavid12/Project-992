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
Optional: `yaw_step, bank, stops [{s, hold}] (s = rear axle, hold = seconds truly still), indicators [{side l|r, s0, s1}], joints [s..], roughness`,
`tunnel {speed 22.2, departure|arrival {blend 40, kappa [[m,v]..], grade [[m,v]..]}, departure_distance, arrival_distance}`.
Not supported: lane changes as an option (draw them into `points`), traffic simulation, wing and wiper channels.

## Loop rules for route authors
- The last point is the image of the first: the same point (circuit), or one period further on, where the WORLD MUST REPEAT exactly.
- Length sets the pace: about 750-900 m for 60 s. Too long or short raises an error with the time needed.
- The app leaves the loop at frame 0 and enters it at frame 360 (12 s). Keep both at 14 m/s or more, on nearly straight road, with no indicator or stop.
- The 6 s tunnel leads are only about 100-130 m long, but ROAD_API asks for 200 m from mouth to join and 120 m straight. So frame 0 must
  already be inside a tunnel, on straight road. `track.json branches` lists each lead's path every 1/6 s, to build the road under it.
- Vehicle ahead that also loops: `s_lead(t) = s_ego(t + tau) + gap`, periodic, with tau about 2 s.

## Rendering every second frame
- `clips.<name>.render` is the list. Even frames always; odd ones too where interpolation would show false wheel rotation.
- Shutter is 1.0 frame at 30 fps (1/30 s, centred) for ALL frames: 180 degrees at the rendered 15 fps, and the same blur on every frame.
- Aliasing: the 7-spoke wheel repeats every 51.4 degrees. Below about 2.3 m/s it turns less than half of that between rendered frames, so
  interpolation is unambiguous. Above about 9.2 m/s the shutter smears a full pitch into a disc. In between every frame is rendered.
- `after_last` names the picture after the last frame (loop: frame 0; arrival: loop frame 360), needed to interpolate the final odd frame.
- npz keys are at 60 Hz, so shutter open and close land on exact keys. Two guard frames exist on both sides.

## Channels
`frame s v a x y z yaw road_pitch road_roll heave pitch roll steer steer_FL/FR spin_* road_* brake indicator_l/r gear rpm cam_x/y/z/yaw/pitch`.
`spin` is forward-positive (Blender x rotation = -spin). Gear ratios are stand-ins for sound, not manufacturer data.
