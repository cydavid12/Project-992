# Project 992 shared contract v1 (coordinator-owned; do not edit)
Units metres, seconds, radians, linear colour. Z up, **+Y forward, +X car's right**. Origin: road surface under rear axle centre.

## Car datum (Porsche EU data sheet)
Length 4.572, width 1.900, mirrors 2.027, height 1.322, wheelbase 2.457. Track F 1.630, R 1.582.
Rear axle y=0, front axle y=2.457. Nose y≈+3.51, tail y≈-1.06 (±0.02, refine).
Tyres F 275/35ZR20: R=0.350, w=0.275. R 335/30ZR21: R=0.367, w=0.335. Hub z = R minus ~0.008 contact deflection.
Wheel centres x: F ±0.815, R ±0.791. Tyre bottoms touch z=0. Discs: F 0.408/0.036 R 0.380.
Body starting values: beltline z≈0.86, roof crown z≈1.29, sill z≈0.12, wing top edge just above roof.

## Reference photos (Porsche newsroom press set; reference only, NEVER commit, texture-project or ship)
/tmp/claude-0/s/265871169606/scratchpad/ref/hi/*.jpeg (4000x2250). Keys: direct_side, direct_back, direkte_front, 3-4tel_Heck (rear 3/4), 3-4_front_low, 4_front_high,
Abgasanlage (exhaust/diffuser), Blinker (front wheel, blade), Dachfinne (roof fin), _AKOS5082/_AKOS5087 (side wheel detail),
_AKOS5287 (light bar), _AKOS5335/_AKOS5487 (wing), _BKOS0035/0298 (track side/rear), _F1A4437/4489/4572 (wind tunnel).
Cameras: use ONLY Shared/ref_cameras.json (joint 8-photo solve; direct_side rms 3 px, position sd about 0.56 m). The earlier side camera at x=-15.53 is WRONG, as are values derived from it.
Silhouette caution: nose and tail are curved, so the visible outline is a tangent point off the centreline, not the tip. Never read overall length straight off an outline at x=0; the official datum (4.572 / 1.900 / 1.322 / 2.457) always wins.
Read tool shows images scaled down; crop with PIL/ImageMagick to inspect detail. Put scratch output in /tmp/claude-0/s/265871169606/scratchpad/<your-id>/.

## Our car differs from the photos
Body frozen silver metallic (sRGB #C4D1DB under neutral light, subtle icy blue), Weissach exposed carbon (front lid, roof, wing parts, mirror caps),
satin BLACK wheels, BLACK calipers, BLACK GT3 RS side graphics, dark tinted glass, black-helmet driver, black rear plate, silver raised text RXK 723 only (user asked for a random plate on 2026-12-24; replaces the earlier plate text).

## Python modules
Blender 5.1 (/opt/blender/blender). Each part lives in Vehicle/<part>.py and exposes `build(ctx) -> dict[str, bpy.types.Object]`.
ctx has: `ctx.mat(name)` (returns shared material, creating a named grey fallback if missing), `ctx.collection`, `ctx.root` (empty P992_Body), `ctx.quality` ('draft'|'final').
ctx is in Vehicle/common.py (coordinator-owned). Build geometry procedurally and deterministically; no external models. Do not import another part's module.
Names: every object prefixed P992_<Part>_. Right/left suffix _R/_L (right=+X). Text and graphics must read correctly on both sides (never mirrored).
Rig empties: P992_Body, P992_Hub_{FL,FR,RL,RR} (steer), P992_Spin_* child of hub (wheel, tyre, rotor); calipers child of Hub never Spin; P992_WingHinge; P992_CamTarget; P992_Exhaust_{L,R}.
Material names: Paint, Carbon, CarbonMatte, WheelBlack, CaliperBlack, Tire, TrimBlack, PlasticBlack, Rubber, GlassTint, GlassClear, GlassLamp, PlateBlack, PlateSilver,
DecalBlack, Chrome, ExhaustTip, ExhaustInner, RotorCeramic, BoltMetal, LampRed, LampRedOff, LampWhite, LampAmber, InteriorBlack, InteriorAlcantara, Helmet, HelmetVisor, Gloves, Suit, SeatCarbon, MeshGrille, WheelNut, MirrorGlass, UnderbodyBlack.

## Quality bar
Photoreal at 2560x1664. Bevelled edges everywhere light can catch, real thickness and openings with depth, consistent panel gaps (~3.5 mm), smooth highlights with no
faceting, pinching or shading breaks. No primitive-looking shapes, no toy or game look. Compare side by side with the photo from the same camera, list defects honestly, fix, repeat.

## Machine rules (4 cores, 15 GB RAM, shared by all workers)
ALL Blender runs go through `Tools/bl`: `light` for builds and previews (<=960 px, <=32 samples), `heavy` for anything bigger. Never run blender directly. Keep each process < 2.5 GB.
Keep commands under about a minute; render parts in isolation while iterating.
Ownership: write only files assigned to you. No git commands except read-only (the coordinator commits). No sub-delegation. No paid APIs or OpenAI/codex tools.
Project root is /home/user/project-992. NEVER write anywhere under /home/user/foltren (unrelated repo). Final reply: changed paths, result, known defects/blockers, max 150 words, honest.

## Working efficiently (never at the cost of quality)
Search first (`python3 Tools/status.py --index word`), read only the parts you need, never reread unchanged files. Edit precisely. Print only results and errors; long logs go to scratch files.
Look at one targeted crop or one contact sheet per iteration rather than many full images. Before each fix, name the defect and its cause; do not repeat a failed approach.
Coordinate through files (body_interface.json, API docs). Do not send messages to other workers: many are paused and a message wakes them. If blocked, say so in your final reply.
Save a buildable version early and after each improvement.
