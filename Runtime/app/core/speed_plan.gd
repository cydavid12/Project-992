extends Node
## What the picture does without to be fast. Each cut is a property, so --profile can turn each one round (core/profile.gd, SPEED) and prove it. Which are on: ON, per preset.
##   no_dof         no depth of field. Nobody asked for any: the light rig exposes through Godot's physical camera, whose focus stands at 10 m by default,
##                  so all nearer than 5.2 m (the tail of the Porsche) and beyond 155 m was blurred, at full screen size
##   light_finish   by day there is no finish pass over the full screen at all: the lens makes the vignette in the pass it draws anyway, and the grain (0.7 of 255 steps)
##                  gives way to the engine's own dither of the same size; after dark the pass stays, because it takes out the dark specks before lit windows
##   plain_glow     the glare is enlarged with one texture read a level instead of four
##   no_contact     no contact shadows (SSCS): a march at every pixel for the last centimetres under things
##   dry_ssr        screen-space reflections only on wet streets and beside water; dry ones keep the reflection probes. Round 3 measured 1.5 ms (Ocean by day), 1.3 (night), 2.6 (Brickell).
##                  What it cost the picture then was mostly the Porsche's paint, and the Porsche takes no screen reflections any more (vehicle/no_ssr.gd)
##   dark_plain     after dark no ambient occlusion: it dims only light from sky and probes, and there a street lives by its lamps, which it does not touch (ssao_light_affect 0). On a dry street
##                  nothing needs normals before the picture then, and Apple's chips leave out the whole depth pre-pass (render_forward_clustered.cpp, force_depth_pre_pass). Fades with the lamps
##   dark_leaves    after dark plants change to their coarser models a quarter nearer. Round 3 measured 1.1 ms at night and hardly a changed field of the picture; by day crowns change shape
##   fewer_lamps    20 real street lamps instead of 28 on dry streets; the drawn pools of light take over nearer (on wet ones the real lamps glint, so all stay)
##   far_plain      beyond PLAIN metres simpler road, ground, wall and leaf shaders. Needs patches/streets_plain.patch and nature_plain.patch; without them it does nothing
##   once           road, ground and facade read no texture and work out no room whose share is exactly 0: the same picture. Needs patches/streets_plain.patch and worldgen_once.patch
##   fewer_leaves   plants change to their coarser models a quarter nearer
## From reading Godot 4.8 (Runtime/teamb/stutter.md), costs per pixel in the sun before and after, not measured on a Mac yet:
##   one_split      each pixel asks one of the four sun maps, not two. With a sun of a real size the engine blends over the WHOLE length of a split, not only at its end
##                  (scene_forward_clustered.glsl, blend_max): 16 to 32 reads become 8 to 16
##   plain_sun      a sun without size: 4 filtered reads, but shadows of roofs and crowns get as sharp as those of tyres
##   no_ao          no ambient occlusion by day either: since 27 December the shade of reveals, ledges and feet is in the walls themselves (job real). On dry streets nothing needs normals then and
##                  the depth pre-pass goes; wet ones keep their screen-space reflections. Round 6 on the Mac: occlusion, reflections and pre-pass together 6.5 ms by day, 8.1 in Brickell
##   no_prepass     no ambient occlusion, no screen-space reflections: then nothing needs normals before the picture, and on Apple's chips the engine leaves the whole depth pre-pass out
##   slow_clouds    under a mostly closed sky the cloud maps are written over 144 frames instead of 64 (light_rig.gd)
##   less_aniso     2 instead of 4 reads along the road for textures seen at a flat angle
##   thin_sun       the sun's shadow map in 16 bits: half the memory (32 MB less at 4096) and half the reading and writing
##   small_sky      the sky's reflection map 128 instead of 256 wide; it is drawn anew all the time, a layer a frame
const CUTS := ["no_dof", "light_finish", "plain_glow", "no_contact", "dry_ssr", "fewer_lamps", "far_plain", "once", "fewer_leaves", "one_split", "plain_sun", "no_prepass", "slow_clouds", "less_aniso", "thin_sun", "small_sky", "dark_plain", "dark_leaves", "no_ao"]
## Off everywhere, because the loss can be seen: fewer_leaves (crowns change shape), plain_sun, no_prepass, less_aniso (lane lines far ahead), small_sky (paint).
const ON := {
	"battery": ["no_dof", "light_finish", "plain_glow", "no_contact", "dry_ssr", "fewer_lamps", "far_plain", "once", "one_split", "slow_clouds", "thin_sun", "dark_plain", "dark_leaves", "no_ao"],
	"balanced": ["no_dof", "light_finish", "plain_glow", "no_contact", "dry_ssr", "fewer_lamps", "far_plain", "once", "one_split", "slow_clouds", "thin_sun", "dark_plain", "dark_leaves", "no_ao"],
	"high": ["no_dof", "once"],
	"ultra": ["no_dof", "once"]}
const PLAIN := 25.0; const NEVER := 1e6; const LAMPS := 20
var main: Node3D
var no_dof := false
var light_finish := false
var plain_glow := false
var no_contact := false
var dry_ssr := false
var fewer_lamps := false
var far_plain := false
var once := false
var fewer_leaves := false
var one_split := false
var plain_sun := false
var no_prepass := false
var slow_clouds := false
var less_aniso := false
var thin_sun := false
var small_sky := false
var dark_plain := false
var no_ao := false
var dark_leaves := false
var bare := 0.0                      # the last rung of the governor (Presets.LOWEST), slid by core/quality.gd: 1 = no_prepass whatever hour and weather
var occlusion := 1.0                 # strength of the ambient occlusion now, 0..1
## The first pictures, which nobody sees yet, are drawn with everything on. Only once a picture has used them does the engine build the programs of the depth pre-pass, then for all that is loaded later
## too (render_forward_clustered.cpp, global_pipeline_data_required, never taken back). Without this an app started on a dry night would build hundreds at once with the first rain, in front of the owner.
const FIRST := 12
var _n := 0
var _resumes := -1; var _near_water := false; var _reach := 1.0      # share of the reflections' steps: they draw in and out over seconds, wetness and water come and go while one looks
var _for := ""; var _is := {}; var _spare: Array[SpotLight3D] = []

func _ready() -> void: process_priority = 61

func _process(d: float) -> void:
	if main.get("director") == null: return
	_slide(d)
	if _for != main.preset_name: choose(main.preset_name)
	apply()

## The cuts of a preset. The app's settings are set again too, because a preset writes some of them itself.
func choose(preset: String) -> void:
	_for = preset; _is.clear()
	for k: String in CUTS: set(k, k in ON[preset])

func _new(key: String, v: Variant) -> bool:
	if _is.has(key) and _is[key] == v: return false
	_is[key] = v; return true

func apply() -> void:
	var rig: Node3D = main.rig; var rs := RenderingServer; var none := (no_prepass or bare >= 1.0) and _n > FIRST
	if _new("dof", no_dof):
		rig.attributes.frustum_focus_distance = rig.attributes.frustum_focus_distance      # writes the engine's own depth of field again
		if no_dof: rs.camera_attributes_set_dof_blur(rig.attributes.get_rid(), false, 10.0, -1.0, false, 10.0, -1.0, 0.0)
	var plain: bool = light_finish and (rig.lamp_level <= 0.0 or bare >= 1.0)      # on the last rung also at night: grain and the care for dark specks before lit windows go
	var corner: Variant = rig.finish.get_shader_parameter("vignette"); rig.lens.vignette = (0.17 if corner == null else float(corner)) if plain else 0.0
	var gone: bool = plain and _n > FIRST      # in the first pictures always: programs of flat things are never built ahead by the engine, so the first dusk would wait for this one
	if _new("finish", gone): rig.overlay.visible = not gone
	if _new("glow", plain_glow): rs.environment_glow_set_use_bicubic_upscale(not plain_glow)
	var contact: bool = main.preset.contact and not no_contact
	if _new("contact", contact): rig.sun.shadow_contact_shadows_allow = contact; rig.moon.shadow_contact_shadows_allow = contact
	# The project setting turns the whole effect off: without it every other view too (the sea's mirror at night) draws normals for a pass that then has no light to work on.
	var ssr: bool = P992Presets.TABLE[rig.quality].ssr > 0 and not none and _reach > 0.02; var plain_first: bool = none or occlusion <= 0.0 and not ssr and not contact      # nobody needs normals
	if _new("sscs", contact and not none): ProjectSettings.set_setting("rendering/lights_and_shadows/contact_shadow/enabled", contact and not none)
	for l: DirectionalLight3D in [rig.sun, rig.moon]:      # the rig writes its own whenever the reach of the shadows slides
		if l.directional_shadow_blend_splits == one_split: l.directional_shadow_blend_splits = not one_split
	if _new("sunsize", plain_sun): rig.sun.light_angular_distance = 0.0 if plain_sun else 0.53; rig.moon.light_angular_distance = 0.0 if plain_sun else 0.52
	if _new("normals", plain_first): rig.air.bare = plain_first; rig.air.needs_normal_roughness = not plain_first
	var ao: bool = occlusion > 0.0 and not none      # only where a cut of ours is the reason: --profile switches it off by itself
	if ao and occlusion < 1.0: rig.env.ssao_intensity *= occlusion      # the rig writes the full strength every frame
	if not ao: rig.env.ssao_enabled = false; _is["ssao"] = true
	elif _is.has("ssao"): rig.env.ssao_enabled = true; _is.erase("ssao")
	if _new("clouds", slow_clouds): rig.slow_clouds = slow_clouds
	if _new("aniso", less_aniso): main.get_viewport().anisotropic_filtering_level = Viewport.ANISOTROPY_2X if less_aniso else Viewport.ANISOTROPY_4X
	if _new("sunmap", thin_sun): rs.directional_shadow_atlas_set_size(main.preset.shadow, thin_sun)
	if _new("sky", small_sky): rig._sky.radiance_size = Sky.RADIANCE_SIZE_128 if small_sky else Sky.RADIANCE_SIZE_256
	if _new("ssr", ssr): rig.env.ssr_enabled = ssr
	var steps := maxi(6, int(_reach * float(main.quality.now.get("ssr", 48.0))))
	if ssr and _reach < 1.0 and rig.env.ssr_max_steps != steps: rig.env.ssr_max_steps = steps; _is["steps"] = true
	elif _reach >= 1.0 and _is.erase("steps"): main.quality._set.erase("ssr")      # and the preset has the say again
	var few: bool = fewer_lamps and wet() < 0.05
	if _new("lamps", few): _lamps(rig.lamps, few)
	if _new("plain", far_plain): rs.global_shader_parameter_set("p992_plain", PLAIN if far_plain else NEVER)
	if _new("once", once): rs.global_shader_parameter_set("p992_once", 1.0 if once else 0.0)
	var few_leaves: bool = fewer_leaves or dark_leaves and rig.lamp_level >= 1.0 and rig.sun_dir.y < -0.1
	if _new("leaves", few_leaves): main.quality.set_leaf_share(0.75 if few_leaves else 1.0)

## What comes and goes with hour, rain and water does so in some seconds.
func _slide(d: float) -> void:
	var near: Variant = main.ocean.get("near_wet") if main.get("ocean") else null
	if near is float: _near_water = near < (110.0 if _near_water else 70.0)
	var want := 1.0 if not dry_ssr or wet() > (0.03 if _reach > 0.5 else 0.05) or main.rig._w.get("rain", 0.0) > 0.0 or _near_water else 0.0
	if P992Presets.TABLE[main.preset.light].ssr <= 0: want = 0.0      # they draw in before the light rig switches them off
	var dark: float = 0.0 if no_ao else 1.0 - (main.rig.lamp_level if dark_plain else 0.0) * smoothstep(-0.05, -0.12, main.rig.sun_dir.y)
	var at_once: bool = _resumes != main.resumes or main.quality.covered; _resumes = main.resumes      # after a start or a jump nobody has seen it otherwise
	_n += 1; if _n <= FIRST: _reach = 1.0; occlusion = 1.0; _resumes = -1; return
	_reach = want if at_once else move_toward(_reach, want, d / 3.0)
	occlusion = minf(dark, 1.0 - bare) if at_once else move_toward(occlusion, minf(dark, 1.0 - bare), d / 3.0)

func wet() -> float: return float((main.weather_fixed if not main.weather_fixed.is_empty() else main.director.weather()).get("wetness", 0.0))

func _lamps(lamps: Node3D, few: bool) -> void:
	if lamps._pool.is_empty(): _is.erase("lamps"); return
	if not few: lamps._pool.append_array(_spare); _spare.clear()
	while few and lamps._pool.size() > LAMPS: var l: SpotLight3D = lamps._pool.pop_back(); l.visible = false; _spare.append(l)
	lamps._tick = 0
