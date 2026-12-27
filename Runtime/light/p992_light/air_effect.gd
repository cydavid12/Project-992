@tool
class_name P992AirEffect
extends CompositorEffect
## Aerial perspective and cloud shade on everything already drawn. Owned by P992Light; do not add it by hand.
var gpu: P992AtmoGPU
var esun := Color(0, 0, 0, 1)   # klux on a square surface, a = shade at the camera in use
var seen := 1.0              ## how deep the sky is shown (P992Light.hour_look)
var esky := Color(0, 0, 0, 1)   # klux on level ground, a = kcd/m2 to picture value
var shade := 1.0
var bare := false                 # the engine makes no normals (core/speed_plan.gd, no_prepass): this pass works them out from the depth where it needs them
var sun_dir := Vector3.UP
var meter_on := false            # the light meter (shaders/meter.glsl), read back every METER_EVERY frames
var met := Vector3.ZERO          # its last answer: mean log2 kcd/m2 of the surfaces ahead, weight, points used
var met_n := 0                   # answers so far
const METER_EVERY := 4
var _mshader: RID
var _mpipe: RID
var _mbuf: RID
var _reading := false
var _asked := 0
var _tick := 0
const LOST := 240                # drawn frames after which an answer counts as lost: without this one lost answer held the exposure for the rest of the night
var _rd: RenderingDevice
var _shader: RID
var _pipe: RID
var _near: RID

func _init() -> void:
	effect_callback_type = EFFECT_CALLBACK_TYPE_POST_SKY
	needs_normal_roughness = true
	access_resolved_color = true
	access_resolved_depth = true

func _notification(what: int) -> void:
	if what == NOTIFICATION_PREDELETE and _rd:
		for r in [_shader, _near, _mshader, _mbuf]: if r.is_valid(): _rd.free_rid(r)

func _u(type: int, b: int, ids: Array) -> RDUniform:
	var u := RDUniform.new()
	u.uniform_type = type; u.binding = b
	for i in ids: u.add_id(i)
	return u

func _render_callback(_t: int, data: RenderData) -> void:
	if gpu == null or not gpu.ready: return
	if not _pipe.is_valid():
		_rd = RenderingServer.get_rendering_device()
		var f: RDShaderFile = load((get_script() as Script).resource_path.get_base_dir().path_join("shaders/aerial.glsl"))
		_shader = _rd.shader_create_from_spirv(f.get_spirv(), "p992_aerial")
		_pipe = _rd.compute_pipeline_create(_shader)
		_near = _rd.sampler_create(RDSamplerState.new())
	var b: RenderSceneBuffersRD = data.get_render_scene_buffers()
	var s: RenderSceneDataRD = data.get_render_scene_data()
	var size := b.get_internal_size()
	var plain := bare or not b.has_texture("forward_clustered", "normal_roughness")
	if size.x == 0: return
	var ST := RenderingDevice.UNIFORM_TYPE_SAMPLER_WITH_TEXTURE
	var set0 := UniformSetCacheRD.get_cache(_shader, 0, [_u(RenderingDevice.UNIFORM_TYPE_UNIFORM_BUFFER, 0, [gpu._ubo])])
	var set1 := UniformSetCacheRD.get_cache(_shader, 1, [_u(RenderingDevice.UNIFORM_TYPE_IMAGE, 0, [b.get_color_layer(0)]), _u(ST, 1, [_near, b.get_depth_layer(0)]),
		_u(ST, 2, [_near, b.get_depth_layer(0) if plain else b.get_texture("forward_clustered", "normal_roughness")]), _u(ST, 3, [gpu._samp_c, gpu._rid.shadow]), _u(ST, 4, [gpu._samp_w, gpu._rid.ap])])
	var cam := s.get_cam_transform()
	var inv := s.get_view_projection(0).inverse()
	var m := Projection(Transform3D(cam.basis, Vector3.ZERO)) * inv
	var sv := cam.basis.inverse() * sun_dir
	var pc := PackedFloat32Array()
	for i in 4: pc.append_array([m[i].x, m[i].y, m[i].z, m[i].w])
	_tick += 1
	if _reading and _tick - _asked > LOST: _reading = false
	if meter_on and not _reading and _tick % METER_EVERY == 0: _meter(b, pc.duplicate(), size)   # before the air is added: distance must not count as light
	pc.append_array([esun.r, esun.g, esun.b, esun.a, esky.r, esky.g, esky.b, esky.a, size.x, size.y, shade, 1.0 if plain else 0.0, sv.x, sv.y, sv.z, seen])
	var cl := _rd.compute_list_begin()
	_rd.compute_list_bind_compute_pipeline(cl, _pipe)
	_rd.compute_list_bind_uniform_set(cl, set0, 0)
	_rd.compute_list_bind_uniform_set(cl, set1, 1)
	_rd.compute_list_set_push_constant(cl, pc.to_byte_array(), pc.size() * 4)
	_rd.compute_list_dispatch(cl, ceili(size.x / 8.0), ceili(size.y / 8.0), 1)
	_rd.compute_list_end()

func _meter(b: RenderSceneBuffersRD, pc: PackedFloat32Array, size: Vector2i) -> void:
	if not _mpipe.is_valid():
		var f: RDShaderFile = load((get_script() as Script).resource_path.get_base_dir().path_join("shaders/meter.glsl"))
		_mshader = _rd.shader_create_from_spirv(f.get_spirv(), "p992_meter")
		_mpipe = _rd.compute_pipeline_create(_mshader)
		_mbuf = _rd.storage_buffer_create(16, PackedFloat32Array([0, 0, 0, 0]).to_byte_array())
	var ST := RenderingDevice.UNIFORM_TYPE_SAMPLER_WITH_TEXTURE
	pc.append_array([size.x, size.y, esky.a, 0])
	var us := UniformSetCacheRD.get_cache(_mshader, 0, [_u(ST, 0, [_near, b.get_color_layer(0)]), _u(ST, 1, [_near, b.get_depth_layer(0)]), _u(RenderingDevice.UNIFORM_TYPE_STORAGE_BUFFER, 2, [_mbuf])])
	var cl := _rd.compute_list_begin()
	_rd.compute_list_bind_compute_pipeline(cl, _mpipe)
	_rd.compute_list_bind_uniform_set(cl, us, 0)
	_rd.compute_list_set_push_constant(cl, pc.to_byte_array(), pc.size() * 4)
	_rd.compute_list_dispatch(cl, 1, 1, 1)
	_rd.compute_list_end()
	_asked = _tick
	_reading = _rd.buffer_get_data_async(_mbuf, _got) == OK

func _got(data: PackedByteArray) -> void:
	_reading = false
	var v := data.to_float32_array()
	if v.size() < 3: return
	if v[1] > 0.0 and is_finite(v[0]): met = Vector3(v[0] / v[1], v[1], v[2])
	else: met = Vector3.ZERO
	met_n += 1
