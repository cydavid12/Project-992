class_name P992ProbeEye
extends Node3D
## Takes the picture of a reflection probe one face a frame. Godot 4.8 draws all six faces of a probe in ONE frame (renderer_scene_cull.cpp, _render_reflection_probe_step):
## six pictures of the whole street with their sun shadows, a stutter every 30 m. So six small cameras take the faces in turn, and the engine's probe only photographs a box with these six pictures on it.
## The sky is left open: there the probe sees the engine's own sky as before.
const LAYER := 1 << 24               ## the box; no camera of the app sees it, because their masks end at layer 20
const SIZE := 256                    # the atlas of the project
const FAR := 220.0
const FACES := [[Vector3.LEFT, Vector3.UP], [Vector3.RIGHT, Vector3.UP], [Vector3.FORWARD, Vector3.UP], [Vector3.BACK, Vector3.UP], [Vector3.UP, Vector3.BACK], [Vector3.DOWN, Vector3.FORWARD]]
const S := 10.0                      # half the box in metres
const CODE := "shader_type spatial;
render_mode unshaded, cull_disabled, shadows_disabled, fog_disabled, blend_premul_alpha, depth_draw_never;
uniform sampler2D face : filter_linear, repeat_disable; uniform float gain = 1.0;
void fragment() { vec4 c = textureLod(face, UV, 0.0); ALBEDO = max(c.rgb, vec3(0.0)) * gain; ALPHA = clamp(c.a, 0.0, 1.0); PREMUL_ALPHA_FACTOR = 1.0; }"
var _views: Array[SubViewport] = []
var _cams: Array[Camera3D] = []
var _eyes: Array[P992ProbeDepth] = []
var _mats: Array[ShaderMaterial] = []
var _box: Node3D
var _env := Environment.new()
var _look: CameraAttributesPhysical
var _face := 99
var _wait := 0
var _at := Transform3D()
var _gain := 1.0
var _mask := 0xFFFFF

func _build() -> void:
	_env.tonemap_mode = Environment.TONE_MAPPER_LINEAR
	var sh := Shader.new(); sh.code = CODE
	var blind := DisplayServer.get_name() == "headless"
	_box = Node3D.new(); add_child(_box)
	for i in 6:
		var v := SubViewport.new(); v.name = "ProbeFace%d" % i; v.size = Vector2i(SIZE, SIZE); v.use_hdr_2d = true; v.transparent_bg = true; v.own_world_3d = false
		v.positional_shadow_atlas_size = 0; v.mesh_lod_threshold = 4.0; v.render_target_update_mode = SubViewport.UPDATE_DISABLED; v.gui_disable_input = true
		add_child(v); v.world_3d = get_viewport().find_world_3d()
		var c := Camera3D.new(); c.fov = 90.0; c.near = P992ProbeDepth.NEAR; c.far = FAR; c.environment = _env; c.compositor = Compositor.new(); v.add_child(c); c.current = true
		var e := P992ProbeDepth.new(); e.far = FAR; e.up = i == 4
		if i < 5 and not blind: c.compositor.compositor_effects = [e]
		var m := ShaderMaterial.new(); m.shader = sh; m.set_shader_parameter("face", v.get_texture())
		var q := QuadMesh.new(); q.size = Vector2(2.0 * S, 2.0 * S); q.material = m
		var n := MeshInstance3D.new(); n.mesh = q; n.layers = LAYER; n.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF; n.gi_mode = GeometryInstance3D.GI_MODE_DISABLED
		n.transform = Transform3D(Basis.looking_at(FACES[i][0], FACES[i][1]), FACES[i][0] * S); _box.add_child(n)
		_views.append(v); _cams.append(c); _eyes.append(e); _mats.append(m)

func busy() -> bool: return _face < 99

## Begin a picture: where and which way (forward = -z), and the render layers it shows.
func start(at: Transform3D, mask: int) -> void:
	if _views.is_empty(): _build()
	_at = at; _mask = mask; _face = 0; _wait = 0
	for e in _eyes: e.wall = -1.0
	_copy_light()

func stop() -> void: _face = 99

## The origin moved.
func moved(d: Vector3) -> void: _at.origin += d

## Once a frame. True when all six faces are drawn and measured: then call place().
func step() -> bool:
	if _face >= 99: return false
	if _face < 6:
		var c := _cams[_face]; c.cull_mask = _mask
		c.global_transform = _at * Transform3D(Basis.looking_at(FACES[_face][0], FACES[_face][1]), Vector3.ZERO)
		_views[_face].render_target_update_mode = SubViewport.UPDATE_ONCE
		_face += 1
		return false
	_wait += 1
	if _wait > 1 and (_wait > 6 or not _eyes.slice(0, 5).any(func(e: P992ProbeDepth) -> bool: return e.wall < 0.0)):
		_face = 99
		return true
	return false

## Puts the box where the picture was taken. The probe drawn next sees it. Returns metres to what stands left, right, ahead, behind, above; -1 unknown.
func place() -> PackedFloat32Array:
	_box.global_transform = _at
	var k := _exposure() / _gain
	for m in _mats: m.set_shader_parameter("gain", k)
	var w := PackedFloat32Array()
	for i in 5: w.append(_eyes[i].wall)
	return w

func _rig() -> Node:
	var p := get_parent()
	return p.get_parent() if p else null

func _exposure() -> float:
	var r := _rig()
	return maxf(r.kcd_to_picture(), 1e-9) if r and r.has_method("kcd_to_picture") else 1.0

## Sky light as the world has it, nothing that belongs to an eye; one exposure for all six faces.
func _copy_light() -> void:
	var w := get_viewport().find_world_3d(); var e: Environment = w.environment
	if e:
		for k in ["sky", "sky_custom_fov", "sky_rotation", "background_intensity", "background_energy_multiplier", "ambient_light_source", "ambient_light_color", "ambient_light_energy", "ambient_light_sky_contribution", "reflected_light_source"]: _env.set(k, e.get(k))
		_env.background_mode = Environment.BG_SKY
	var a := w.camera_attributes as CameraAttributesPhysical
	if a:
		if _look == null: _look = CameraAttributesPhysical.new()
		_look.exposure_aperture = a.exposure_aperture; _look.exposure_shutter_speed = a.exposure_shutter_speed; _look.exposure_sensitivity = a.exposure_sensitivity; _look.exposure_multiplier = a.exposure_multiplier
		RenderingServer.camera_attributes_set_dof_blur(_look.get_rid(), false, 10.0, 1.0, false, 10.0, 1.0, 0.0)
	# Handed to the server, not to the node: a Camera3D with physical attributes takes its opening angle from their 35 mm lens, 38 degrees instead of 90.
	for c in _cams: RenderingServer.camera_set_camera_attributes(c.get_camera_rid(), _look.get_rid() if a else RID())
	_gain = _exposure()
