class_name P992Presets
extends RefCounted
## Quality presets. Cost notes are expectations, NOT measurements: nothing here has run on the Mac.

const TABLE := {
	"test": {"cloud_map": Vector2i(1024, 256), "cloud_phases": 16, "cloud_steps": 28, "sky_every": 4, "shadow_every": 8, "cloud_shade": true, "sdfgi": false, "ssil": false, "ssr": 0, "splits": 2, "shadow_far": 120.0},   # software rasteriser only
	"low": {"cloud_map": Vector2i(2048, 512), "cloud_phases": 64, "cloud_steps": 32, "sky_every": 8, "shadow_every": 16, "cloud_shade": true, "sdfgi": false, "ssil": false, "ssr": 0, "splits": 2, "shadow_far": 120.0},
	"medium": {"cloud_map": Vector2i(3072, 768), "cloud_phases": 64, "cloud_steps": 40, "sky_every": 4, "shadow_every": 8, "cloud_shade": true, "sdfgi": true, "ssil": false, "ssr": 48, "splits": 4, "shadow_far": 220.0},
	"high": {"cloud_map": Vector2i(4096, 1024), "cloud_phases": 64, "cloud_steps": 48, "sky_every": 4, "shadow_every": 8, "cloud_shade": true, "sdfgi": true, "ssil": true, "ssr": 64, "splits": 4, "shadow_far": 320.0},
	"photo": {"cloud_map": Vector2i(6144, 1536), "cloud_phases": 64, "cloud_steps": 72, "sky_every": 1, "shadow_every": 2, "cloud_shade": true, "sdfgi": true, "ssil": true, "ssr": 128, "splits": 4, "shadow_far": 400.0},
}

static func apply(rig, c: Dictionary) -> void:
	var e: Environment = rig.env
	e.tonemap_mode = Environment.TONE_MAPPER_AGX
	e.tonemap_exposure = 1.0
	e.ssao_enabled = true
	e.ssao_radius = 1.2
	e.ssao_intensity = 1.6
	e.ssil_enabled = c.ssil
	e.ssr_enabled = c.ssr > 0
	e.ssr_max_steps = maxi(c.ssr, 8)
	e.sdfgi_enabled = c.sdfgi
	e.sdfgi_use_occlusion = true
	e.sdfgi_cascades = 5
	e.sdfgi_min_cell_size = 0.4
	e.sdfgi_y_scale = Environment.SDFGI_Y_SCALE_75_PERCENT
	e.sdfgi_bounce_feedback = 0.5
	var s: DirectionalLight3D = rig.sun
	s.directional_shadow_mode = DirectionalLight3D.SHADOW_PARALLEL_4_SPLITS if c.splits == 4 else DirectionalLight3D.SHADOW_PARALLEL_2_SPLITS
	s.directional_shadow_blend_splits = true
	s.directional_shadow_max_distance = c.shadow_far
	s.directional_shadow_split_1 = 12.0 / c.shadow_far
	s.directional_shadow_split_2 = 38.0 / c.shadow_far
	s.directional_shadow_split_3 = 110.0 / c.shadow_far
	s.shadow_normal_bias = 1.2
	s.shadow_bias = 0.04
	rig.moon.directional_shadow_max_distance = c.shadow_far * 0.4
