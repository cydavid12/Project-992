extends SceneTree
## Do plants flash? A drive of 300 m along a street of palms, oaks and hedges at 15 and at 30 m/s, one picture per 1/30 s, through the app's own loader (nature_world.gd). flash_measure.py counts the sudden changes.
##   Tools/draw --path Runtime/nature/test --script res://nature/tools/flash.gd -- <folder> [speeds=15,30] [size=480x270] [metres=300]
## In it: tiles arrive and leave (street of 1.5 km), every level changes, after 160 m the detail factor goes from 1 to 1.3 as the governor does it. Wind is off, so that nothing but the plants' own machinery changes them.
## It also reads the engine's movement vectors (what the upscaler and the motion blur follow): on a straight drive every one must point away from the vanishing point; pixels that do not are counted as thrown.
class Eye extends CompositorEffect:
	var vectors := PackedByteArray(); var form := RenderingDevice.DATA_FORMAT_R16G16_SFLOAT; var _pipe: RID; var _sh: RID; var _smp: RID; var _to: RID; var _size := Vector2i.ZERO
	const COPY := """#version 450
layout(local_size_x = 8, local_size_y = 8) in;
layout(set = 0, binding = 0) uniform sampler2D from; layout(rg16f, set = 0, binding = 1) uniform restrict writeonly image2D to;
void main() { ivec2 p = ivec2(gl_GlobalInvocationID.xy); if (all(lessThan(p, imageSize(to)))) imageStore(to, p, vec4(texelFetch(from, p, 0).rg, 0., 0.)); }"""
	func _init() -> void: effect_callback_type = EFFECT_CALLBACK_TYPE_POST_OPAQUE; needs_motion_vectors = true
	## The engine's own texture may not be read back: it is copied into one that may.
	func _render_callback(_t: int, d: RenderData) -> void:
		var b: RenderSceneBuffersRD = d.get_render_scene_buffers(); var rd := RenderingServer.get_rendering_device(); var v := b.get_velocity_texture(); var z := b.get_internal_size()
		if not _pipe.is_valid():
			var src := RDShaderSource.new(); src.source_compute = COPY; var sp := rd.shader_compile_spirv_from_source(src); if sp.compile_error_compute != "": push_error(sp.compile_error_compute); return
			_sh = rd.shader_create_from_spirv(sp); _pipe = rd.compute_pipeline_create(_sh); _smp = rd.sampler_create(RDSamplerState.new())
		if z != _size:
			var f := RDTextureFormat.new(); f.width = z.x; f.height = z.y; f.format = form; f.usage_bits = RenderingDevice.TEXTURE_USAGE_STORAGE_BIT | RenderingDevice.TEXTURE_USAGE_CAN_COPY_FROM_BIT; if _to.is_valid(): rd.free_rid(_to)
			_to = rd.texture_create(f, RDTextureView.new()); _size = z
		var u0 := RDUniform.new(); u0.uniform_type = RenderingDevice.UNIFORM_TYPE_SAMPLER_WITH_TEXTURE; u0.binding = 0; u0.add_id(_smp); u0.add_id(v)
		var u1 := RDUniform.new(); u1.uniform_type = RenderingDevice.UNIFORM_TYPE_IMAGE; u1.binding = 1; u1.add_id(_to)
		var set_ := UniformSetCacheRD.get_cache(_sh, 0, [u0, u1]); var l := rd.compute_list_begin(); rd.compute_list_bind_compute_pipeline(l, _pipe); rd.compute_list_bind_uniform_set(l, set_, 0); rd.compute_list_dispatch(l, (z.x + 7) / 8, (z.y + 7) / 8, 1); rd.compute_list_end()
		vectors = rd.texture_get_data(_to, 0)
func _init() -> void: _run.call_deferred()
## A small world as place.py writes it: tiles of 256 m along z
func _street(dir: String) -> void:
	DirAccess.make_dir_recursive_absolute(dir); var tiles := []; var im := Image.create_empty(256, 256, false, Image.FORMAT_RGBA8); var flat := PackedFloat32Array(); flat.resize(129 * 129)
	for j in range(-6, 1):
		for i in [-1, 0]:
			var P := {}; var z := j * 256. + 8.; while z < (j + 1) * 256.:
				var n := int(round(z / 16.)); var h := fposmod(n * .618, 1.); var v := posmod(n, 4); var lz := z - j * 256.
				if i == 0: P.get_or_add("palm_%s|%d" % [["coconut", "royal", "sabal"][posmod(n / 4, 3)], v], []).append_array([9.5, 0., lz, h * 6.3, .9 + .2 * h, h, 0.])
				else: P.get_or_add("liveoak|%d" % v, []).append_array([256. - 11., 0., lz, h * 6.3, .95 + .2 * h, 120. + h, 0.]); if v == 1: P.get_or_add("hedge|0", []).append_array([256. - 7., 0., lz, 1.57, 1., h, 0.])
				z += 16.
			var f := FileAccess.open(dir.path_join("%d_%d.json" % [i, j]), FileAccess.WRITE); f.store_string(JSON.stringify({corner = [i * 256., 0., j * 256.], plants = P})); f.close(); im.save_png(dir.path_join("%d_%d.png" % [i, j])); f = FileAccess.open(dir.path_join("%d_%d.h" % [i, j]), FileAccess.WRITE); f.store_buffer(flat.to_byte_array()); f.close(); tiles.append([i, j, 1])
	var x := FileAccess.open(dir.path_join("index.json"), FileAccess.WRITE); x.store_string(JSON.stringify({tile = 256, wear = .6, tiles = tiles})); x.close()
func _run() -> void:
	var a := OS.get_cmdline_user_args(); var o := {"speeds": "15,30", "size": "480x270", "metres": "300"}; for s in a: if "=" in s: o[s.get_slice("=", 0)] = s.get_slice("=", 1)
	var dir := a[0]; _street(dir.path_join("world")); Nature.globals(); var V := RenderingServer; var W := int(o.size.get_slice("x", 0)); var H := int(o.size.get_slice("x", 1))
	root.size = Vector2i(W, H); root.use_taa = false; root.scaling_3d_mode = Viewport.SCALING_3D_MODE_BILINEAR; root.scaling_3d_scale = 1.; Engine.max_fps = 0; V.directional_shadow_atlas_set_size(1024, true); V.directional_soft_shadow_filter_set_quality(V.SHADOW_QUALITY_SOFT_LOW)
	var cam := Camera3D.new(); root.add_child(cam); cam.current = true; cam.keep_aspect = Camera3D.KEEP_WIDTH; cam.fov = 54.; cam.near = .2; cam.far = 2500.; var eye := Eye.new(); var cp := Compositor.new(); cp.compositor_effects = [eye] as Array[CompositorEffect]; cam.compositor = cp
	var we := WorldEnvironment.new(); var e := Environment.new(); root.add_child(we); we.environment = e; e.background_mode = Environment.BG_COLOR; e.background_color = Color(.55, .70, .92); e.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR; e.ambient_light_color = Color(.62, .68, .80); e.ambient_light_energy = .7
	var sun := DirectionalLight3D.new(); root.add_child(sun); sun.rotation = Vector3(deg_to_rad(-48.), deg_to_rad(28.), 0.); sun.light_energy = 2.4; sun.light_color = Color(1., .95, .87); sun.shadow_enabled = true; sun.directional_shadow_max_distance = 200.
	var g := MeshInstance3D.new(); var q := PlaneMesh.new(); q.size = Vector2(4000., 4000.); var mt := StandardMaterial3D.new(); mt.albedo_color = Color(.42, .41, .40); q.material = mt; g.mesh = q; root.add_child(g)
	V.global_shader_parameter_set("p992_wind", Vector2(.01, 0.)); V.global_shader_parameter_set("p992_time", 0.); var man := {w = W, h = H, runs = []}
	for sp: String in o.speeds.split(","):
		var step := float(sp) / 30.; var nat = load("res://nature/nature_world.gd").new(); root.add_child(nat); nat.setup(dir.path_join("world")); nat.set_quality(1.); var run := {speed = float(sp), step = step, thrown = [], uploads = [], ms = []}; var n := int(float(o.metres) / step); var switched := false
		for i in range(-2, n):
			var z := -40. - maxi(i, 0) * step; cam.look_at_from_position(Vector3(0., 1.75, z), Vector3(0., 2.4, z - 10.)); if "clock" in nat.field: nat.field.clock = 100. + i / 30.
			if not switched and i * step > 160.: nat.set_quality(1.3); switched = true
			var t0 := Time.get_ticks_usec(); nat.follow(cam, Vector3.ZERO, i < 0); run.ms.append(snappedf((Time.get_ticks_usec() - t0) / 1000., .01)); if nat._job >= 0: WorkerThreadPool.wait_for_task_completion(nat._job); nat._job = -1; _take(nat)
			await V.frame_post_draw; if i < 0: continue
			root.get_texture().get_image().save_png("%s/%s_%04d.png" % [dir, sp, i]); run.thrown.append(_thrown(eye, cam, W, H, dir, sp, i)); run.uploads.append(nat.field.get("uploads"))
			if i % 50 == 0: print("flash ", sp, " m/s ", i, "/", n, " thrown ", run.thrown[-1])
		man.runs.append(run); root.remove_child(nat); nat.free()
	var f := FileAccess.open(dir.path_join("manifest.json"), FileAccess.WRITE); f.store_string(JSON.stringify(man)); f.close(); print("FLASH film done"); quit()
func _take(nat) -> void:          # the old loader kept its results by tile
	if nat._got.has("k"): nat._enter(); return
	for k in nat._got.keys(): nat._enter(k)
## Share of the picture whose movement vector does not lie on the line to the vanishing point (more than a pixel beside it)
func _thrown(eye: Eye, cam: Camera3D, W: int, H: int, dir: String, sp: String, i: int) -> float:
	var im := Image.create_from_data(W, H, false, Image.FORMAT_RGH if eye.vectors.size() == W * H * 4 else Image.FORMAT_RGF, eye.vectors); im.convert(Image.FORMAT_RGF); var v := im.get_data().to_float32_array(); var c := cam.unproject_position(cam.global_position + Vector3(0., 0., -1000.)); var bad := 0
	for y in range(0, H, 2): for x in range(0, W, 2):
		var j := (y * W + x) * 2; var m := Vector2(v[j] * W, v[j + 1] * H); if m.length_squared() < 1.: continue
		var r := Vector2(x + .5, y + .5) - c; if absf(m.cross(r.normalized())) > 1.: bad += 1
	return snappedf(bad * 4. / (W * H), .0001)
