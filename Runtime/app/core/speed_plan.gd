extends Node
## What the picture does without to be fast. Each cut is a property, so --profile can turn each one round (core/profile.gd, SPEED) and prove it. Which are on: ON, per preset.
##   no_dof         no depth of field. Nobody asked for any: the light rig exposes through Godot's physical camera, whose focus stands at 10 m by default,
##                  so all nearer than 5.2 m (the tail of the Porsche) and beyond 155 m was blurred, at full screen size
##   light_finish   by day there is no finish pass over the full screen at all: the lens makes the vignette in the pass it draws anyway, and the grain (0.7 of 255 steps)
##                  gives way to the engine's own dither of the same size; after dark the pass stays, because it takes out the dark specks before lit windows
##   plain_glow     the glare is enlarged with one texture read a level instead of four
##   no_contact     no contact shadows (SSCS): a march at every pixel for the last centimetres under things
##   dry_ssr        screen-space reflections only on wet streets; dry ones keep the reflection probes
##   fewer_lamps    20 real street lamps instead of 28 on dry streets; the drawn pools of light take over nearer (on wet ones the real lamps glint, so all stay)
##   far_plain      beyond PLAIN metres simpler road, ground, wall and leaf shaders. Needs patches/streets_plain.patch and nature_plain.patch; without them it does nothing
##   once           road, ground and facade read no texture and work out no room whose share is exactly 0: the same picture. Needs patches/streets_plain.patch and worldgen_once.patch
##   fewer_leaves   plants change to their coarser models a quarter nearer
const CUTS := ["no_dof", "light_finish", "plain_glow", "no_contact", "dry_ssr", "fewer_lamps", "far_plain", "once", "fewer_leaves"]
## Off everywhere, because the loss can be seen: dry_ssr (paint of the Porsche, bay by day), fewer_leaves (crowns change shape).
const ON := {
	"battery": ["no_dof", "light_finish", "plain_glow", "no_contact", "fewer_lamps", "far_plain", "once"],
	"balanced": ["no_dof", "light_finish", "plain_glow", "no_contact", "fewer_lamps", "far_plain", "once"],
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
var _for := ""; var _is := {}; var _spare: Array[SpotLight3D] = []

func _ready() -> void: process_priority = 61

func _process(_d: float) -> void:
	if main.get("director") == null: return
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
	var rig: Node3D = main.rig; var rs := RenderingServer
	if _new("dof", no_dof):
		rig.attributes.frustum_focus_distance = rig.attributes.frustum_focus_distance      # writes the engine's own depth of field again
		if no_dof: rs.camera_attributes_set_dof_blur(rig.attributes.get_rid(), false, 10.0, -1.0, false, 10.0, -1.0, 0.0)
	var plain: bool = light_finish and rig.lamp_level <= 0.0
	var corner: Variant = rig.finish.get_shader_parameter("vignette"); rig.lens.vignette = (0.17 if corner == null else float(corner)) if plain else 0.0
	if _new("finish", plain): rig.overlay.visible = not plain
	if _new("glow", plain_glow): rs.environment_glow_set_use_bicubic_upscale(not plain_glow)
	var contact: bool = main.preset.contact and not no_contact
	if _new("contact", contact): rig.sun.shadow_contact_shadows_allow = contact; rig.moon.shadow_contact_shadows_allow = contact
	var ssr: bool = P992Presets.TABLE[rig.quality].ssr > 0 and not (dry_ssr and rig._w.get("rain", 0.0) <= 0.0 and wet() < 0.05)
	if _new("ssr", ssr): rig.env.ssr_enabled = ssr
	var few: bool = fewer_lamps and wet() < 0.05
	if _new("lamps", few): _lamps(rig.lamps, few)
	if _new("plain", far_plain): rs.global_shader_parameter_set("p992_plain", PLAIN if far_plain else NEVER)
	if _new("once", once): rs.global_shader_parameter_set("p992_once", 1.0 if once else 0.0)
	if _new("leaves", fewer_leaves):
		var q := Presets.nature_detail(main.preset_name) * (0.75 if fewer_leaves else 1.0)
		if main.nature: main.nature.set_quality(q)

func wet() -> float: return float((main.weather_fixed if not main.weather_fixed.is_empty() else main.director.weather()).get("wetness", 0.0))

func _lamps(lamps: Node3D, few: bool) -> void:
	if lamps._pool.is_empty(): _is.erase("lamps"); return
	if not few: lamps._pool.append_array(_spare); _spare.clear()
	while few and lamps._pool.size() > LAMPS: var l: SpotLight3D = lamps._pool.pop_back(); l.visible = false; _spare.append(l)
	lamps._tick = 0
