# Light API (track rt/light), Godot 4.8 Forward+
Files run from `Runtime/app/light/` (`res://light`). Tests and tools: `Runtime/light/`. **Nothing here has run on the Mac: every cost is an expectation, not a measurement.**

## In the app
`core/environment.gd` is one line: `class_name SkyRig extends "res://light/app_rig.gd"`. `main.gd` calls
| Call | When |
|---|---|
| `rig.update(utc, lat, lon, weather, delta)` | every frame; `weather` = the director's dictionary (`cloud rain snowfall fog humidity wind_x wind_z`, optional `dust`). Values are eased over 15 s, a clock jump over 4 min rebuilds the sky at once |
| `rig.travel(car_pos, route, origin, delta)` | after the car moved; `route` = `director.route_ahead(260, 10)`. Moves the reflection and bounce probes and the street lamps |
| `rig.cut()` | after a jump of the car |
| `rig.set_candela(light, cd)` | gives any lamp a real strength, whether or not the project uses physical units |
Fields: `sun_dir moon_dir night env sun moon ev lamp_level enclosed` (set `enclosed` 0..1 in tunnels) `ev_bias` (stops) `sun_klux sky_klux`. `night` follows measured light, not the clock: lamps come on under a storm too.

## For the other tracks
- **Lamps (worldgen, streets):** put a Node3D in group `p992_lamps` with meta `lamps` = `Array[Transform3D]` (lamp heads in the node's space, -Y down) and meta `kind` = `led led_warm sodium path`. The rig turns the nearest 28 into real lights and draws the rest as light pools and glowing heads up to 1.4 km. Do not add your own lights.
- **Windows:** `facade_glass.gdshader`, or include `windows.gdshaderinc` and call `p992_room(...)`: rooms with depth, curtains, floors that switch together. UV in metres.
- **Head lamps:** `P992Headlamp.fit(spot)` then `rig.set_candela(spot, P992Headlamp.PEAK)`: low-beam cut-off as a projector picture.
- **Real brightness (nits):** office window 100 to 400, home 30 to 150, shop window 300 to 1500, neon 500 to 3000, LED screen 1500 to 5000 at night, tail lamp 300 to 1000. In materials multiply by `rig.kcd_to_picture() / 1000` while the project runs without physical units.
- **Albedo:** asphalt .06 to .12, concrete .3 to .45, white paint .7 to .8. No baked light, no blue-tinted shade.

## Stand-alone
`var r := P992Light.new(); r.set_place("miami"); r.set_weather("broken", 120.0); r.set_time({"year":2026,"month":12,"day":25}, 17.5); add_child(r)`. Weather ids as in World/SKY_API.md. `r.snap()` after a jump.

## How it works
- **Sky:** tables after Hillaire 2020 in compute shaders, three-channel numbers fitted to a spectral sky (`tools/fit_spectrum.py`). **Air:** the same tables applied by depth after the sky is drawn, so far things fade into the exact horizon behind them. **Clouds:** ray-marched into a panorama that is densest ahead, one 64th of it per frame, two finished maps cross-faded and moved with wind and car. **Cloud shade:** the sun dims by the shade measured at the camera; distant ground is corrected for its own shade.
- **Global light:** `P992StreetProbes`. **Lens:** shutter blur per object (0.5 of the frame), white balance that follows the light, film response, a 3.5 % veil, grain.
- **Engine fault worked around (4.8):** with camera attributes on, the sky's reflection map is multiplied by the exposure twice (`sky.cpp`, `baked_exposure`), so skylight all but vanishes. The rig applies the exposure itself.

## Tests
`test/run.sh SECONDS script.gd args` (software rasteriser, stops on errors), `test/app_shot.sh COPY sync|WxH out.png SECONDS options` (pictures of the app).

| Test | Result |
|---|---|
| `check_almanac` against World/sky.py | 0.0000 degrees |
| `check_numbers` sky against the independent numpy sky, Miami 13:00 and 17:18 | 2 to 7 %, spread 0.04 stops |
| same, grey card through the whole renderer | 93 to 99 % of the expected light at 13:00, 79 to 90 % at 17:18 |
| `photo_sky` sun in three CC0 panoramas against the almanac | 0.3 to 0.5 degrees |

**Global light**, street canyon against a path tracer (`gi_truth.py`), error in shade in stops rms / colour:
| Method | 13:00 | 16:42 | Seen |
|---|---|---|---|
| sky light only | 0.44 / 0.22 | 0.78 / 0.83 | cold blue street at low sun |
| SDFGI | 0.75 / 0.13 | 1.27 / 0.37 | blotches, near-black wall feet |
| **probe chain** | **0.42 / 0.12** | **0.54 / 0.25** | warm bounce, no seams |
VoxelGI and lightmaps were not tested: both must be baked per place and per sun position, which streamed tiles under a moving sun do not allow.
