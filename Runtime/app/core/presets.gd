class_name Presets extends RefCounted
## Graphics presets. Every number is a starting point chosen without a Mac: none has been measured on the target yet.
const ORDER := ["battery", "balanced", "high", "ultra"]
const LABEL := {"auto": "Automatic", "battery": "Battery Saver", "balanced": "Balanced", "high": "High", "ultra": "Ultra"}
const TABLE := {
	"battery":  {"fps": 30, "scale": 0.45, "shadow": 2048, "shadow_m": 90.0,  "soft": 1, "ssao": 0, "ssr": 0,  "ssil": false, "sdfgi": false, "fog": 0,  "lod": 4.0, "radius": 900.0,  "mb": 1200.0, "contact": false},
	"balanced": {"fps": 30, "scale": 0.58, "shadow": 4096, "shadow_m": 180.0, "soft": 2, "ssao": 1, "ssr": 32, "ssil": false, "sdfgi": false, "fog": 64, "lod": 2.0, "radius": 1400.0, "mb": 2500.0, "contact": true},
	"high":     {"fps": 30, "scale": 0.67, "shadow": 4096, "shadow_m": 260.0, "soft": 3, "ssao": 2, "ssr": 56, "ssil": false, "sdfgi": true,  "fog": 96, "lod": 1.0, "radius": 1900.0, "mb": 3500.0, "contact": true},
	"ultra":    {"fps": 30, "scale": 0.85, "shadow": 8192, "shadow_m": 350.0, "soft": 4, "ssao": 3, "ssr": 96, "ssil": true,  "sdfgi": true,  "fog": 128, "lod": 0.7, "radius": 2600.0, "mb": 4500.0, "contact": true},
}

## Temporal upscaler: Apple's on Metal, FSR 2.2 elsewhere. Both replace TAA. A native scale of 1 uses TAA alone.
static func upscaler(choice := "auto") -> int:
	match choice:
		"fsr1": return Viewport.SCALING_3D_MODE_FSR
		"fsr2": return Viewport.SCALING_3D_MODE_FSR2
		"none", "taa": return Viewport.SCALING_3D_MODE_BILINEAR
		"metalfx": return Viewport.SCALING_3D_MODE_METALFX_TEMPORAL
	return Viewport.SCALING_3D_MODE_METALFX_TEMPORAL if OS.get_name() == "macOS" and RenderingServer.get_current_rendering_driver_name() == "metal" else Viewport.SCALING_3D_MODE_FSR2

static func apply(name: String, vp: Viewport, rig: SkyRig, streamer: Streamer, upscale := "auto") -> Dictionary:
	var p: Dictionary = TABLE[name]; var env := rig.env; var rs := RenderingServer
	Engine.max_fps = p.fps
	var mode := upscaler(upscale)
	vp.scaling_3d_mode = mode as Viewport.Scaling3DMode; vp.scaling_3d_scale = clamped(p.scale, mode)
	vp.use_taa = mode in [Viewport.SCALING_3D_MODE_BILINEAR, Viewport.SCALING_3D_MODE_FSR]
	vp.mesh_lod_threshold = p.lod
	rs.directional_shadow_atlas_set_size(p.shadow, true); rs.directional_soft_shadow_filter_set_quality(p.soft); rs.positional_soft_shadow_filter_set_quality(p.soft)
	rig.shadow_distance(p.shadow_m)
	rig.sun.shadow_contact_shadows_allow = p.contact; rig.moon.shadow_contact_shadows_allow = p.contact
	env.ssao_enabled = p.ssao > 0; env.ssao_radius = 1.2; env.ssao_intensity = 1.6
	rs.environment_set_ssao_quality(maxi(p.ssao, 0), p.ssao < 3, 0.5, 2, 50.0, 300.0)
	env.ssr_enabled = p.ssr > 0; env.ssr_max_steps = maxi(p.ssr, 8); rs.environment_set_ssr_half_size(p.ssr < 96)
	env.ssil_enabled = p.ssil
	env.sdfgi_enabled = p.sdfgi; env.sdfgi_cascades = 5; env.sdfgi_min_cell_size = 0.4; env.sdfgi_read_sky_light = true; env.sdfgi_use_occlusion = false; rs.gi_set_use_half_resolution(name != "ultra")
	env.volumetric_fog_enabled = p.fog > 0; env.volumetric_fog_length = 220.0
	if p.fog > 0: rs.environment_set_volumetric_fog_volume_size(p.fog * 2, p.fog)
	streamer.radius = p.radius; streamer.budget_mb = p.mb
	return p

static func clamped(s: float, mode: int) -> float:
	if mode == Viewport.SCALING_3D_MODE_METALFX_TEMPORAL:
		var rd := RenderingServer.get_rendering_device()
		if rd:
			# The limits come as fixed point in millionths.
			var lo := rd.limit_get(RenderingDevice.LIMIT_METALFX_TEMPORAL_SCALER_MIN_SCALE) / 1e6
			if lo > 0.0 and lo < 1.0: return clampf(s, lo, 1.0)
	return clampf(s, 0.33, 1.0)
