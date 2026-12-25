# What makes our stills look rendered, and what to do about it
Compared with 129 real CC0 camera pictures and 24 views cut from snow panoramas. Mixed sheets of today's heroes: all 8 rendered crops by day and all 8 by night stood out among 8 real ones each (not a true blind test: the author had seen the stills). **Check yourself:** `python3 Effects/photo_judge.py --fetch`, then `python3 Effects/photo_judge.py still.png --light day --sheet blind.jpg` (lights: day coast golden overcast night snow). Numbers find faults; the blind sheet decides: half your crops must pass.

## Rules, most visible first
1. **Use the shared camera.** `camera_look.CameraLook(scene, cam, npz, light="day")`, `look.set(f)` last in `frame(f)`. No place does today. Bare AgX keeps only 1/1.46 of a real camera's colour in bright surfaces and 1/1.75 near white, so sunlit walls, skies and lamps go grey.
2. **Expose like a photographer.** By day the bright parts (95 %) belong at level 213 (range 193 to 232), highlights (99 %) at 233. Miami has 178 / 194, Elysium 179 / 204, the Alps 192 / 208 against 221 / 228 for snow. The judge prints the stops to add: Alps +1.1, Miami +0.8, Elysium +0.8, Dubai +0.7, Amalfi +0.4. Dim is not moody; a sunny scene must look sunny at thumbnail size.
3. **Night is not black.** Not over 3 % of the picture under level 6 (Nocturne 8.5 %, New York 4.3 %), darkest 5 % at level 8 or more. Signs may burn out, but not over 1 % of the picture (New York 6.2 %): lower the screens, not the exposure.
4. **Nothing large in one tone.** Any surface over 5 % of the picture needs three layers at its true distance: broad patches (metres), wear and stains (decimetres), relief that catches light (centimetres). Test: shrink the picture to 320 px; if a wall, slope or road still reads as one flat colour, it fails.
5. **Every object touches something.** Posts, kerbs, plants, cars and walls need dirt, gravel, a shadow line or plants at the foot. Test: at 200 % no straight clean line where two materials meet over more than 2 m.
6. **Plants are leaves, not lumps.** Sunlit leaves let light through and are the most colourful thing in a real roadside; ours are dark balls set apart on bare ground. Start with 0.3 to 0.5 of the leaf colour as transmission, three sizes, grass and litter between them, no shrub alone on a slope.
7. **Break outlines and repeats.** Mountains, cliffs and towers must not end in a smooth line or a row of equal teeth. Test: cover the lower half; the skyline alone must look natural. No equal window, tree or sign twice within one glance.
8. **Wet roads have a skin.** A real wet street shows its joints, stones and puddle edges through the reflection, and lamps smear into broken streaks. Ours is a clean mirror. Roughness must vary from 0.05 (puddle) to 0.4 (crown) with centimetre relief left in.
9. **Windows are rooms.** No lit pane of one colour larger than 20 px. Lower half of rooms darker, lamps visible, curtains, and the street reflected over it.
10. **Air by distance.** Haze lightens and cools smoothly with distance; no two far layers with a hard edge and the same tone inside. Far zone detail must fall with distance, not vanish at once.

Not faults, checked: tone curve of AgX up to +1 stop; sun against shade (2.3 stops in Amalfi, about 2 on a real road); road texture under the car. A real road blurred by our own motion is as smooth as ours (1 px detail 0.3 to 1.3 levels), except in Dubai and Iceland, where it is too bare.

## Render settings
Render time no longer counts (user, 25 December), so choose what looks most real:
- **Shutter 0.5** of a 30 fps frame, not 1.0. The largest gain in sharpness we have: in an Amalfi crop at 2560 px, rock joints and leaves return, with 53 % more 1 px detail at 48 samples. Going from 16 to 48 samples adds 7 % and looks the same; the denoiser keeps all detail from 4 px up and loses part of the finest (match with an undenoised 256-sample picture at 1 px: 0.51, then 0.62), so more samples still help. It must come with **every frame rendered, none interpolated**, set in `Motion/constants.json` by Motion's owner; `camera_look` leaves it alone.
- **`render_cost.apply(scene, "best")`**: native size, 160 samples, no adaptive sampling, Open Image Denoise with albedo and normal, prefilter accurate. Never half size and upscaling.
- **Bounces:** keep the scene's (diffuse 2 to 3, glossy 3 to 4); indirect clamp 6. Fewer save nothing. More were not tested here.
- **Lights:** sun angle 0.53 degrees; lamps and signs at their real size, never points.
- **View:** AgX, Medium High Contrast, with the film response of `camera_look`. Against 13 camera files its colour error is 5.3, bare AgX 6.0, ACES 1.3 6.0, ACES 2.0 7.1 (the response was fitted on the same files). Display P3 not tested.
- **Grain** after rendering, by light: real day skies carry 0.3 to 0.5 levels, dark night tones about 2.7; ours 0.7 and 1.8.

Proof on Alps, Amalfi and Tokyo: `Handoff/renders/photolook/photolook.jpg`; what light and lens cannot fix is in `Effects/CAMERA_LOOK_API.md`, Report.

## The three worst giveaways in today's stills
| Place | 1 | 2 | 3 | Light and lens can fix |
|---|---|---|---|---|
| swiss-alps | underexposed, blue-grey snow | far forest is a comb of equal strokes, slopes smooth as wax | snowbanks without crust, layers or grit | 1 |
| miami | grey sun, colour half of real | road, median and walls factory-clean | palms equal and evenly spaced, far city pale blocks | 1 |
| amalfi | hillside and rail smeared | shrubs as separate balls on bare slope | village without streaks, cables, laundry, people | 1 |
| elysium | cloud sea reads as snow drifts | far masses are one flat tone with a hard edge | grey light on rock and road | 3 |
| dubai | tall plain tower face, upper right | road and pavement without any wear | crushed blacks (3.7 %), dim middle | 3 |
| iceland | cardboard mountain outline with single spikes | grass slope blurred like paint | hard black gravel edge, bare road | none |
| tokyo | large dark walls with pasted, equally lit panes | wet road and kerb without stones or puddle edges | bright parts nearly colourless (3.6, real 14 to 55) | 3 |
| new-york | 6.2 % of the picture burnt out by screens | people are black cut-outs before flat orange windows | road lines on a perfect mirror | 1 in part |
| nocturne | soft, empty stone wall and clock tower | black trestle without rivets, bolts or rust relief | road is blue glass | noise and blacks only |
| norway | aurora with straight vertical cuts | snow slope smooth, one tone | houses equal and spotless; steel rail like plastic | none |
