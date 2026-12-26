class_name P992ProbeDepth
extends CompositorEffect
## Reads how far the houses stand from a probe out of its own picture: one dispatch of 512 depth reads a face, 64 bytes back without waiting.
const NEAR := 0.05
var far := 220.0
var up := false              ## the face that looks at the sky
var wall := -1.0             ## metres to what fills the view, -1 while the answer is on its way
var _rd: RenderingDevice
var _s: RID
var _p: RID
var _smp: RID
var _buf: RID

func _init() -> void:
	effect_callback_type = EFFECT_CALLBACK_TYPE_POST_SKY
	access_resolved_depth = true

func _notification(what: int) -> void:
	if what == NOTIFICATION_PREDELETE and _rd:
		for r in [_s, _smp, _buf]: if r.is_valid(): _rd.free_rid(r)

func _render_callback(_t: int, data: RenderData) -> void:
	if not _p.is_valid():
		_rd = RenderingServer.get_rendering_device()
		if _rd == null: return
		var f: RDShaderFile = load((get_script() as Script).resource_path.get_base_dir().path_join("shaders/probe_depth.glsl"))
		_s = _rd.shader_create_from_spirv(f.get_spirv(), "p992_probe_depth"); _p = _rd.compute_pipeline_create(_s)
		_smp = _rd.sampler_create(RDSamplerState.new()); _buf = _rd.storage_buffer_create(64)
	var b: RenderSceneBuffersRD = data.get_render_scene_buffers()
	if b == null: return
	var depth := b.get_depth_texture()
	if not depth.is_valid(): return
	var none := PackedByteArray(); none.resize(64); _rd.buffer_update(_buf, 0, 64, none)
	var u0 := RDUniform.new(); u0.uniform_type = RenderingDevice.UNIFORM_TYPE_SAMPLER_WITH_TEXTURE; u0.binding = 0; u0.add_id(_smp); u0.add_id(depth)
	var u1 := RDUniform.new(); u1.uniform_type = RenderingDevice.UNIFORM_TYPE_STORAGE_BUFFER; u1.binding = 1; u1.add_id(_buf)
	# Level faces: from 3 to 25 degrees above the horizon, where walls are and cars are not. Up: the middle.
	var part := [0.3, 0.3, 0.4, 0.4] if up else [0.2, 0.265, 0.6, 0.21]
	var pc := PackedFloat32Array(part + [NEAR, far, 0.0, 0.0])
	var l := _rd.compute_list_begin()
	_rd.compute_list_bind_compute_pipeline(l, _p)
	_rd.compute_list_bind_uniform_set(l, UniformSetCacheRD.get_cache(_s, 0, [u0, u1]), 0)
	_rd.compute_list_set_push_constant(l, pc.to_byte_array(), 32)
	_rd.compute_list_dispatch(l, 4, 2, 1); _rd.compute_list_end()
	_rd.buffer_get_data_async(_buf, _got)

func _got(d: PackedByteArray) -> void:
	if d.size() == 64: wall = distance(d.to_int32_array())

## The distance that `share` of the view does not reach: a pole or a palm does not count as the wall, one gap between two houses does not open the street.
static func distance(n: PackedInt32Array, share := 0.4) -> float:
	var all := 0
	for k in n: all += k
	var sum := 0.0
	for i in n.size():
		if n[i] > 0 and sum + n[i] >= all * share:
			return 2.0 * pow(2.0, (i + (all * share - sum) / n[i]) / 2.3)
		sum += n[i]
	return 2.0 * pow(2.0, n.size() / 2.3)
