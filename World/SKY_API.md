# Sky, season and calendar API (w29) v1

Python 3 + numpy only, except `sky_blender.py` (needs bpy). No network, no location or calendar access. Everything is
deterministic: same slug + local time + weather + seed gives the same sky.

    import sys; sys.path.insert(0, "/home/user/project-992/World")
    import sky, season
    st = sky.sky_state("norway", "2026-12-24T03:10", weather="clear", seed=7)   # plain JSON-safe dict
    import sky_blender; sky_blender.apply(bpy.context.scene, st, camera=cam)    # inside Blender

## Conventions
- **World frame: +Y = north, +X = east, Z up.** Azimuth is radians clockwise from north. `dir` vectors point from ground to the body.
  A Blender sun lamp aims its -Z along `-dir`. If your route is laid out otherwise, pass `north_deg=` (compass bearing of your +Y); all `dir`s come back in your frame.
- Clock = the Mac's wall clock read as the place's own local time. Never convert zones. Summer-time shift follows each place's own rule from the date.
- Light units: luminance **kcd/m2**, illuminance **klux**, linear Rec.709. `state["exposure"]["multiplier"]` maps kcd/m2 to display-linear.
- `sky_blender` writes a **pre-exposed** world: scene view exposure stays 0 and a radiance of 1.0 is display white.
  Author lamps, windows and signs so they look right at night (EV `LAMP_REF_EV` = 4), then multiply their strength by `st["exposure"]["lamp_gain"]`.
- Night layers (stars, moonlight, aurora, airglow) carry an artistic gain so they read on a 30 fps camera. They are not radiometric.

## Slugs
nocturne norway iceland swiss-alps amalfi elysium miami dubai new-york tokyo

## Weather ids (sky.WEATHER)
clear haze broken cloudy overcast mist drizzle rain heavy_rain shower storm snow snow_shower dust recent_rain
Aliases accepted by `sky.weather_id()`: marine_cloud, damp_overcast, broken_clouds, steady_rain, thunderstorm, thunderstorms, light_snow, valley_fog, bright_sun,
sun_snowbanks, sea_haze, passing_rain, low_coastal_cloud, high_sun, drifting_mist, warm_shower, humid_broken, tropical_shower,
distant_storm, dry_clear, high_haze, windblown_dust, brief_rain, dry_evening, dry, light_rain, recently_wet, snow_showers. Unknown ids raise ValueError.

## sky.py
| Call | Returns |
|---|---|
| `sun_position(slug, when)` | `{alt, az, dir, ra, dec}` radians, refraction included |
| `moon_position(slug, when)` | the same plus `illum` 0..1, `phase` 0..1 (0 new, .5 full), `bright_limb` |
| `day_info(slug, date)` | sunrise, sunset, civil/nautical/astronomical dawn and dusk (hours, `None` if absent), `min_alt_deg`, `max_alt_deg`, `day_length_h`, `night_kind` |
| `sky_state(slug, when, weather="clear", seed=0, north_deg=0)` | the full dict below |
| `exposure_curve(slug, date, weather, minutes=None)` | list of `{hour, sun_alt_deg, band, ev100, lux}`; default covers the whole location slot |
| `tunnel_ev(ev_in, ev_out, s)` | EV at tunnel fraction s 0..1; always `TUNNEL_EV` across s 0.4..0.6 so any two locations match at the seam |
| `adapt_ev(ev_now, ev_target, dt)` | eye/camera adaptation step |
| `lightning_schedule(state, duration, seed)` | strikes `{t, az, dist_m, kind, peak, strokes, thunder_delay}` at least 4 s apart |
| `lightning_envelope(strike, t)` | 0..1. One smooth pulse per strike, never a strobe |
| `lightning_bolt(strike)` | list of polylines (metres, observer at origin) for ground strikes |
| `rainbow(state)` | `{visible, reason, axis, primary_deg, secondary_deg, top_alt_deg, strength}` |
| `meteor_schedule(state, duration, seed)` | meteors `{t, dur, start, end, mag, shower}` as unit vectors |

`night_kind`: `dark`, `astronomical_twilight`, `nautical_twilight`, `white_night` (never below civil dusk), `midnight_sun`.
Never plan a dark sky from the hour alone: read `state["band"]` and `state["stars"]["visibility"]`.

State keys: `slug when hour date weather seed north_deg band sun moon day season clouds[] cover fog exposure stars aurora glow[] rainbow lightning meteors wind_mps wind_from_deg white_balance_k ambient_klux ground_albedo`

- `band`: day, golden, sunset, civil, nautical, astronomical, night.
- `sun.klux` rgb at ground after air and cloud. `sun.direct` 0..1 is how crisp shadows should be.
- `clouds[]`: `{name, base_m, top_m, cover, density, scale_m, wind, tint}`, low to high.
- `fog`: `{visibility_m, density_per_m, height_m, color}`; density = 3.912 / visibility.
- `aurora`: `{allowed, intensity, reason}`. Allowed only in Norway/Iceland with sun below -10 degrees and enough open sky.
- `glow[]`: light-pollution sources, already amplified by cloud.

## sky_atmosphere.py / sky_clouds.py / sky_night.py (numpy)
- `sky_atmosphere.sky_radiance(dirs, state)` clear air, kcd/m2. Rayleigh + Mie + ozone, multiple scattering, Earth's shadow.
- `sky_clouds.apply_clouds(dirs, radiance, state, t=0, flash=[])` composites every layer. `cloud_shadow(points, state, t)` gives sun visibility 0..1 at world points;
  use it for ground, floating islands and water alike so shadows always agree with one sun.
- `sky_night.night_radiance(dirs, state, t=0)` stars, Milky Way, airglow, moon, light pollution, aurora. `aurora_curtains(state, t)` gives curtain geometry.
- `sky_night.rainbow_radiance(dirs, state)`, `rainbow_profile()`.
- `sky_atmosphere.bake_dome(state, width=2048, t=0, clouds=True)` gives an (H, W, 3) equirect, bottom row first, Blender orientation. `write_hdr(path, img)`, `preview_png(path, img, state)`.

## sky_blender.py
`apply(scene, state, camera=None, width=2048, fps=30, frames=None, clouds="nodes")` creates the world, the sun and moon lamps, animated cloud nodes,
aurora, rainbow and lightning keys where the state allows them, all prefixed `P992_Sky_`. Calling it again replaces them.
`clouds="baked"` puts still clouds in the dome (short or static shots). Far geometry sits 4 to 12 km out: set camera `clip_end` >= 20000.

## season.py
| Call | Returns |
|---|---|
| `profile(slug)` | latitude, slot minutes, climate, haze, cloud tint, glow, placement tags |
| `season_state(slug, when)` | `{name, temperature_c, freezing, snow_cover, snow_line_m, visibility_km, foliage{}, bloom{}, leaf_litter, humidity, sea_c}` |
| `weather_weights(slug, when, base=None)` | weights summing to 100 after impossible states are swapped or suppressed |
| `pick_weather(slug, when, seed, previous=None)` | `{weather, hold_s, blend_s}` |
| `dressing(slug, when, seed=0, weather="clear", birthday=None)` | active calendar cues with `intensity` 0..1, `placement`, `props`, `density` |
| `fireworks_schedule(slug, when, duration, seed, weather)` | shells `{t, az, dist_m, height_m, radius_m, color, kind, boom_delay}`, `[]` when not allowed |

`foliage`: `{bud, green, turning, bare}` sums to 1. `bloom`: plant name -> 0..1. Scatter flowers with uneven density; `bloom` is the mean.
`placement` tags: storefront, window, square, waterfront, residential, park, harbour, village, roadside, bridge, skyline, meadow, farm, marina, hotel. Dress only anchors carrying that tag.
`birthday="MM-DD"` only when the user typed it in Settings. Never infer it.

## Data
- `calendar_rules.json` dressing, bloom, fireworks and meteor rules (source of truth, readable from Swift).
- `calendar_light.json` generated table: per slug, every 5 days, at slot start/middle/end: sun altitude, band, EV, night kind. The app can pick clip variants from it without porting the astronomy.
