extends SceneTree
## Pictures of palms alone: Tools/draw --path Runtime/nature/test -s palms.gd -- out_prefix [shots=row,crown,trunk,street,far,back] [size=1280x720] [frames=24] [assets=...]. Software renderer: its times say nothing about a Mac.
const KINDS := ["palm_coconut", "palm_royal", "palm_sabal", "palm_date"]
func _init() -> void: _run.call_deferred()
func _run() -> void:
	var a := OS.get_cmdline_user_args(); var o := {"shots": "row,crown,trunk,street,far,back", "size": "1280x720", "frames": "24", "wind": "4", "t": "10"}
	for s in a: if "=" in s: o[s.get_slice("=", 0)] = s.get_slice("=", 1)
	Nature.globals(); var z: PackedStringArray = o.size.split("x"); root.size = Vector2i(int(z[0]), int(z[1])); root.use_taa = true; RenderingServer.global_shader_parameter_set("p992_wind", Vector2(-.95, .3) * float(o.wind)); RenderingServer.global_shader_parameter_set("p992_time", float(o.t))
	var env := Environment.new(); var sky := Sky.new(); var pm := PhysicalSkyMaterial.new(); pm.turbidity = 4.; pm.energy_multiplier = 1.; sky.sky_material = pm; env.background_mode = Environment.BG_SKY; env.sky = sky; env.ambient_light_source = Environment.AMBIENT_SOURCE_SKY; env.tonemap_mode = Environment.TONE_MAPPER_AGX; env.tonemap_exposure = .85; env.ssao_enabled = true
	var we := WorldEnvironment.new(); we.environment = env; root.add_child(we); var sun := DirectionalLight3D.new(); root.add_child(sun); sun.light_energy = 1.7; sun.light_color = Color(1., .95, .87); sun.shadow_enabled = true; sun.directional_shadow_max_distance = 100.; sun.light_angular_distance = .5
	_plane(Vector2(600, 600), Vector3(0, -.02, 0), Color(.33, .36, .20)); _plane(Vector2(600, 11), Vector3(0, 0., 0), Color(.30, .29, .28)); for s in [-1, 1]: _plane(Vector2(600, 4.4), Vector3(0, .1, s * 7.7), Color(.56, .46, .40))
	var f := NatureField.new(); root.add_child(f); var cam := Camera3D.new(); root.add_child(cam); cam.current = true; cam.far = 3000.
	for shot: String in o.shots.split(","):
		var P := {}; var eye := Vector3(0, 1.7, 0); var at := Vector3(0, 6, -20); cam.fov = 45.; var az := 40.; var el := 48.
		var put := func(sp: String, v: int, x: float, zz: float, yaw := 0., sc := 1., dry := 0.): P.get_or_add("%s|%d" % [sp, v], []).append_array([x, .0, zz, yaw, sc, fposmod(x * .37 + zz * .11, 1.), dry])
		match shot:
			"row": for i in 4: for v in 4: put.call(KINDS[i], v, -21. + i * 11.5 + v * 2.9, -24. - (v % 2) * 5. , i * 1.3 + v * 1.9)
			"crown": for i in 4: put.call(KINDS[i], 0, -9. + i * 6., -11.5, 1.1 * i)
			"trunk": for i in 4: put.call(KINDS[i], 1, -1.8 + i * 1.25, -3.6, 2. * i)
			"street": for k in 9: for s in [-1., 1.]: put.call("palm_royal" if s > 0 else "palm_coconut", [0, 1, 0, 3, 1][k % 5], 6. + k * 8.5, s * 6.9, k * 1.7, .92 + .05 * (k % 3))
			"far": for i in 4: for v in 4: put.call(KINDS[i], v, -21. + i * 12. + v * 3., -118. - v, i + v * 2.)
			"back": for i in 4: put.call(KINDS[i], 1, -9. + i * 6., -13., 1.1 * i)
		if shot == "row": eye = Vector3(-1, 1.6, 0); at = Vector3(-1, 6.4, -24); cam.fov = 50.
		if shot == "crown": eye = Vector3(0, 1.6, 0); at = Vector3(0, 8.6, -11.5); cam.fov = 62.
		if shot == "trunk": eye = Vector3(0, 1.4, 0); at = Vector3(0, 1.6, -3.6); cam.fov = 55.
		if shot == "street": eye = Vector3(-5, 1.7, 1.7); at = Vector3(30, 5.0, 0); cam.fov = 50.; az = 120.
		if shot == "far": eye = Vector3(0, 1.7, 0); at = Vector3(0, 6, -118); cam.fov = 26.
		if shot == "back": at = Vector3(0, 9.5, -13); cam.fov = 58.; az = 176.; el = 24.
		if o.has("sun"): az = float(o.sun.get_slice("/", 0)); el = float(o.sun.get_slice("/", 1))
		sun.basis = Basis.from_euler(Vector3(deg_to_rad(-el), deg_to_rad(az), 0.)); f.add_tile("t", [0., 0., 0.], P); cam.look_at_from_position(eye, at); f.follow(cam, Vector3.ZERO, true)
		for i in int(o.frames): await RenderingServer.frame_post_draw
		root.get_texture().get_image().save_jpg(a[0] + shot + ".jpg", .93); var R := RenderingServer; print("%s: %.3f M triangles, %d draws in all passes" % [shot, R.get_rendering_info(R.RENDERING_INFO_TOTAL_PRIMITIVES_IN_FRAME) / 1e6, R.get_rendering_info(R.RENDERING_INFO_TOTAL_DRAW_CALLS_IN_FRAME)])
	quit()
func _plane(s: Vector2, p: Vector3, c: Color) -> void:
	var m := MeshInstance3D.new(); var q := PlaneMesh.new(); q.size = s; var t := StandardMaterial3D.new(); t.albedo_color = c; t.roughness = .9; q.material = t; m.mesh = q; m.position = p; root.add_child(m)
