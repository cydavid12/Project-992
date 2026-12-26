class_name Presets extends RefCounted
## Graphics presets. Every number is a starting point chosen without a Mac: none has been measured on the target yet.
const ORDER := ["battery", "balanced", "high", "ultra"]
const FLOOR := 0.58          # never fewer real pixels than this share of the screen's, in each direction: 1705 of the Mac's 2940. Given up last of all (core/governor.gd): fewer pixels are blur
const LEAST_PX := 1700.0     # and never fewer than this across, whatever the screen: see least()
const LABEL := {"auto": "Automatic", "battery": "Battery Saver", "balanced": "Balanced", "high": "High", "ultra": "Ultra"}
## mb: most the tiles alone may take. graphics: most the engine may hold in textures and buffers, everything counted; above it the farthest tiles go (core/streamer.gd).
## "battery" is where a dear street ends at 30 pictures a second, so its limit must not throw out tiles either: 1900 stood 100 MB over what the engine holds now.
## Without the city's own growth the app stood at 1.9 to 2.2 GB on the Mac on 25 December, so the limit acts only when something has gone wrong.
const TABLE := {
	"battery":  {"fps": 30, "scale": 0.67, "shadow": 2048, "soft": 1, "ssao": 0, "lod": 4.0, "radius": 900.0,  "mb": 1200.0, "graphics": 2400.0, "contact": false, "leaves": 0.6, "sun": 120.0, "ssr": 16, "crowd": 0.75, "bare": 0.0, "light": "low"},
	"balanced": {"fps": 30, "scale": 0.67, "shadow": 4096, "soft": 2, "ssao": 1,"lod": 2.0, "radius": 1400.0, "mb": 2500.0, "graphics": 2600.0, "contact": true, "leaves": 1.0, "sun": 220.0, "ssr": 48, "crowd": 1.0, "bare": 0.0, "light": "medium"},
	"high":     {"fps": 30, "scale": 0.77, "shadow": 4096, "soft": 3, "ssao": 2,"lod": 1.0, "radius": 1900.0, "mb": 3500.0, "graphics": 3400.0, "contact": true, "leaves": 1.3, "sun": 320.0, "ssr": 64, "crowd": 1.0, "bare": 0.0, "light": "high"},
	"ultra":    {"fps": 30, "scale": 1.0, "shadow": 8192, "soft": 4, "ssao": 3,"lod": 0.7, "radius": 2600.0, "mb": 4500.0, "graphics": 4600.0, "contact": true, "leaves": 1.8, "sun": 400.0, "ssr": 128, "crowd": 1.0, "bare": 0.0, "light": "photo"},
}
## The ladder between two presets: from the richer one down these go over to the poorer one's value one after the other, each by a slow slide (core/quality.gd), what is
## missed least first: size on the screen of a simplified mesh, how far shadows reach, how far tiles are built, steps of a reflection, where plants change model, cars.
## Only then come the settings that change in one go (shadow map, filters, light). A rung is preset * (steps + 1) + steps still at the richer value; it belongs to the richer preset.
const STEPS := ["lod", "sun", "radius", "ssr", "leaves", "crowd"]
## Under "battery" one rung more, for pictures that are still late with everything else given: "bare", no ambient occlusion and no screen-space reflections, also on wet streets and by
## day. Then nothing needs normals before the picture and Apple's chips skip the whole depth pre-pass (core/speed_plan.gd). After it only render size is left.
const LOWEST := -1
## What the step DOWN from a rung saves, as a share of the frame of "balanced" on wet Ocean Drive at night. ESTIMATES from round 3 (table and sources: Runtime/teamb/speed2.md). The governor
## uses them only to choose how many rungs to go at once; whether it was enough the clock says afterwards.
const SAVES := {"lod": 0.010, "sun": 0.004, "radius": 0.004, "ssr": 0.016, "leaves": 0.030, "crowd": 0.004, "switches": 0.045, "bare": 0.12}
static func saves(rung: int) -> float:
	if rung <= LOWEST: return 0.0
	if rung == 0: return SAVES.bare
	var given := rung_of(tier_of(rung)) - rung; return SAVES[STEPS[given]] if given < STEPS.size() else SAVES.switches

## The render size may not fall below this share on a screen so many pixels wide.
static func least(width: float) -> float: return clampf(LEAST_PX / maxf(width, 1.0), 0.5, 1.0) if width > 0.0 else FLOOR

static func rung_of(tier: int) -> int: return tier * (STEPS.size() + 1)
static func tier_of(rung: int) -> int: return ceili(rung / float(STEPS.size() + 1))
## The values of STEPS on a rung.
static func values(rung: int) -> Dictionary:
	if rung < 0: var low := values(0); low.bare = 1.0; return low
	var t := tier_of(rung); var given := rung_of(t) - rung; var out := {}
	for i in STEPS.size(): out[STEPS[i]] = TABLE[ORDER[t - 1 if i < given else t]][STEPS[i]]
	out.bare = 0.0; return out

## Temporal upscaler: Apple's on Metal, FSR 2.2 elsewhere. Both replace TAA. A native scale of 1 uses TAA alone.
static func upscaler(choice := "auto") -> int:
	match choice:
		"fsr1": return Viewport.SCALING_3D_MODE_FSR
		"fsr2": return Viewport.SCALING_3D_MODE_FSR2
		"none", "taa": return Viewport.SCALING_3D_MODE_BILINEAR
		"metalfx": return Viewport.SCALING_3D_MODE_METALFX_TEMPORAL
	return Viewport.SCALING_3D_MODE_METALFX_TEMPORAL if OS.get_name() == "macOS" and RenderingServer.get_current_rendering_driver_name() == "metal" else Viewport.SCALING_3D_MODE_FSR2

## A preset at once without the app: for the viewers of other tracks. The app itself goes through core/quality.gd.
static func apply(name: String, vp: Viewport, rig: SkyRig, streamer: Streamer, upscale := "auto") -> Dictionary:
	var p: Dictionary = TABLE[name]; var rs := RenderingServer; var mode := upscaler(upscale)
	Engine.max_fps = p.fps; vp.scaling_3d_mode = mode as Viewport.Scaling3DMode; vp.scaling_3d_scale = clamped(p.scale, mode, vp.get_visible_rect().size.x)
	vp.use_taa = mode in [Viewport.SCALING_3D_MODE_BILINEAR, Viewport.SCALING_3D_MODE_FSR]; vp.mesh_lod_threshold = p.lod
	rs.directional_shadow_atlas_set_size(p.shadow, false); rs.directional_soft_shadow_filter_set_quality(p.soft); rs.positional_soft_shadow_filter_set_quality(p.soft)
	if not OS.has_environment("P992_LIGHT"): rig.apply_quality(p.light)
	rig.sun.shadow_contact_shadows_allow = p.contact; rig.moon.shadow_contact_shadows_allow = p.contact
	rs.environment_set_ssao_quality(maxi(p.ssao, 0), p.ssao < 3, 0.5, 2, 50.0, 300.0); rs.environment_set_ssr_half_size(name != "ultra"); rs.gi_set_use_half_resolution(name != "ultra")
	rs.global_shader_parameter_set("nature_lod", p.leaves); streamer.radius = p.radius; streamer.budget_mb = p.mb; streamer.engine_mb = p.graphics
	return p

static func nature_detail(name: String) -> float: return TABLE[name].leaves

static func clamped(s: float, mode: int, width := 0.0) -> float:
	var floor_ := least(width)
	if mode == Viewport.SCALING_3D_MODE_METALFX_TEMPORAL:
		var rd := RenderingServer.get_rendering_device()
		if rd:
			# The limits come as fixed point in millionths.
			var lo := rd.limit_get(RenderingDevice.LIMIT_METALFX_TEMPORAL_SCALER_MIN_SCALE) / 1e6
			if lo > 0.0 and lo < 1.0: return clampf(s, maxf(lo, floor_), 1.0)
	return clampf(s, floor_, 1.0)
