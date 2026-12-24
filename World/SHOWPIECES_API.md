# Showpieces API (branch lib/showpieces)
Big rare moments, original designs. Sheet: `Handoff/renders/showpieces/sheet.jpg`. Checks: `Tools/bl light World/showpieces_check.py`. Strip: `Tools/bl light World/showpieces_sheet.py -- OUTDIR geyser_burst`.
```python
import sys; sys.path.insert(0, "World")
import showpieces
e = showpieces.add("geyser_burst", scene, camera, at=(8, 95, 0), heading=0., t0=5., gain=r["lamp_gain"])
e.pose(frame)              # before EVERY rendered frame; 30 fps, frame 1 = 0 s, any order
e.T, e.space, e.view, e.rest
```
Local frame: +Y away from the viewer, +X right, z = 0 ground; `heading` counter-clockwise. The event faces -Y. `space` = x0, x1, y0, y1, z1 in metres to keep free.
Create events before `sky_blender.apply_haze()`, so their solid parts get the haze. Volumes, sprays and lights are never hazed.
Set `cam.data.clip_end` to 90000 for the sky events, `cycles.volume_bounces` 2 and `transparent_max_bounces` 48. Smoke grids go to `P992_SHOWPIECE_CACHE` (default: temp folder).

| Event | s | Best distance | Options | Outside the event |
|---|---|---|---|---|
| `robot_statue` tokyo | 18 | 110 m | `floods` | statue and floodlights stay |
| `neon_wave` tokyo | 14.5 | street | `signs`, `n`, `half`; `showpieces_city.neon_wave(s, t)` is the gain for your own signs | signs lit |
| `drift_meet` tokyo | 22 | 38 m | `structure=False` for your own car park, `lib` | car park and parked cars; cars hidden behind the ramp walls |
| `signal_light` new-york | 14 | 1.5 km | `roof`, `throw`, `base` | nothing |
| `elevated_sparks` new-york | 16.5 | 70 m | `structure`, `train`, `deck` | structure; hide the ends of the line behind buildings |
| `villain_chase` new-york | 13.5 | 150 m | `trip_x`, `v` | nothing. Gap between corners 30 m or less |
| `steam_burst` new-york | 12 | 35 m | `wind`, `stack`, `power` | vent stack |
| `clock_strike` nocturne | 18 | 160 m | `strokes` 3-8, `tower=False`, `height`, `dial` | tower |
| `fountain_show` dubai | 20 | 380 m | `tall`, `rate` | nothing (needs a lake at z = 0) |
| `sandstorm_wall` dubai | 20 | 6.5 km | `hold=True` keeps it | nothing; fades in and out like thinning haze |
| `camels` dubai, `reindeer` norway | 20, 18 | 170, 90 m | `ground(x, y)`, `line(x)`, `count`, `start` | animals stay in view: start and end while hidden |
| `lava_fissure` iceland | 18 | 3.2 km | `ground`, `river`, `tall` | river, low spatter, thin plume |
| `geyser_burst` iceland | 16 | 95 m | `tall`, `wind`, `pool` | still pool |
| `calving_glacier` iceland | 20 | 420 m | `front`, `water`; `wave(x, y, t)` for your own water | the scar and floating ice STAY |
| `ice_cave` iceland | 16 | 55 m | `wide`, `high`, `deep`, `snout` | cave with a faint blue |
| `hotel_wave` miami | 14 | street | `fronts=[(x, y, yaw, width, height)]`, `mode="surge"`, `building_neon`; create after `Kit.build` | fronts STAY lit (`surge`: 45 % before and after) |
| `heat_lightning` miami | 16 | 45 km | `hold`, `density` | nothing |
| `boat_aground` miami | 16 | 110 m | `boat=` own root (+Y ahead), `bar` | the boat STAYS on the bar |
| `powder_slide` swiss-alps | 20 | 1.7 km | `ground(x, y)`, `run` | nothing |
| `alpenglow_surge` swiss-alps | 20 | far | `peaks=[objects]`, `sun_az`, `z0`, `z1` | nothing |
| `bobsleigh_run` swiss-alps | 7.5 | 8-25 m | `track`, `ground` | ice track |
| `ice_hotel_glow` norway | 18 | 70 m | `base` | hotel in low blue |
| `rising_fall` elysium | 18 | 150 m | `cliff`, `height`; `clock(t)`, `speed(t)` | waterfall; closes over a 60 s loop |
| `floating_temple` elysium | 24 | 950 m | `drift` | nothing |
| `forest_pulse` elysium | 16 | 90 m | `materials` = your leaf and ground materials (before haze), `ground` | the wood |
| `second_moon` elysium | 20 | sky | `az`, `alt`, `size`, `sun_dir` | nothing |

STAY = the base loop must show that state afterwards, or the clip must end while the place is out of sight.
Flashes are smooth pulses, not strobes; the repeating ones (arcs, heat lightning) start at least 0.9 s apart.

## Report
**Works:** 27 events, all seen as strips in small test sets. Checks pass: the same frame gives the same state whatever came before; leftovers after the end are listed above.
**Cost** (360 px strips, 14 samples, 1 thread): 4-42 s a frame, peak 0.5-1.4 GB with the test set; build under 4 s.
**Weak:** forest pulse looks flat and very green; floating rock is plain; heat-lightning clouds are lumpy; sandstorm fades in rather than arriving; glacier blocks are angular; upward flow shows only in motion, not in stills; tall fountain jet is thin; some hotel lamps are lit before the wave; bobsleigh is small beyond 40 m; pool terrace is flat.
**Never checked:** moving playback, real location scenes, full resolution, real supercars in the drift meet, distances nearer than those listed, `surge` mode, `hold`, `boat=`, reflections in a location's own water.
**Not built:** the ghost tram (`lib/craft` has `tram(ghost=)`), rocket glow and longship (craft); people at the drift meet; boat crew movement; sound cues.
