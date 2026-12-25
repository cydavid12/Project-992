extends SceneTree
## Drive past palms and oaks and save every frame. The measuring script is flash_measure.py.
## godot --path Runtime/nature/test --script res://nature/tools/flash.gd -- bake
## godot --path Runtime/nature/test --script res://nature/tools/flash.gd -- film <frame dir> <hero.jpg>
## A frame is one 30 fps step (15 m/s = 0.5 m, 30 m/s = 1 m). Wind is off so only the level change moves the crown.
const FPS := 30.0
const FOV := 54.0
const EYE_Y := 1.55
const LOOK_Y := 2.2
func _init() -> void: _run.call_deferred()
func _run() -> void:
	var a := OS.get_cmdline_user_args()
	if a.is_empty(): push_error("flash: bake | film"); quit(1); return
	if a[0] == "bake": await _bake()
	else: await _film(a[1], a[2] if a.size() > 2 else "")
func _plants(z0: float, z1: float) -> Dictionary:
	var palm: Array = []; var oak: Array = []; var z := z0
	while z >= z1: palm.append_array([9., 0., z, .7, 1., .5, 0.]); oak.append_array([-9., 0., z - 12., 1.2, 1., .5, 0.]); z -= 24.
	return {"palm_coconut|0": palm, "liveoak|0": oak}
func _world() -> Dictionary:
	Nature.globals(); root.size = Vector2i(320, 180); root.use_taa = false; root.msaa_3d = Viewport.MSAA_DISABLED; root.scaling_3d_mode = Viewport.SCALING_3D_MODE_BILINEAR; root.scaling_3d_scale = 1.; Engine.max_fps = 0
	RenderingServer.directional_shadow_atlas_set_size(512, true)
	var cam := Camera3D.new(); root.add_child(cam); cam.current = true; cam.keep_aspect = Camera3D.KEEP_WIDTH; cam.fov = FOV; cam.near = .2; cam.far = 900.
	var we := WorldEnvironment.new(); var e := Environment.new(); root.add_child(we); we.environment = e
	e.background_mode = Environment.BG_COLOR; e.background_color = Color(.22, .58, .96); e.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR; e.ambient_light_color = Color(.62, .64, .66); e.ambient_light_energy = .5; e.tonemap_mode = Environment.TONE_MAPPER_LINEAR
	var sun := DirectionalLight3D.new(); root.add_child(sun); sun.rotation = Vector3(deg_to_rad(-52.), deg_to_rad(28.), 0.); sun.light_energy = 1.6; sun.light_color = Color(1., .96, .9); sun.shadow_enabled = true; sun.directional_shadow_mode = DirectionalLight3D.SHADOW_ORTHOGONAL; sun.directional_shadow_max_distance = 90.; sun.shadow_bias = .12; sun.shadow_normal_bias = 2.
	var ground := MeshInstance3D.new(); var q := PlaneMesh.new(); q.size = Vector2(900., 900.); var mt := StandardMaterial3D.new(); mt.albedo_color = Color(.50, .28, .42); mt.roughness = 1.; q.material = mt; ground.mesh = q; root.add_child(ground)
	RenderingServer.global_shader_parameter_set("p992_wind", Vector2.ZERO); RenderingServer.global_shader_parameter_set("p992_time", 1.25); RenderingServer.global_shader_parameter_set("p992_snow", 0.); RenderingServer.global_shader_parameter_set("p992_wetness", 0.)
	return {cam = cam, ground = ground}
func _pose(cam: Camera3D, f: NatureField, z: float, force := false) -> void:
	cam.look_at_from_position(Vector3(0., EYE_Y, z), Vector3(0., LOOK_Y, z - 10.)); f.follow(cam, Vector3.ZERO, force); await RenderingServer.frame_post_draw
func _film(dir: String, hero: String) -> void:
	DirAccess.make_dir_recursive_absolute(dir); var w := _world(); var cam: Camera3D = w.cam; var speeds := [15., 30.]; var manifest := {w = 320, h = 180, fov = FOV, eye_y = EYE_Y, look_y = LOOK_Y, speeds = []}; var n := 0; var t0 := Time.get_ticks_msec()
	for sp in speeds:
		var step := sp / FPS; var frames := int(round(300. / step)); var z0 := 24.; var f := NatureField.new(); root.add_child(f); f.add_tile("near", [0., 0., 0.], _plants(-16., -160.)); f.set_lod(1.)
		var far_at := int(round(40. / step)); var lod_at := int(round(160. / step)); var rec := {v = sp, frames = frames, z0 = z0, step = step, far_at = far_at, lod_at = lod_at}
		for i in frames:
			var z: float = z0 - step * i
			if i == far_at: f.add_tile("far", [0., 0., 0.], _plants(-184., -400.))
			if i == lod_at: f.set_lod(1.25)
			await _pose(cam, f, z)
			root.get_texture().get_image().save_png("%s/%s_%04d.png" % [dir, str(int(sp)), i])
			n += 1
			if i % 40 == 0: print("flash ", sp, " m/s frame ", i, "/", frames, " ", Time.get_ticks_msec() - t0, " ms")
		manifest.speeds.append(rec)
		if hero != "" and sp == speeds[-1]:
			# The tile has already finished appearing. Settle the detail factor, then one sharp frame.
			f.set_lod(1.); for i in 36: await _pose(cam, f, -48.)
			root.size = Vector2i(1280, 720); await _pose(cam, f, -48., true); await _pose(cam, f, -48., true)
			DirAccess.make_dir_recursive_absolute(hero.get_base_dir()); root.get_texture().get_image().save_jpg(hero, .82)
		root.remove_child(f); f.free()
	var mf := FileAccess.open(dir.path_join("manifest.json"), FileAccess.WRITE); mf.store_string(JSON.stringify(manifest)); print("FLASH film ", n, " frames ", Time.get_ticks_msec() - t0, " ms"); quit()
func _bake() -> void:
	Nature.globals(); RenderingServer.global_shader_parameter_set("p992_wind", Vector2.ZERO); RenderingServer.global_shader_parameter_set("p992_time", 0.)
	var out := ProjectSettings.globalize_path("res://").path_join("../../../cache/nature/imp").simplify_path(); DirAccess.make_dir_recursive_absolute(out)
	var vp := SubViewport.new(); vp.transparent_bg = true; vp.own_world_3d = true; vp.render_target_update_mode = SubViewport.UPDATE_ALWAYS; root.add_child(vp)
	var cam := Camera3D.new(); vp.add_child(cam); cam.projection = Camera3D.PROJECTION_ORTHOGONAL; cam.keep_aspect = Camera3D.KEEP_HEIGHT; cam.near = .1; cam.far = 400.; cam.position.z = 200.
	var env := Environment.new(); env.background_mode = Environment.BG_COLOR; env.background_color = Color(0, 0, 0, 0); env.tonemap_mode = Environment.TONE_MAPPER_LINEAR; cam.environment = env
	var J := {}; var PX := 48; var ROWS := 2
	vp.size = Vector2i(16 * PX, ROWS * PX) * 2          # textures.py halves this
	for sp in ["palm_coconut", "liveoak"]:
		J[sp] = []; var v := 0; var box := Nature.mesh(sp, v, 0).get_aabb(); var R := maxf(maxf(-box.position.x, box.end.x), maxf(-box.position.z, box.end.z)); var top := box.end.y; var S := sqrt(4. * R * R + top * top) * .98; var y := top * .5; var nodes := []
		for e in ROWS: for a in 16:
			var g := MeshInstance3D.new(); var az := a / 16. * TAU; var el := e / 3. * 1.2217; var b := Basis(Vector3.RIGHT, el) * Basis(Vector3.UP, -az); g.transform = Transform3D(b, Vector3((a - 7.5) * S, ((ROWS - 1) * .5 - e) * S, 0.) - b * Vector3(0., y, 0.)); vp.add_child(g); nodes.append(g)
		cam.size = ROWS * S
		for pass_ in [1, 2, 3, 4, 5]:
			for g in nodes: g.mesh = Nature.mesh(sp, v, 0, pass_)
			for i in 3: await RenderingServer.frame_post_draw
			vp.get_texture().get_image().save_png(out + "/%s_%d_%s.png" % [sp, v, ["a", "n", "o", "s", "w"][pass_ - 1]])
		for g in nodes: vp.remove_child(g); g.free()
		J[sp].append({w = S, h = S, y = y, rows = ROWS}); print("baked ", sp)
	var f := FileAccess.open(out.path_join("imp.json"), FileAccess.WRITE); f.store_string(JSON.stringify(J)); print("FLASH bake"); quit()
