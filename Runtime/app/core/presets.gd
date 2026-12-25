class_name Presets extends RefCounted
## Graphics presets. Every number is a starting point chosen without a Mac: none has been measured on the target yet.
const ORDER := ["battery", "balanced", "high", "ultra"]
const FLOOR := 0.67          # never fewer real pixels than this share of the screen's, in each direction
const LABEL := {"auto": "Automatic", "battery": "Battery Saver", "balanced": "Balanced", "high": "High", "ultra": "Ultra"}
## mb: most the tiles alone may take. graphics: most the engine may hold in textures and buffers, everything counted; above it the farthest tiles go (core/streamer.gd).
## Without the city's own growth the app stood at 1.9 to 2.2 GB on the Mac on 25 December, so the limit acts only when something has gone wrong.
const TABLE := {
	"battery":  {"fps": 30, "scale": 0.67, "shadow": 2048, "soft": 1, "ssao": 0, "lod": 4.0, "radius": 900.0,  "mb": 1200.0, "graphics": 1900.0, "contact": false},
	"balanced": {"fps": 30, "scale": 0.67, "shadow": 4096, "soft": 2, "ssao": 1,"lod": 2.0, "radius": 1400.0, "mb": 2500.0, "graphics": 2600.0, "contact": true},
	"high":     {"fps": 30, "scale": 0.77, "shadow": 4096, "soft": 3, "ssao": 2,"lod": 1.0, "radius": 1900.0, "mb": 3500.0, "graphics": 3400.0, "contact": true},
	"ultra":    {"fps": 30, "scale": 1.0, "shadow": 8192, "soft": 4, "ssao": 3,"lod": 0.7, "radius": 2600.0, "mb": 4500.0, "graphics": 4600.0, "contact": true},
}

## Temporal upscaler: Apple's on Metal, FSR 2.2 elsewhere. Both replace TAA. A native scale of 1 uses TAA alone.
static func upscaler(choice := "auto") -> int:
	match choice:
		"fsr1": return Viewport.SCALING_3D_MODE_FSR
		"fsr2": return Viewport.SCALING_3D_MODE_FSR2
		"none", "taa": return Viewport.SCALING_3D_MODE_BILINEAR
		"metalfx": return Viewport.SCALING_3D_MODE_METALFX_TEMPORAL
	return Viewport.SCALING_3D_MODE_METALFX_TEMPORAL if OS.get_name() == "macOS" and RenderingServer.get_current_rendering_driver_name() == "metal" else Viewport.SCALING_3D_MODE_FSR2

static func apply(name: String, vp: Viewport, rig: SkyRig, streamer: Streamer, upscale := "auto", keep_scale := false) -> Dictionary:
	var p: Dictionary = TABLE[name]; var rs := RenderingServer
	Engine.max_fps = p.fps
	var mode := upscaler(upscale)
	vp.scaling_3d_mode = mode as Viewport.Scaling3DMode; 
	if not keep_scale: vp.scaling_3d_scale = clamped(p.scale, mode)
	vp.use_taa = mode in [Viewport.SCALING_3D_MODE_BILINEAR, Viewport.SCALING_3D_MODE_FSR]
	vp.mesh_lod_threshold = p.lod
	rs.directional_shadow_atlas_set_size(p.shadow, false); rs.directional_soft_shadow_filter_set_quality(p.soft); rs.positional_soft_shadow_filter_set_quality(p.soft)
	if not OS.has_environment("P992_LIGHT"): rig.apply_quality({"battery": "low", "balanced": "medium", "high": "high", "ultra": "photo"}[name])
	rig.sun.shadow_contact_shadows_allow = p.contact; rig.moon.shadow_contact_shadows_allow = p.contact
	RenderingServer.environment_set_ssao_quality(maxi(p.ssao, 0), p.ssao < 3, 0.5, 2, 50.0, 300.0); rs.environment_set_ssr_half_size(name != "ultra"); rs.gi_set_use_half_resolution(name != "ultra")
	RenderingServer.global_shader_parameter_set("nature_lod", nature_detail(name))
	streamer.radius = p.radius; streamer.budget_mb = p.mb; streamer.engine_mb = p.graphics
	return p

static func nature_detail(name: String) -> float: return {"battery": 0.6, "balanced": 1.0, "high": 1.3, "ultra": 1.8}[name]

static func clamped(s: float, mode: int) -> float:
	if mode == Viewport.SCALING_3D_MODE_METALFX_TEMPORAL:
		var rd := RenderingServer.get_rendering_device()
		if rd:
			# The limits come as fixed point in millionths.
			var lo := rd.limit_get(RenderingDevice.LIMIT_METALFX_TEMPORAL_SCALER_MIN_SCALE) / 1e6
			if lo > 0.0 and lo < 1.0: return clampf(s, maxf(lo, FLOOR), 1.0)
	return clampf(s, FLOOR, 1.0)
