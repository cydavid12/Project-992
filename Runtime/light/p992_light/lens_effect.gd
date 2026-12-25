@tool
class_name P992LensEffect
extends CompositorEffect
## Shutter blur per object, white balance and film response, in scene light. Owned by P992Light.
## Runs before the engine's temporal anti-aliasing, which also smooths the blur's noise.
var shutter := 0.5            ## share of the frame gap the shutter stays open; 0 switches the blur off
var samples := 12
var film := 1.0
var film_stops := 0.0
var colour := 1.15            ## colour strength of the finished picture; 1 = raw file, phones about 1.3
var balance := Vector3.ONE
var shaft_samples := 0          ## 0: the half-resolution pass is not dispatched
var shaft_gain := 0.0           ## 0: no shaft reads in the lens pass
var haze_road := 0.0            ## pixels at 1440p; 0 keeps the original fetch
var haze_exh := 0.0
var fx_time := 0.0
var sun_dir := Vector3.ZERO
var plume_on := false
var idle := 0.0
var plume_a := Vector3.ZERO
var plume_b := Vector3.ZERO
var sun_uv := Vector2(-1, -1)   ## where the sun fell this frame; outside 0..1 is allowed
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
		for r in [_near, _lin, _ubo, _black]:
			if r.is_valid(): _rd.free_rid(r)

func _u(type: int, b: int, ids: Array) -> RDUniform:
	var u := RDUniform.new()
	u.uniform_type = type; u.binding = b
	for i in ids: u.add_id(i)
	return u

func _run(key: String, us: Array, pc: PackedFloat32Array, size: Vector2i) -> void:
	var cl := _rd.compute_list_begin()
	_rd.compute_list_bind_compute_pipeline(cl, _p[key])
	_rd.compute_list_bind_uniform_set(cl, UniformSetCacheRD.get_cache(_s[key], 0, us), 0)
	_rd.compute_list_set_push_constant(cl, pc.to_byte_array(), pc.size() * 4)
	_rd.compute_list_dispatch(cl, ceili(size.x / 8.0), ceili(size.y / 8.0), 1)
	_rd.compute_list_end()

func _render_callback(_t: int, data: RenderData) -> void:
	if _p.is_empty():
		_rd = RenderingServer.get_rendering_device()
		var bad := ""
		for k in ["lens_tiles", "lens", "shafts"]:
			var f: RDShaderFile = load((get_script() as Script).resource_path.get_base_dir().path_join("shaders/%s.glsl" % k))
			var sp: RDShaderSPIRV = f.get_spirv() if f else null
			if sp == null or sp.compile_error_compute != "":
				bad = "%s: %s" % [k, sp.compile_error_compute if sp else "not imported"]
				print("P992 lens " + bad)
				break
			_s[k] = _rd.shader_create_from_spirv(sp, "p992_" + k)
			_p[k] = _rd.compute_pipeline_create(_s[k])
		if bad != "":
			push_error("P992 lens " + bad)
			for k in _s: _rd.free_rid(_s[k])
			_s.clear(); _p.clear()
			return
		_near = _rd.sampler_create(RDSamplerState.new())
		var lin := RDSamplerState.new()
		lin.min_filter = RenderingDevice.SAMPLER_FILTER_LINEAR
		lin.mag_filter = RenderingDevice.SAMPLER_FILTER_LINEAR
		_lin = _rd.sampler_create(lin)
		_ubo = _rd.uniform_buffer_create(176)
		var fmt := RDTextureFormat.new()
		fmt.format = RenderingDevice.DATA_FORMAT_R16G16B16A16_SFLOAT
		fmt.width = 1; fmt.height = 1
		fmt.usage_bits = RenderingDevice.TEXTURE_USAGE_SAMPLING_BIT | RenderingDevice.TEXTURE_USAGE_STORAGE_BIT | RenderingDevice.TEXTURE_USAGE_CAN_COPY_FROM_BIT | RenderingDevice.TEXTURE_USAGE_CAN_COPY_TO_BIT
		_black = _rd.texture_create(fmt, RDTextureView.new())
		_rd.texture_clear(_black, Color(0, 0, 0, 0), 0, 1, 0, 1)
	var b: RenderSceneBuffersRD = data.get_render_scene_buffers()
	var s: RenderSceneDataRD = data.get_render_scene_data()
	var size := b.get_internal_size()
	if size.x == 0: return
	var use := RenderingDevice.TEXTURE_USAGE_STORAGE_BIT | RenderingDevice.TEXTURE_USAGE_SAMPLING_BIT
	var tiles := Vector2i(ceili(size.x / 16.0), ceili(size.y / 16.0))
	b.create_texture("p992", "tiles", RenderingDevice.DATA_FORMAT_R16G16_SFLOAT, use, RenderingDevice.TEXTURE_SAMPLES_1, tiles, 1, 1, true, false)
	b.create_texture("p992", "tmp", RenderingDevice.DATA_FORMAT_R16G16B16A16_SFLOAT, use, RenderingDevice.TEXTURE_SAMPLES_1, size, 1, 1, true, false)
	var cam := s.get_cam_transform()
	var now := s.get_view_projection(0) * Projection(cam.affine_inverse())
	var m := (_last if _has_last else now) * now.inverse()
	_last = now; _has_last = true; _n += 1
	var ahead := 0.0
	sun_uv = Vector2(-1, -1)
	var lz := (cam.basis.inverse() * sun_dir).z
	# get_view_projection is the camera-space projection. `now` already multiplies the view, so it takes a world point.
	# A world point fed to the projection alone has w ≈ −world.z, which failed the in-front test whenever the sun was south.
	if sun_dir.length_squared() > 0.5 and lz < -0.02:
		var p4 := Vector4(cam.origin.x, cam.origin.y, cam.origin.z, 1.0) + Vector4(sun_dir.x, sun_dir.y, sun_dir.z, 0.0) * 400.0
		var clip := Vector4(Vector4(now[0].x, now[1].x, now[2].x, now[3].x).dot(p4), Vector4(now[0].y, now[1].y, now[2].y, now[3].y).dot(p4), Vector4(now[0].z, now[1].z, now[2].z, now[3].z).dot(p4), Vector4(now[0].w, now[1].w, now[2].w, now[3].w).dot(p4))
		if absf(clip.w) > 1e-3:
			sun_uv = Vector2(clip.x, clip.y) / clip.w * 0.5 + Vector2(0.5, 0.5)
			ahead = 1.0
	var half := Vector2i(0, 0)
	var run_shaft := shaft_gain > 0.0 and shaft_samples > 0 and ahead > 0.5
	if run_shaft:
		half = Vector2i(ceili(size.x / 2.0), ceili(size.y / 2.0))
		b.create_texture("p992", "shaft", RenderingDevice.DATA_FORMAT_R16G16B16A16_SFLOAT, use, RenderingDevice.TEXTURE_SAMPLES_1, half, 1, 1, true, false)
	var inv := s.get_view_projection(0).inverse()
	var to_world := Projection(Transform3D(cam.basis, Vector3.ZERO)) * inv   # same clip-to-world as the air pass
	var buf := PackedFloat32Array()
	buf.resize(44)
	var col_i := 0
	for c in 4:
		buf[col_i] = to_world[c].x; buf[col_i + 1] = to_world[c].y; buf[col_i + 2] = to_world[c].z; buf[col_i + 3] = to_world[c].w; col_i += 4
	buf[16] = sun_uv.x; buf[17] = sun_uv.y; buf[18] = ahead; buf[19] = shaft_samples
	buf[23] = shaft_gain if run_shaft else 0.0
	var exh: float = haze_exh * idle if plume_on else 0.0   # idle is known only after the car is posed, later than the rig's update
	buf[24] = haze_road; buf[25] = fx_time; buf[26] = exh
	var rad := 0.16 if exh > 0.0 else 0.0
	buf[28] = plume_a.x; buf[29] = plume_a.y; buf[30] = plume_a.z; buf[31] = rad
	buf[32] = plume_b.x; buf[33] = plume_b.y; buf[34] = plume_b.z; buf[35] = 0.62 if rad > 0.0 else 0.0
	buf[36] = cam.origin.x; buf[37] = cam.origin.y; buf[38] = cam.origin.z
	buf[40] = size.x; buf[41] = size.y; buf[42] = half.x; buf[43] = half.y
	_rd.buffer_update(_ubo, 0, 176, buf.to_byte_array())
	var pc := PackedFloat32Array()
	for i in 4: pc.append_array([m[i].x, m[i].y, m[i].z, m[i].w])
	pc.append_array([size.x, size.y, shutter if _n > 2 else 0.0, 0, balance.x, balance.y, balance.z, film, film_stops, _n % 64, samples, colour])
	var ST := RenderingDevice.UNIFORM_TYPE_SAMPLER_WITH_TEXTURE
	var IM := RenderingDevice.UNIFORM_TYPE_IMAGE
	var vel := b.get_velocity_texture()
	if not vel.is_valid(): return
	var tt := b.get_texture("p992", "tiles")
	var tmp := b.get_texture("p992", "tmp")
	var col := b.get_color_layer(0)
	var depth := b.get_depth_layer(0)
	var sh := b.get_texture("p992", "shaft") if run_shaft else _black
	var base := [_u(ST, 0, [_near, vel]), _u(ST, 1, [_near, depth])]
	if run_shaft:
		var us := [_u(ST, 0, [_near, depth]), _u(ST, 1, [_near, col]), _u(IM, 2, [sh]), _u(RenderingDevice.UNIFORM_TYPE_UNIFORM_BUFFER, 3, [_ubo])]
		var cl := _rd.compute_list_begin()
		_rd.compute_list_bind_compute_pipeline(cl, _p["shafts"])
		_rd.compute_list_bind_uniform_set(cl, UniformSetCacheRD.get_cache(_s["shafts"], 0, us), 0)
		_rd.compute_list_dispatch(cl, ceili(half.x / 8.0), ceili(half.y / 8.0), 1)
		_rd.compute_list_end()
	_run("lens_tiles", base + [_u(IM, 2, [tt])], pc, tiles)
	var ub := _u(RenderingDevice.UNIFORM_TYPE_UNIFORM_BUFFER, 5, [_ubo])
	var shu := _u(ST, 6, [_lin, sh])
	_run("lens", base + [_u(ST, 2, [_near, tt]), _u(ST, 3, [_near, col]), _u(IM, 4, [tmp]), ub, shu, _u(ST, 7, [_lin, col])], pc, size)
	pc[27] = -1.0
	_run("lens", base + [_u(ST, 2, [_near, tt]), _u(ST, 3, [_near, tmp]), _u(IM, 4, [col]), ub, shu, _u(ST, 7, [_lin, tmp])], pc, size)
