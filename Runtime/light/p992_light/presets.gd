class_name P992Presets
extends RefCounted
## Quality presets. Cost notes are expectations, NOT measurements: nothing here has run on the Mac.
## haze: hot air bends the far road, in the lens's blur pass (0 off).
## battery = low, balanced = medium, ultra = photo. Counts: Runtime/light/AIR.md.

const TABLE := {
	"test": {"cloud_map": Vector2i(576, 448), "cloud_phases": 16, "cloud_steps": 28, "sky_every": 4, "shadow_every": 8, "cloud_shade": true, "sdfgi": false, "ssil": false, "ssr": 64, "splits": 2, "shadow_far": 120.0, "haze": 0},   # software rasteriser only
	"low": {"cloud_map": Vector2i(1152, 896), "cloud_phases": 64, "cloud_steps": 32, "sky_every": 8, "shadow_every": 16, "cloud_shade": true, "sdfgi": false, "ssil": false, "ssr": 0, "splits": 2, "shadow_far": 120.0, "haze": 0},
	"medium": {"cloud_map": Vector2i(1728, 1344), "cloud_phases": 64, "cloud_steps": 40, "sky_every": 4, "shadow_every": 8, "cloud_shade": true, "sdfgi": false, "ssil": false, "ssr": 48, "splits": 4, "shadow_far": 220.0, "haze": 0},
	"high": {"cloud_map": Vector2i(2304, 1792), "cloud_phases": 64, "cloud_steps": 48, "sky_every": 4, "shadow_every": 8, "cloud_shade": true, "sdfgi": false, "ssil": true, "ssr": 64, "splits": 4, "shadow_far": 320.0, "haze": 1},
	"photo": {"cloud_map": Vector2i(3456, 2688), "cloud_phases": 64, "cloud_steps": 72, "sky_every": 1, "shadow_every": 2, "cloud_shade": true, "sdfgi": false, "ssil": true, "ssr": 128, "splits": 4, "shadow_far": 400.0, "haze": 1},
}

const BLOOM := 0.3
static func apply(rig, c: Dictionary) -> void:
	var e: Environment = rig.env
	e.tonemap_mode = Environment.TONE_MAPPER_AGX
	e.tonemap_exposure = 1.0
	e.ssao_enabled = true
	ssao(e)
	e.ssil_radius = 8.0
	e.ssil_enabled = c.ssil
	e.ssr_enabled = c.ssr > 0
	e.ssr_max_steps = maxi(c.ssr, 8)
	e.sdfgi_enabled = c.sdfgi        # lost against the street probes, see Runtime/light/API.md
	e.sdfgi_use_occlusion = true
	e.sdfgi_cascades = 5
	e.sdfgi_min_cell_size = 0.4
	e.sdfgi_y_scale = Environment.SDFGI_Y_SCALE_75_PERCENT
	e.sdfgi_bounce_feedback = 0.5
	# Glare of a real lens: a share of ALL light spread wide. The lens pass has to cut light at 12 times white (a lamp's edge would come out as stairs), and a lamp globe is really 70, a sun glint thousands:
	# what stands at that cut spreads three times its share (BLOOM: the share of ordinary light), so lamps, glints and neon glow by their real light and grey walls do not turn to fog.
	e.glow_enabled = true
	e.glow_blend_mode = Environment.GLOW_BLEND_MODE_ADDITIVE
	e.glow_bloom = BLOOM
	e.glow_hdr_threshold = 1.5
	e.glow_hdr_scale = 9.0
	e.glow_intensity = 0.05
	e.glow_normalized = true
	e.glow_hdr_luminance_cap = 16.0
	# a bright core that falls off quickly, no wide veil: one level less to blur and to read than before
	for i in 7: e.set("glow_levels/%d" % (i + 1), [0.0, 1.0, 0.8, 0.62, 0.48, 0.36, 0.0][i])
	rig.sun.directional_shadow_mode = DirectionalLight3D.SHADOW_PARALLEL_4_SPLITS if c.splits == 4 else DirectionalLight3D.SHADOW_PARALLEL_2_SPLITS
	shadows(rig, c.shadow_far)

## Near split 12 m: with a 4096 map that is about 6 mm per texel around the car.
## The sun's angular size is already 0.53°, so the penumbra grows with the distance from the caster. blur 1 softens the edge that touches the ground as well.
## Do not set shadow_contact_shadows_allow here: the app calls shadows() from shadow_distance() and would turn screen-space contact back on for battery.
static func shadows(rig, far: float) -> void:
	for s: DirectionalLight3D in [rig.sun, rig.moon]:
		s.directional_shadow_blend_splits = true
		s.directional_shadow_max_distance = far
		s.directional_shadow_split_1 = clampf(12.0 / far, 0.02, 0.3)
		s.directional_shadow_split_2 = clampf(38.0 / far, 0.05, 0.6)
		s.directional_shadow_split_3 = clampf(110.0 / far, 0.1, 0.9)
		s.shadow_blur = 0.42
		s.shadow_normal_bias = 0.8
		s.shadow_bias = 0.05
	# Moonlight is a tenth to a hundredth of the lamps' light: two maps over 110 m instead of four over the whole distance.
	rig.moon.directional_shadow_mode = DirectionalLight3D.SHADOW_PARALLEL_2_SPLITS
	rig.moon.directional_shadow_max_distance = minf(far, 110.0); rig.moon.directional_shadow_split_1 = 0.22

## A foot and a tyre, not a facade. light_affect stays 0 so this does not darken a real shadow a second time.
## Does not touch ssao_enabled: apply() turns it on, and a profile run must be able to turn it off for one measurement.
static func ssao(e: Environment) -> void:
	e.ssao_radius = 1.15
	e.ssao_intensity = 2.1
	e.ssao_power = 1.5
	e.ssao_detail = 0.85
	e.ssao_horizon = 0.05
	e.ssao_sharpness = 0.98
	e.ssao_light_affect = 0.0
