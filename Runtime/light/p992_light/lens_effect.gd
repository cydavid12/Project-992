@tool
class_name P992LensEffect
extends CompositorEffect
## Shutter blur per object, sun shafts, heat haze, white balance, film response and vignette, in scene light. Owned by P992Light.
## Runs before the engine's temporal anti-aliasing, which also smooths the blur's noise. Every pixel is written once; only tiles that move or lie in the haze
## are drawn a second time (lens_blur). Costs: Runtime/light/SHARP.md.
var shutter := 0.5            ## share of the frame gap the shutter stays open; 0 switches the blur off
var show_velocity := false    ## test only: paint the engine's velocity buffer instead of the picture (white: the engine wrote none)
var samples := 10             ## most reads along a blur; short blurs take fewer
var film := 1.0
var film_stops := 0.0
var colour := 1.15            ## colour strength of the finished picture; 1 = raw file, phones about 1.3
var balance := Vector3.ONE
var vignette := 0.0           ## light lost in the corners; 0 while the finish layer over the picture does it (core/speed_plan.gd)
var shaft_samples := 0        ## 0: the half-size pass is not run
var shaft_gain := 0.0
var haze_road := 0.0          ## how far hot air bends the far road, in pixels at 1440p; 0 = off
var fx_time := 0.0
var sun_dir := Vector3.ZERO
var sun_uv := Vector2(-1, -1) ## where the sun fell this frame; may lie outside 0..1
const HAZE_FROM := 60.0
const SHADERS := ["lens_tiles", "lens_blur", "lens", "shafts"]
var _rd: RenderingDevice
var _s := {}
var _p := {}
var _near: RID
var _lin: RID
var _ubo: RID
var _black: RID
var _last := Projection()
var _has_last := false
var _n := 0

func _init() -> void:
	effect_callback_type = EFFECT_CALLBACK_TYPE_POST_TRANSPARENT
	needs_motion_vectors = true
	access_resolved_color = true
	access_resolved_depth = true

func _notification(what: int) -> void:
	if what == NOTIFICATION_PREDELETE and _rd:
		for k in _s: _rd.free_rid(_s[k])
		for r in [_near, _lin, _ubo, _black]: if r.is_valid(): _rd.free_rid(r)

func _u(type: int, b: int, ids: Array) -> RDUniform:
	var u := RDUniform.new()
	u.uniform_type = type; u.binding = b
	for i in ids: u.add_id(i)
	return u

func _run(key: String, us: Array, pc: PackedFloat32Array, size: Vector2i) -> void:
	var cl := _rd.compute_list_begin()
	_rd.compute_list_bind_compute_pipeline(cl, _p[key])
	_rd.compute_list_bind_uniform_set(cl, UniformSetCacheRD.get_cache(_s[key], 0, us), 0)
	if not pc.is_empty(): _rd.compute_list_set_push_constant(cl, pc.to_byte_array(), pc.size() * 4)
	_rd.compute_list_dispatch(cl, ceili(size.x / 8.0), ceili(size.y / 8.0), 1)
	_rd.compute_list_end()

func _setup() -> void:
	_rd = RenderingServer.get_rendering_device()
	for k: String in SHADERS:
		var f: RDShaderFile = load((get_script() as Script).resource_path.get_base_dir().path_join("shaders/%s.glsl" % k))
		_s[k] = _rd.shader_create_from_spirv(f.get_spirv(), "p992_" + k)
		_p[k] = _rd.compute_pipeline_create(_s[k])
	_near = _rd.sampler_create(RDSamplerState.new())
	var lin := RDSamplerState.new()
	lin.min_filter = RenderingDevice.SAMPLER_FILTER_LINEAR; lin.mag_filter = RenderingDevice.SAMPLER_FILTER_LINEAR
	_lin = _rd.sampler_create(lin)
	_ubo = _rd.uniform_buffer_create(128)
	var one := RDTextureFormat.new()
	one.format = RenderingDevice.DATA_FORMAT_R16G16B16A16_SFLOAT
	one.usage_bits = RenderingDevice.TEXTURE_USAGE_SAMPLING_BIT | RenderingDevice.TEXTURE_USAGE_CAN_COPY_TO_BIT
	_black = _rd.texture_create(one, RDTextureView.new())
	_rd.texture_clear(_black, Color(0, 0, 0, 0), 0, 1, 0, 1)

func _render_callback(_t: int, data: RenderData) -> void:
	if _p.is_empty(): _setup()
	var b: RenderSceneBuffersRD = data.get_render_scene_buffers()
	var s: RenderSceneDataRD = data.get_render_scene_data()
	var size := b.get_internal_size()
	var vel := b.get_velocity_texture()
	if size.x == 0 or not vel.is_valid(): return
	var use := RenderingDevice.TEXTURE_USAGE_STORAGE_BIT | RenderingDevice.TEXTURE_USAGE_SAMPLING_BIT
	var F := RenderingDevice.DATA_FORMAT_R16G16B16A16_SFLOAT
	var ST := RenderingDevice.UNIFORM_TYPE_SAMPLER_WITH_TEXTURE
	var IM := RenderingDevice.UNIFORM_TYPE_IMAGE
	var tiles := Vector2i(ceili(size.x / 16.0), ceili(size.y / 16.0))
	var half := Vector2i(ceili(size.x / 2.0), ceili(size.y / 2.0))
	var cam := s.get_cam_transform()
	var proj := s.get_view_projection(0)
	var now := proj * Projection(cam.affine_inverse())
	var m := (_last if _has_last else now) * now.inverse()
	_last = now; _has_last = true; _n += 1
	var open := shutter if _n > 2 else 0.0
	# The sun on the picture. A point far along its direction, through the same matrix as everything else.
	var ahead := sun_dir.length_squared() > 0.5 and (cam.basis.inverse() * sun_dir).z < -0.02
	sun_uv = Vector2(-1, -1)
	if ahead:
		var q := now * Vector4(cam.origin.x + sun_dir.x * 400.0, cam.origin.y + sun_dir.y * 400.0, cam.origin.z + sun_dir.z * 400.0, 1.0)
		sun_uv = Vector2(q.x, q.y) / q.w * 0.5 + Vector2(0.5, 0.5)
	var rays := ahead and shaft_gain > 0.0 and shaft_samples > 0
	var to_world := Projection(Transform3D(cam.basis, Vector3.ZERO)) * proj.inverse()     # as the air pass: direction and distance from the eye
	var buf := PackedFloat32Array()
	for i in 4: buf.append_array([to_world[i].x, to_world[i].y, to_world[i].z, to_world[i].w])
	buf.append_array([sun_uv.x, sun_uv.y, 1.0 if ahead else 0.0, shaft_samples, vignette, 0, 0, shaft_gain if rays else 0.0, haze_road, fx_time, 0, 0, size.x, size.y, half.x, half.y])
	_rd.buffer_update(_ubo, 0, 128, buf.to_byte_array())
	var pc := PackedFloat32Array()
	for i in 4: pc.append_array([m[i].x, m[i].y, m[i].z, m[i].w])
	pc.append_array([size.x, size.y, open, 0.0, balance.x, balance.y, balance.z, film, film_stops, _n % 64, samples, colour])
	for t: Array in [["near", tiles], ["tiles", tiles], ["tmp", size]] + ([["shaft", half]] if rays else []):
		b.create_texture("p992", t[0], F, use, RenderingDevice.TEXTURE_SAMPLES_1, t[1], 1, 1, true, false)
	var col := b.get_color_layer(0)
	var depth := _u(ST, 1, [_near, b.get_depth_layer(0)])
	var air := _u(RenderingDevice.UNIFORM_TYPE_UNIFORM_BUFFER, 5, [_ubo])
	var near := b.get_texture("p992", "near"); var around := b.get_texture("p992", "tiles"); var tmp := b.get_texture("p992", "tmp")
	var v := _u(ST, 0, [_near, vel]); var tile := _u(ST, 2, [_near, around])
	var sh := _black
	if rays:
		sh = b.get_texture("p992", "shaft")
		_run("shafts", [_u(ST, 0, [_near, b.get_depth_layer(0)]), _u(ST, 1, [_near, col]), _u(IM, 2, [sh]), _u(RenderingDevice.UNIFORM_TYPE_UNIFORM_BUFFER, 3, [_ubo])], PackedFloat32Array(), half)
	var pt := pc.duplicate()
	var far_z := proj * Vector4(0, 0, -HAZE_FROM, 1)
	pt[27] = far_z.z / far_z.w if haze_road > 0.0 else 0.0
	_run("lens_tiles", [v, depth, _u(IM, 2, [near])], pt, tiles)
	pt[19] = 1.0
	_run("lens_tiles", [_u(ST, 0, [_near, near]), depth, _u(IM, 2, [around])], pt, tiles)
	if open > 0.0 or haze_road > 0.0: _run("lens_blur", [v, depth, tile, _u(ST, 3, [_lin, col]), _u(IM, 4, [tmp]), air], pc, size)
	pc[19] = 1.0 if show_velocity else 0.0
	_run("lens", [v, depth, tile, _u(ST, 3, [_near, tmp]), _u(IM, 4, [col]), air, _u(ST, 6, [_near, sh])], pc, size)
