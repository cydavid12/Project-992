# Light API (track rt/light), Godot 4.8 Forward+
Source: `Runtime/light/p992_light/`; `Runtime/app/tools/plug_in.sh` copies it to `res://light`. **Nothing here has run on the Mac: every cost is an expectation, not a measurement.**

## In the app
`core/sky_rig.gd` extends `res://light/app_rig.gd`. The app calls only `rig.update(utc, lat, lon, weather, delta)`; the rig reads `car`, `director`, `origin`, `tiles` and `standins` from its parent node for probes and lamps. `weather` = the director's dictionary (`cloud rain snowfall fog humidity wind_x wind_z`, optional `dust`), eased over 15 s; a clock jump over 4 min rebuilds the sky at once.
`rig.travel()` belongs to the app: once it has been called the rig no longer calls it by itself. Useful: `rig.cut()` after a jump of the car, `rig.set_candela(light, cd)` for any lamp of real strength, fields `sun_dir moon_dir night ev lamp_level enclosed` (0..1, set it in tunnels) `ev_bias` (stops) `sun_klux sky_klux vis`. `night` follows measured light, not the clock.
The rig sets fog itself. Do not enable volumetric fog without a density: Godot's default of 0.05 is thick murk (the lab's fault 1).

## For the other tracks
- **Lamps (worldgen, streets):** nothing to do for posts of rt/streets: every MultiMeshInstance3D under the tiles named `lamp_*` or `signal_mast_lamp*` is found and lit (new assets: add the head to `POST` in `street_lamps.gd`). Anything else: put a Node3D in group `p992_lamps` with meta `lamps` = `Array[Transform3D]` (lamp heads in the node's space, -Y down) optional meta `height` (metres of the heads above the ground, for the far light pools; acorn 3.75), and meta `kind` = `led led_warm sodium post_top path`. A node called `<post>_heads`, or heads at the height of a known post, are recognised as that post: the city table `lamps` then decides the lamp. The rig turns the nearest 28 whose light can reach the picture (each kind has its own `reach`, 17 to 34 m) into real lights and draws the rest as light pools and glowing heads up to 1.4 km. Do not add your own lights.
- **Lit windows (worldgen, please use):** `global uniform float p992_lit_home, p992_lit_office, p992_lit_shop;` = share of windows lit now, following the hour. A window is lit while its own fixed random number is below the share, so rooms go on and off one by one. Until then your fixed 0.46 stays all night. The rig adds these globals at start; `project.godot` should declare them too.
- **Windows:** `facade_glass.gdshader`, or include `windows.gdshaderinc` and call `p992_room(...)`: rooms with depth, curtains, floors that switch together. UV in metres.
- **Head lamps:** `Runtime/vehicle/godot/headlamps.gd`. A light with a projector must have a shadow: the engine works out the picture's place only then.
- **Real brightness (nits):** office window 100 to 400, home 30 to 150, shop window 300 to 1500, neon 500 to 3000, LED screen 1500 to 5000 at night, tail lamp 300 to 1000. In materials multiply by `rig.kcd_to_picture() / 1000` while the project runs without physical units.
- **Reflection probes:** leave out the real sun with `cull_mask = ... & ~P992Light.LAYER_EYE`; probes see a twin sun without highlights. Otherwise one glinting window lights the whole street (seen at 09:00).
- **ALPHA of anything drawn as transparent** also piles up in the picture's alpha, which FSR 2 and MetalFX read as "ignore the past here". A layer with ALPHA = 1 (road paint, glow quads) switches the anti-aliasing off where it lies, and its edges and everything seen through it jitter with the camera's sub-pixel offset. Additive light: write `EMISSION = light / a; ALPHA = a` with a = 1/64 (still) to 1/4 (moving), as `lamp_far.gdshader` does. Opaque paint: draw it opaque or as part of the road. Compositor effects must hand the alpha on unchanged.
- **Albedo:** asphalt .06 to .12, concrete .3 to .45, white paint .7 to .8. No baked light, no blue-tinted shade.

## City data: `Runtime/places/<slug>/light.json`
Run `python3 Runtime/light/tools/export_tables.py` after a change (packs all cities into `data/cities.json`).
| Key | Meaning | Used |
|---|---|---|
| `lamps` | post asset -> kind (a group's meta `kind` may be the post's name, then this table decides): `led led_warm led_cool sodium sodium_soft path` | yes |
| `windows.home`, `.office` | `{"hour": share lit}`, straight lines between, closed over midnight | published, waits for worldgen |
| `shop_close` | hour, may pass 24 | published, waits for worldgen |
| `balance_k`, `city_glow` | white balance after dark; share of the sky glow | yes |
| `glow` | optional, replaces the glow of `places.json`: list of azimuth, half width (degrees), strength, colour of the lamps that light the air | yes |
| `flood` (`share`, `colors`, `nits`), `signs` (`density`, `nits`) | facades flooded in one colour; signs | **not yet** |

## Stand-alone
`var r := P992Light.new(); r.set_place("miami"); r.set_weather("broken", 120.0); r.set_time({"year":2026,"month":12,"day":25}, 17.5); add_child(r)`. Weather ids as in World/SKY_API.md. `r.snap()` after a jump.

## How it works
- **Sky:** tables after Hillaire 2020 in compute shaders, three-channel numbers fitted to a spectral sky (`tools/fit_spectrum.py`). **Air:** the same tables applied by depth after the sky is drawn, so far things fade into the exact horizon behind them. **Clouds:** ray-marched into a panorama that is densest ahead, one 64th of it per frame, two finished maps cross-faded and moved with wind and car. Its texels are square 10 to 20 degrees above the road. Each ray looks for the exact point where it enters a cloud. Shapes change with the rig's `clock` (it is held during one map), also without wind; the ground shade uses the same clock. `apply_quality()` changes the size of the maps one after another, over three cycles (6 s), without a hitch. **Weather in a map is frozen** with everything else, and clouds change size around the car, so a turning weather neither combs the map nor slides the sky. `world_origin` (set by `app_rig` from its parent's `origin`) keeps the clouds over the land when the app moves its zero. **A character for each day** (`day_look()`): size, depth and base of the heaps, high thin cloud, distance one sees, heaps from the midday sun, storm towers 13 km and more to the west on some afternoons (`towers`, Miami only). `places.json` `dry`: how far a clear day sees, from sea air to the air behind a cold front. **Cloud shade:** the sun dims by the shade measured at the camera; distant ground is corrected for its own shade.
- **Global light:** `P992StreetProbes`. **Lens:** shutter blur per object (0.5 of the frame), white balance that follows the light, film response, a veil of 1.3 % (high sun) to 5 % (night), grain, a shoulder above 3 x display white (ends at 12) so that lamp outlines can be anti-aliased, single dark pixels taken out (`finish.gdshader`). Lamp glass: `P992StreetLamps.glass_nits()`, light over glass area.
- **Eye and grade (25 December 2026):** `use_meter` (on in the app) lets the exposure follow the light at the car: `shaders/meter.glsl` reads 768 points of the surfaces ahead every 4th picture, `eye_stops()` turns them into -0.4 to +2.0 stops, `eye` is what is applied now. `grade()` gives contrast, veil and colour for sun height, deck, rain, haze and shade. `grade_on = false` and `use_meter = false` give the old picture. Test: `test/check_eye.gd` (headless), pictures: `test/grade_shot.gd`. Exposure for a thing of your own: always `kcd_to_picture()`, it already holds the eye.
- **Engine fault worked around (4.8):** with camera attributes on, the sky's reflection map is multiplied by the exposure twice (`sky.cpp`, `baked_exposure`), so skylight all but vanishes. The rig applies the exposure itself.

## Tests
`test/run.sh SECONDS script.gd args` (software rasteriser, stops on errors), `test/app_shot.sh COPY sync|WxH out.png SECONDS options` (pictures of the app).

| Test | Result |
|---|---|
| `check_almanac` against World/sky.py | 0.0000 degrees |
| `check_numbers` sky against the independent numpy sky, Miami 13:00 and 17:18 | 0 to 6 %, spread 0.01 to 0.03 stops |
| same, grey card through the whole renderer | 96 to 101 % of the expected light at 13:00, 88 to 104 % at 17:18 (blue weakest) |
| `photo_sky` sun in three CC0 panoramas against the almanac | 0.3 to 0.5 degrees |
| `sky_match` against five measured clear skies (CC0) at their own sun height, about 70 km visibility | sun/sky ratio 8.5 to 8.9 (measured 5.0 to 15.5, the two street skies 8.3 and 9.9); sky brightness -0.2 to +0.9 stops, blue/red -0.7 to +0.4 stops, both signs, so no tint was added |
| `check_smooth` day by minutes, sudden storm by seconds, three places | fastest change 1 stop a minute (sunrise); storm: exposure 0.06 (Miami), 0.02 (Norway), 0.05 (Dubai) stops a second. Before 25 December 2026 (evening) the hue of a closed deck was 0 / 0 once the sun stood below -18 degrees: exposure jumped, lamps went out and the picture turned black. The test now also runs all places through a day, clear and closed: 0 lost numbers of 2880 moments (before: 743) |
| `flicker.sh`, `flicker.py`: resting yard, 60 frames, clock frozen, FSR 2 at 0.67, `medium`, grain off; share of pixels that jump and return by more than 1 / more than 6 levels a frame | night 12.98 / 1.46 % before, 0.60 / 0.04 % after; wet night 10.0 / 1.33, 0.74 / 0.05; day 15.7 / 2.18, 0.41 / 0.01. `high`, night: 11.2 / 1.27, 0.70 / 0.05. Cause: alpha 1 in the picture told FSR 2 to ignore the past. Left: screen-space reflections of a neon sign in a window |
| `steady_light.gd` sources at 14 m/s, largest step in one frame | sun under broken cloud 0.25 stops before, 0.019 after (`low`); shadow of a lamp 1.0 (on or off) before, 0.16 after |
| `clouds.gd mode=shape` t = 0, 2, 5, 10 min without wind | 5, 10 and 16 % of the sky turned from cloud to clear or back since t = 0 (`Handoff/renders/light/clouds_shape_*.jpg`) |
| `clouds.gd mode=fade` and `cloud_fade.py`, two real changes of maps, 30 pictures a second, 14 m/s | largest frame-to-frame change 1.07 x the median (`medium`), no pixel jumps and returns; with the quality switched twice on the way 1.17 x |
| `cloud_shade.gd` sky towards the sun against the shade on the ground, 60 places, broken cloud | 0.79 against 0.77, same side of one half in 58 places, as before the change |
| `check_clouds.gd` headless: moving origin, turning weather, 30 days | origin moved 1.4 km: clouds 0.2 m; weather turning: nothing slides beyond the wind (0.02 m a second); 30 days, 30 skies |
| `cloud_desk.py` the cloud shaders compiled as C++: pictures and counts in seconds without a renderer | 66 skies from storm to clear, sun 88 to -19 degrees: 0 lost numbers |
| `sky_sheet.gd` with `sky_yard.sh` | the app's sky over the far city, drawn by the engine |
| `cloud_cost.sh` counts of the cloud map | see the table of presets |
| `Runtime/app/tests/run.gd` with this light | 66 checks, 0 failed |

**Global light**, street canyon against a path tracer (`gi_truth.py`), error in shade in stops rms / colour:
| Method | 13:00 | 16:42 | Seen |
|---|---|---|---|
| sky light only | 0.44 / 0.22 | 0.78 / 0.83 | cold blue street at low sun |
| SDFGI (13:00 with fine cells) | 0.64 / 0.13 | 1.27 / 0.37 | blotches, near-black wall feet |
| **probe chain** | **0.34 / 0.12** | **0.53 / 0.27** | warm bounce, no seams; shade still 0.1 to 0.25 stops too bright |
VoxelGI and lightmaps were not tested: both must be baked per place and per sun position, which streamed tiles under a moving sun do not allow.

## Presets (`presets.gd`) and what costs what: expected order, dearest first, NOT measured
| Preset | Cloud panorama, steps | rays a frame, texture reads a frame (broken / overcast), counted | SSR steps | SSIL | Sun shadow |
|---|---|---|---|---|---|
| low | 1152 x 896, 32 | 16128, 2.5 / 6.2 M | off | off | 2 splits, 120 m |
| medium | 1728 x 1344, 40 | 36288, 6.7 / 15.2 M | 48 | off | 4 splits, 220 m |
| high (default) | 2304 x 1792, 48 | 64512, 13.7 / 28.9 M | 64 | on | 4 splits, 320 m |
| photo (stills, the app's Ultra) | 3456 x 2688, 72 | 145152, 40.9 / 74.1 M | 128 | on | 4 splits, 400 m |
In the app its own presets decide SSR, SSIL and shadows; this table then only sets the clouds. Until 25 December 2026 the size of the cloud maps was fixed when the rig started, so the app drew 4096 x 1024 (65536 rays a frame) at every preset. Probes: one face a frame while a new one is drawn, about one probe every 30 m. Clouds: 1/64 of the panorama a frame.
Metal: used are compute shaders with half-float storage images, 3D textures and one asynchronous read-back of 16 bytes; Godot's own passes use the same kinds. Untested on Metal: everything, and in particular the read-write half-float picture in `aerial.glsl`.

## What still looks like a game (seen on the real Ocean Drive, `Handoff/renders/light/miami_day_low_dusk_night.jpg`)
Photo judge there: 10:00 and 17:12 gaps of at most 0.3, dusk 0.6, night 0.6 (1 = clearly outside real photographs).
1. Bright parts at night still lack colour (`miami_hotels_night_rain.jpg`): the windows of worldgen are lit at 110 nits and nearly white, about half of them at any hour. Asked: 25 to 45 nits, warm for homes, and `p992_lit_home` / `p992_lit_office` instead of the fixed share.
2. The low-sun sky leans yellow-green.
3. Rain at night: reflections of lamps, shops and signs are there (screen-space, preset `medium` and up), but the ripples of the road shader glitter as white dots. Without screen-space reflections (preset `low`) the wet road shows no signs.
4. Lightning is only a hook (`flash`); rainbow and aurora are not drawn.
5. Sun shadows end at the preset's distance; far towers cast none.
6. Motion: flicker was measured with the camera at rest, in the yard only. Ghosting, shimmer while driving, probe fades in the app, MetalFX and every cost on the Mac are unproven. Clouds were checked over 270 frames (see Tests). High thin cloud (cirrus) drifts but keeps its shape.
