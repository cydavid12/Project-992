READY 790d3a8

# speed2: 30 pictures a second at night and in rain (branch fin/speed2)
**No frame rate is claimed here.** M = measured on the Mac in round 3; E = estimate: pass times of profile 1, scaled to round 3 (day x .42, night .37, rain .56, Brickell .52).

**The governor before:** it went down one to three rungs, then waited; its last rung saved E 3 ms at night, 5.5 in rain, 6 in Brickell, and render size already stood at its floor. So 45 to 49 ms would have ended at about 38 to 43.
**Now** (`core/governor.gd`, `presets.gd`, `quality.gd`)
- As many rungs at once as the time needs, slides up to six times quicker while frames are far too long, switches 0.4 s apart instead of 2.
- It tries and changes under the start show's black (2.6 s), where nobody sees it, and keeps one rung each for day, night and rain.
- One rung more under "battery": no ambient occlusion, no screen reflections, so no depth pre-pass; after that, last of all, render size down to 1705 of 2940 pixels (never under 1700 on any screen).
- It climbs back when the next step would fit; with the old rule a rainy night would have left the poorest picture for the next day.

| `tests/steady.gd`, real governor and ladder, scripted cost | round 3, M | this version before the governor, E | ends at, E | after | hidden under the black |
|---|---|---|---|---|---|
| Ocean day | 35.8 | 34.3 | 29.3 | 3 s | 0.4 s |
| Ocean dusk | 45.0 | 43.7 | 30.8 | 11 s | 1.4 s |
| Ocean night | 45.2 | 36.8 | 29.5 | 14 s | 1.1 s |
| Ocean rain | 48.9 | 47.3 | 31.5 | 11 s | 1.8 s |
| Brickell day | 44.0 | 41.4 | 26.8 | 4 s | 0.7 s |

No rung goes back up in those runs, one switch a picture at most, shadows draw in by 2.4 m a picture 120 to 220 m away, render size changes once or twice. **Limit: a rainy street that costs 50 ms just fits; 55 ends at 37, 60 at 40.** What other jobs saved since round 3 is NOT counted (lamps a pixel 5.4 to 3.1, unshaded light pools, lens 10 to 3 reads, sea asleep, wind), nor what they added (rooms, people).

**Savings that are always on in balanced and battery**
| | before | now | saves |
|---|---|---|---|
| dry streets without screen reflections (kept on wet ones and within 70 m of water; they draw in and out over 3 s). The Porsche takes none any more, that was the loss | 48 steps for each of 630,000 rays | 0 | M 1.3 night, 1.5 day, 2.6 Brickell |
| after dark no ambient occlusion (it never touched lamp light); on dry streets then no depth pre-pass on Apple's chips (engine source, `force_depth_pre_pass`) | 1.94 M triangles, 1275 draws, twice | once | E up to 5.4 night; 0.5 rain. Could be less: leaves in transition and far cards may be shaded more often |
| after dark coarser plants a quarter nearer | 571 k plant triangles | 428 k | M 1.1 |
| after dark cloud maps over 144 frames, as under closed sky | 36,288 rays a frame | 16,128 | E 0.5 |
| heavy pictures apart: a street probe (six faces in one frame) no longer starts in the frame of a tile or of the sea's mirror | together by chance | never | peaks only |

**Hitches.** Real tiles (`tests/enter.gd`, 14 heaviest of today's city, 243 to 793 nodes): instancing 1.8 ms, lamps and shaders 1.1, into the scene 0.3, light 0.4, shadow plan 0.8, freeing 1.6 (medians on this crowded machine, processor only), each in a frame of its own: nothing to mend. Mended: an app started on a dry night would have built the pre-pass programs of the whole street at the first rain; the first 12 unseen pictures now ask for them.
Not mended: **the street probe draws six faces in one frame every 30 m** (about every 2.3 s at 13 m/s), probably the most regular stutter left. The version with one face a frame is ready (`P992_PROBE=spread`, job reflect). I drew the bench picture that job was missing: road and walls the same, the car's mirror image 1.6 % of white from the truth instead of 5.2 (`Handoff/renders/speed2/probe_...jpg`). In the app it was never drawn (no drawing slot in 25 minutes), so it stays OFF. Lead: one city picture with `P992_PROBE=spread`; if it is good, `spread := true` in `street_probes.gd`; first rain builds `fall.glsl`'s pipeline inside the frame (`fall_effect.gd`, rain2: do it at the start); `venue/sound.gd` reads each sound on the main thread the first time (sound).
**Memory.** Round 3: whole app 3.6 to 4.0 GB (M). Counted since: traffic, all kinds ready 82 MB (27 before), Porsche at most 157 (73), people 107 (27), houses' meshes a third more, about 60 to 90; sea -31, probes -30. So about 4.3 GB, E. Battery's limit for the engine is 2400 MB instead of 1900, or it would have thrown out tiles.

**Tests:** `tests/steady.gd` 117 checks (17 new), `tests/run.gd` 278, new `tests/plain.gd` 10 (the running app with stand-ins: what is on at night, by day, in rain, beside water, on the last rung), each 0 failed; `all_scripts.sh` 182, 0 do not load; `check_assets.py` passed. Picture `Handoff/renders/speed2/dark_after_night_street.jpg`, a made-up street at night with and without both effects: mean difference 0.2 of 255, ambient occlusion alone at most 9; far shop panes lose some glints of lamps.
**NOT checked:** any time, Metal, the real city with these cuts, how a render size change looks with MetalFX.
**Loss to look for:** dusk to night, corners a little lighter; last rung in rain: no neon in the wet road (only when nothing else helps); last rung at night: grain off, single dark specks before lit windows.
**Off:** `--preset=balanced` (no governor); cuts: take `dry_ssr`, `dark_plain`, `dark_leaves` out of `ON` in `core/speed_plan.gd`; clouds: `slow_clouds`; last rung: `LOWEST := 0`; size: `LEAST_PX := 1970`.
**Files of others, few lines:** `light_rig.gd` (1), `app_rig.gd` (2), `street_probes.gd` (5), `ocean.gd` (2), `wallpaper.gd` (2), `profile.gd`, `tests/night.gd`. No new bake or city build.

**For ORDERS.md: which run answers what** (balanced, window in view, nothing else drawing)
1. `--profile --spots=ocean-night,ocean-rain,brickell --switches=cut_dark,cut_prepass,cut_ssr,cut_dark_leaves,rung,scale_058,probe_draw --limit=400`: `cut_dark` at night: is the pre-pass really gone, and is it 5 ms or nothing? Negative: take `dark_plain` out. `cut_prepass` in Brickell: 8 ms would make it worth an earlier rung. `rung` and `scale_058`: do the ladder's end and 1705 pixels give what the table needs (rain: 11 and 5 ms)? `probe_draw`: what six faces cost in one frame; then the same with `P992_PROBE=spread` in front.
2. `godot --gpu-profile ... --profile=passes --spots=ocean-night,ocean-rain`: is "Render Depth Pre-Pass" missing at night and there in rain?
3. The installed app on Automatic, started in the evening: `user://governor.cfg` after five minutes (rung_night, rung_wet), and is the first picture after the black already even?
4. `Runtime/mac/stutter.sh` as before: `P992 hitch` lines while driving, above all in the first rain.
