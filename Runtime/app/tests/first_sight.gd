extends SceneTree
## Does a thing that appears get a false movement vector in its first picture (core/first_sight.gd)? Needs the real renderer: Tools/draw --path Runtime/app -s tests/first_sight.gd
## Four ways to appear, each without and with the watch. Without it the fault must show, or the watch is no longer needed.
class Eye extends CompositorEffect:
	var vectors := PackedByteArray(); var _pipe: RID; var _sh: RID; var _smp: RID; var _to: RID
	const COPY := "#version 450\nlayout(local_size_x = 8, local_size_y = 8) in; layout(set = 0, binding = 0) uniform sampler2D from; layout(rg32f, set = 0, binding = 1) uniform restrict writeonly image2D to;\nvoid main() { ivec2 p = ivec2(gl_GlobalInvocationID.xy); if (all(lessThan(p, imageSize(to)))) imageStore(to, p, vec4(texelFetch(from, p, 0).rg, 0., 0.)); }"
	func _init() -> void: effect_callback_type = EFFECT_CALLBACK_TYPE_POST_OPAQUE; needs_motion_vectors = true
	func _render_callback(_t: int, d: RenderData) -> void:
		var b: RenderSceneBuffersRD = d.get_render_scene_buffers(); var rd := RenderingServer.get_rendering_device(); var z := b.get_internal_size()
		if not _pipe.is_valid():
			var s := RDShaderSource.new(); s.source_compute = COPY; _sh = rd.shader_create_from_spirv(rd.shader_compile_spirv_from_source(s)); _pipe = rd.compute_pipeline_create(_sh); _smp = rd.sampler_create(RDSamplerState.new())
			var f := RDTextureFormat.new(); f.width = z.x; f.height = z.y; f.format = RenderingDevice.DATA_FORMAT_R32G32_SFLOAT; f.usage_bits = RenderingDevice.TEXTURE_USAGE_STORAGE_BIT | RenderingDevice.TEXTURE_USAGE_CAN_COPY_FROM_BIT; _to = rd.texture_create(f, RDTextureView.new())
		var u0 := RDUniform.new(); u0.uniform_type = RenderingDevice.UNIFORM_TYPE_SAMPLER_WITH_TEXTURE; u0.binding = 0; u0.add_id(_smp); u0.add_id(b.get_velocity_texture()); var u1 := RDUniform.new(); u1.uniform_type = RenderingDevice.UNIFORM_TYPE_IMAGE; u1.binding = 1; u1.add_id(_to)
		var l := rd.compute_list_begin(); rd.compute_list_bind_compute_pipeline(l, _pipe); rd.compute_list_bind_uniform_set(l, UniformSetCacheRD.get_cache(_sh, 0, [u0, u1]), 0); rd.compute_list_dispatch(l, (z.x + 7) / 8, (z.y + 7) / 8, 1); rd.compute_list_end(); vectors = rd.texture_get_data(_to, 0)
const AT := Vector3(-256, 0, -30); var eye := Eye.new(); var bad := 0; var First: GDScript = load("res://core/first_sight.gd")
func _init() -> void: _run.call_deferred()
func _box() -> MeshInstance3D: var m := MeshInstance3D.new(); var b := BoxMesh.new(); b.size = Vector3(8, 8, 8); m.mesh = b; m.position = Vector3(256, 0, 0); return m
## Pixels that moved by more than one, in the picture that is drawn now
func _thrown() -> int:
	await RenderingServer.frame_post_draw; var v := eye.vectors.to_float32_array(); var n := 0; var z := root.size
	for i in range(0, v.size(), 2): if absf(v[i]) * z.x > 1.0 or absf(v[i + 1]) * z.y > 1.0: n += 1
	return n
func _run() -> void:
	root.size = Vector2i(160, 96); root.use_taa = false; root.scaling_3d_mode = Viewport.SCALING_3D_MODE_BILINEAR; var cam := Camera3D.new(); root.add_child(cam); cam.current = true; var c := Compositor.new(); c.compositor_effects = [eye] as Array[CompositorEffect]; cam.compositor = c
	for on in [false, true]:
		if on: First.watch(self)
		var got := {}; var field := Node3D.new(); field.position = AT; root.add_child(field); for i in 2: await RenderingServer.frame_post_draw
		var a := _box(); field.add_child(a); got["new"] = await _thrown(); got["the picture after"] = await _thrown(); a.free()
		var b := _box(); b.visible = false; field.add_child(b); for i in 3: await RenderingServer.frame_post_draw
		b.visible = true; got["made hidden, then shown"] = await _thrown(); await _thrown()
		b.visible = false; field.position += Vector3(0, 0, -300); for i in 2: await RenderingServer.frame_post_draw
		field.position = AT + Vector3(0, 0, -5); b.visible = true; got["moved while hidden"] = await _thrown(); await _thrown()
		field.visible = false; await RenderingServer.frame_post_draw; field.position = AT; field.visible = true; got["its parent hidden"] = await _thrown(); await _thrown(); field.position += Vector3(4, 0, 0); got["really moving"] = await _thrown(); field.free()
		for k: String in got:
			var fault: bool = got[k] > 0; var want: bool = k == "really moving" or not on and k != "the picture after"; if fault != want: bad += 1
			print("%s %s, %s: %d of %d pixels thrown" % ["ok  " if fault == want else "FAIL", "with the watch" if on else "without", k, got[k], root.size.x * root.size.y])
	print("P992 first sight: %d wrong" % bad); quit(1 if bad else 0)
