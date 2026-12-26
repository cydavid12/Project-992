class_name P992AtmoGPU
extends RefCounted
## Compute passes of the sky on Godot's own rendering device. All `_r_` functions run on the render thread.
## Textures are handed to shaders through Texture2DRD/Texture3DRD, so nothing is read back except the cloud shade at the camera.

const DIR := "shaders/"
var sky_tex := Texture2DRD.new()
var trans_tex := Texture2DRD.new()
var shadow_tex := Texture2DRD.new()
var aerial_tex := Texture3DRD.new()
var cloud_tex: Array[Texture2DRD] = [Texture2DRD.new(), Texture2DRD.new(), Texture2DRD.new()]
var shade_at_camera := 1.0       ## share of direct sun that reaches the camera through the clouds, a few frames old
var map_size := Vector2i(4096, 1024)
var map_sizes: Array[Vector2i] = [map_size, map_size, map_size]   ## each cloud map changes size only when it is written anew, see resize_map
var ready := false
var failed := ""

var _rd: RenderingDevice
var _rid := {}
var _pipe := {}
var _shader := {}
var _sets := {}
var _ubo: RID
var _buf: RID
var _samp_w: RID   # wraps around in x, clamps in y
var _samp_c: RID
var _samp_r: RID
var _reading := false
var _asked := 0                  # frames drawn when the shade was asked for
const LOST := 240                # after so many more the answer counts as lost and is asked for again

func setup(size: Vector2i, shadow_res := 512) -> void:
	map_size = size
	map_sizes = [size, size, size]
	RenderingServer.call_on_render_thread(_r_setup.bind(size, shadow_res))

func _tex(name: String, fmt: int, size: Vector3i, d3 := false) -> void:
	var f := RDTextureFormat.new()
	f.format = fmt
	f.width = size.x; f.height = size.y; f.depth = size.z
	f.texture_type = RenderingDevice.TEXTURE_TYPE_3D if d3 else RenderingDevice.TEXTURE_TYPE_2D
	f.usage_bits = RenderingDevice.TEXTURE_USAGE_STORAGE_BIT | RenderingDevice.TEXTURE_USAGE_SAMPLING_BIT | RenderingDevice.TEXTURE_USAGE_CAN_COPY_FROM_BIT | RenderingDevice.TEXTURE_USAGE_CAN_COPY_TO_BIT
	_rid[name] = _rd.texture_create(f, RDTextureView.new())
	_rd.texture_clear(_rid[name], Color(0, 0, 0, 1), 0, 1, 0, 1)

func _sampler(rx: int, ry: int) -> RID:
	var s := RDSamplerState.new()
	s.min_filter = RenderingDevice.SAMPLER_FILTER_LINEAR; s.mag_filter = s.min_filter
	s.repeat_u = rx; s.repeat_v = ry; s.repeat_w = ry
	return _rd.sampler_create(s)

func _r_setup(size: Vector2i, shadow_res: int) -> void:
	_rd = RenderingServer.get_rendering_device()
	if _rd == null:
		failed = "no rendering device (headless or Compatibility renderer)"
		return
	var H := RenderingDevice.DATA_FORMAT_R16G16B16A16_SFLOAT
	_samp_w = _sampler(RenderingDevice.SAMPLER_REPEAT_MODE_REPEAT, RenderingDevice.SAMPLER_REPEAT_MODE_CLAMP_TO_EDGE)
	_samp_c = _sampler(RenderingDevice.SAMPLER_REPEAT_MODE_CLAMP_TO_EDGE, RenderingDevice.SAMPLER_REPEAT_MODE_CLAMP_TO_EDGE)
	_samp_r = _sampler(RenderingDevice.SAMPLER_REPEAT_MODE_REPEAT, RenderingDevice.SAMPLER_REPEAT_MODE_REPEAT)
	_tex("t", H, Vector3i(256, 64, 1)); _tex("m", H, Vector3i(64, 32, 1)); _tex("sky", H, Vector3i(256, 192, 1))
	_tex("ap", H, Vector3i(64, 40, 32), true)
	_tex("shape", RenderingDevice.DATA_FORMAT_R8G8B8A8_UNORM, Vector3i(128, 128, 128), true)
	_tex("detail", RenderingDevice.DATA_FORMAT_R8G8B8A8_UNORM, Vector3i(48, 48, 48), true)
	_tex("shadow", RenderingDevice.DATA_FORMAT_R16_SFLOAT, Vector3i(shadow_res, shadow_res, 1))
	for i in 3: _tex("c%d" % i, H, Vector3i(size.x, size.y, 1))
	_ubo = _rd.uniform_buffer_create(240)
	_buf = _rd.storage_buffer_create(16, PackedFloat32Array([1, 1, 1, 1]).to_byte_array())
	var here: String = (get_script() as Script).resource_path.get_base_dir().path_join(DIR)
	for n in ["transmittance", "multiscatter", "skyview", "aerial_lut", "noise", "clouds", "cloud_shadow"]:
		var file: RDShaderFile = load(here + n + ".glsl")
		var spirv := file.get_spirv() if file else null
		if spirv == null or spirv.compile_error_compute != "":
			failed = "%s: %s" % [n, spirv.compile_error_compute if spirv else "not imported"]
			push_error("P992 light, " + failed)
			return
		_shader[n] = _rd.shader_create_from_spirv(spirv, "p992_" + n)
		_pipe[n] = _rd.compute_pipeline_create(_shader[n])
	var T := [2, _samp_c, "t"]; var M := [3, _samp_c, "m"]; var S := [4, _samp_r, "shape"]; var D := [5, _samp_r, "detail"]
	_make("transmittance", "transmittance", "t", [])
	_make("multiscatter", "multiscatter", "m", [T])
	_make("skyview", "skyview", "sky", [T, M])
	_make("aerial_lut", "aerial_lut", "ap", [T, M])
	for i in 3: _make_clouds(i)
	_make("cloud_shadow", "cloud_shadow", "shadow", [S, D], _buf)
	_r_noise()
	sky_tex.texture_rd_rid = _rid.sky; trans_tex.texture_rd_rid = _rid.t; shadow_tex.texture_rd_rid = _rid.shadow; aerial_tex.texture_rd_rid = _rid.ap
	for i in 3: cloud_tex[i].texture_rd_rid = _rid["c%d" % i]
	ready = true

func _make_clouds(i: int) -> void:
	_make("clouds%d" % i, "clouds", "c%d" % i, [[2, _samp_c, "t"], [3, _samp_c, "m"], [4, _samp_r, "shape"], [5, _samp_r, "detail"], [6, _samp_w, "sky"]])

## Gives cloud map i the size of the present quality. Call it only for the map that is about to be written: nothing shows that one.
func resize_map(i: int) -> void:
	if not ready or map_sizes[i] == map_size: return
	map_sizes[i] = map_size
	RenderingServer.call_on_render_thread(_r_resize_map.bind(i, map_size))

func _r_resize_map(i: int, size: Vector2i) -> void:
	if not ready: return
	var old: RID = _rid["c%d" % i]
	_tex("c%d" % i, RenderingDevice.DATA_FORMAT_R16G16B16A16_SFLOAT, Vector3i(size.x, size.y, 1))
	cloud_tex[i].texture_rd_rid = _rid["c%d" % i]
	_rd.free_rid(old)          # its uniform set goes with it
	_make_clouds(i)

func _make(key: String, shader: String, dst: String, texs: Array, buf := RID()) -> void:
	var u: Array[RDUniform] = []
	var a := RDUniform.new()
	a.uniform_type = RenderingDevice.UNIFORM_TYPE_UNIFORM_BUFFER; a.binding = 0; a.add_id(_ubo); u.append(a)
	var b := RDUniform.new()
	b.uniform_type = RenderingDevice.UNIFORM_TYPE_IMAGE; b.binding = 1; b.add_id(_rid[dst]); u.append(b)
	for t in texs:
		var c := RDUniform.new()
		c.uniform_type = RenderingDevice.UNIFORM_TYPE_SAMPLER_WITH_TEXTURE; c.binding = t[0]; c.add_id(t[1]); c.add_id(_rid[t[2]]); u.append(c)
	if buf.is_valid():
		var d := RDUniform.new()
		d.uniform_type = RenderingDevice.UNIFORM_TYPE_STORAGE_BUFFER; d.binding = 6; d.add_id(buf); u.append(d)
	_sets[key] = _rd.uniform_set_create(u, _shader[shader], 0)

func _r_noise() -> void:
	for job in [["shape", 0.0, 128], ["detail", 1.0, 48]]:
		var b := RDUniform.new()
		b.uniform_type = RenderingDevice.UNIFORM_TYPE_IMAGE; b.binding = 0; b.add_id(_rid[job[0]])
		var us := _rd.uniform_set_create([b], _shader.noise, 0)
		var cl := _rd.compute_list_begin()
		_rd.compute_list_bind_compute_pipeline(cl, _pipe.noise)
		_rd.compute_list_bind_uniform_set(cl, us, 0)
		_rd.compute_list_set_push_constant(cl, PackedFloat32Array([job[1], 0, 0, 0]).to_byte_array(), 16)
		var g: int = job[2] / 4
		_rd.compute_list_dispatch(cl, g, g, g)
		_rd.compute_list_end()

func _r_run(key: String, x: int, y: int, z := 1) -> void:
	var cl := _rd.compute_list_begin()
	_rd.compute_list_bind_compute_pipeline(cl, _pipe[key.rstrip("0123456789")])
	_rd.compute_list_bind_uniform_set(cl, _sets[key], 0)
	_rd.compute_list_dispatch(cl, x, y, z)
	_rd.compute_list_end()

## One frame of work. `air` rebuilds the scattering tables, `target` is the cloud map being written (-1 none).
func frame(params: PackedFloat32Array, air: bool, sky: bool, shadow: bool, target: int) -> void:
	RenderingServer.call_on_render_thread(_r_frame.bind(params, air, sky, shadow, target))

func _r_frame(params: PackedFloat32Array, air: bool, sky: bool, shadow: bool, target: int) -> void:
	if not ready: return
	_rd.buffer_update(_ubo, 0, 240, params.to_byte_array())
	if air:
		_r_run("transmittance", 32, 8)
		_r_run("multiscatter", 8, 4)
	if sky:
		_r_run("skyview", 32, 24)
		_r_run("aerial_lut", 16, 10, 8)
	if shadow:
		var f := _rd.texture_get_format(_rid.shadow)
		_r_run("cloud_shadow", f.width / 8, f.height / 8)
		if not _reading or Engine.get_frames_drawn() - _asked > LOST:
			_asked = Engine.get_frames_drawn()
			_reading = _rd.buffer_get_data_async(_buf, _got) == OK
	if target >= 0:
		var side := int(round(sqrt(params[41])))
		_r_run("clouds%d" % target, ceili(params[44] / float(side * 8)), ceili(params[45] / float(side * 8)))

func _got(data: PackedByteArray) -> void:
	_reading = false
	if data.size() >= 4: shade_at_camera = data.to_float32_array()[0]

func free_all() -> void:
	RenderingServer.call_on_render_thread(_r_free)

func _r_free() -> void:
	ready = false
	if _rd == null: return
	for t in [sky_tex, trans_tex, shadow_tex, aerial_tex] + cloud_tex: t.texture_rd_rid = RID()
	for k in _rid: _rd.free_rid(_rid[k])          # sets that use them go with them
	for k in _shader: _rd.free_rid(_shader[k])    # and pipelines with their shader
	for r in [_ubo, _buf, _samp_w, _samp_c, _samp_r]: if r.is_valid(): _rd.free_rid(r)
