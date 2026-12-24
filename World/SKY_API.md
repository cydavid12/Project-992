# Sky, season and calendar API (w29) v2

One call gives a location its light:

    import sys; sys.path.insert(0, "World")
    import sky_blender
    r = sky_blender.ready("norway", "2027-01-08T03:10", "clear", scene=scene, seed=0, north_deg=0, camera=cam)
    sky_blender.apply_haze()          # once, after all materials exist
    # r: world, sun, moon (lamp objects or None), haze, exposure, lamp_gain, horizon_color, irradiance, state

`ready(slug, when, weather, scene, seed, north_deg, frames=1800, frame0=1, width=8192, camera, aurora_az)`. `when` is local date and time; use a whole ISO string.
Calling it again replaces the earlier sky. Use `width=2048` for quick previews (4096 also works).
Setup once per machine: `python3 Tools/fetch_polyhaven.py`, then `python3 World/sky_fetch.py` (six skies at 8k, about 470 MB). Without the 8k files, clouds are soft.
Cooked files go to `cache/sky/`. The first use of a photograph takes 10 to 15 s, later calls about 1 s.

**How it is built.** The clear sky is computed (Rayleigh, aerosol, ozone, multiple scattering) and carries photographed cirrus. Cloudy skies take colour and cloud from CC0
Poly Haven photographs, turned so their glow sits on the real sun or moon, with the sun disc removed and brightness set from the almanac. The sun or moon lamp has the
matching direction, colour and softness. Stars and Milky Way are a photograph turned by sidereal time: the density is real, the constellations are NOT in their true places.

**Motion.** Cloud drift and aurora are functions of the frame and close over `frames`. Keep `frames` equal to the loop length (30 fps, 1800). They use drivers, not keys.

**Haze.** `apply_haze(materials=None)` adds distance and height haze to surfaces, coloured by the sky behind them. It has no volume and no noise, and handles cut-out leaves.
Do not also run the `Effects/fog.py` haze on the same shot (set its `beta` to 0, or skip `apply_haze` and pass it `r["horizon_color"]`). Volume materials and lamps
are skipped automatically only when they have no Surface link; exclude signs or windows by passing your own list if they must cut through fog.

**Not included.** Falling snow, falling rain and wet surfaces (Effects/). Sun shadows of moving clouds on the ground. Rainbow, lightning and meteors exist as data
(`rainbow`, `lightning_*`, `meteor_schedule`) but are not drawn in the sky yet. The Elysium cloud sea below the road is data only (`clouds[0]`).

`sky.py` and `season.py` need Python 3 + numpy only. No network, no location or calendar access. Same slug + local time + weather + seed gives the same sky.

## Conventions
- **World frame: +Y = north, +X = east, Z up.** Azimuth is radians clockwise from north. `dir` vectors point from ground to the body.
  A Blender sun lamp aims its -Z along `-dir`. If your route is laid out otherwise, pass `north_deg=` (compass bearing of your +Y); all `dir`s come back in your frame.
- Clock = the Mac's wall clock read as the place's own local time. Never convert zones. Summer-time shift follows each place's own rule from the date.
- Light units: luminance **kcd/m2**, illuminance **klux**, linear Rec.709. `state["exposure"]["multiplier"]` maps kcd/m2 to display-linear.
- `sky_blender` writes a **pre-exposed** world: scene view exposure stays 0 and a radiance of 1.0 is display white.
  Author lamps, windows and signs so they look right at the place's own night, then multiply their strength by `r["lamp_gain"]` (1 at night, near 0 by day).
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

## sky_atmosphere.py / sky_dome.py (numpy)
- `sky_atmosphere.sky_dome(state, dir, w, h)` clear-air radiance in kcd/m2, row 0 at -6 degrees, last row at the zenith. `irradiance(dome)`, `transmittance_to_space(state, sin_alt)`, `white_balance(kelvin)`.
- `sky_dome.pick(state)` which photograph serves this state. `cook(state, width)` writes the lighting dome. `write_exr`, `read_hdr` are small file helpers.
- Frame 1 and frame 1801 render identically (checked for aurora and moving cloud).
- `sky_sheet.py` renders the preview sheet: `Tools/bl light World/sky_sheet.py -- OUTDIR [indices] [frame]`.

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

**Aurora.** `sky_aurora.py` bakes folded curtains once per state (about 40 s, cached in cache/sky); `sky_blender` sways them, closing over `frames`. **Headlamps:** `apply` sets the car's beam gain to `lamp_gain`.
