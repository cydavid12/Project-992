extends SceneTree
## Pictures of the yard of under_yard.py with the app's own light and core/under.gd.
##   Tools/draw --path Runtime/app -s <abs>/under_yard.gd -- YARD_DIR TEX_DIR OUT_PREFIX "name,km,time,cloud,rain[,wet[,off]]" ...      off: without under.gd; PLAIN=1: plain material of before
## TEX_DIR: cwall_a cwall_n noise_a grime_a under_a asphalt_a asphalt_n .png. Main interface that under.gd asks for: rig.
var rig: Node
func _init() -> void: _run.call_deferred()
func _tex(dir: String, n: String) -> Texture2D:
	var f := dir.path_join(n + ".png")
	if not FileAccess.file_exists(f): return null
	var im := Image.load_from_file(f); im.generate_mipmaps(n.ends_with("_n")); return ImageTexture.create_from_image(im)
func _sh(n: String) -> Shader:
	var d: String = (get_script() as Script).resource_path.get_base_dir().path_join("../godot/shaders"); var s := FileAccess.get_file_as_string(d.path_join(n + ".gdshader"))
	for i in ["common", "wallfn", "roomfn", "bounce"]: s = s.replace("#include " + i, FileAccess.get_file_as_string(d.path_join(i + ".inc")))
	var sh := Shader.new(); sh.code = s; return sh
func _mat(sh: Shader, tx: Dictionary, set_: String, p := {}) -> ShaderMaterial:
	var m := ShaderMaterial.new(); m.shader = sh
	for k: Array in [["noise_t", "noise_a"], ["a_t", set_ + "_a"], ["n_t", set_ + "_n"], ["g_t", "grime_a"], ["art_t", "under_a"]]: if tx.get(k[1]): m.set_shader_parameter(k[0], tx[k[1]])
	for k: String in p: m.set_shader_parameter(k, p[k])
	return m
func _run() -> void:
	var a := OS.get_cmdline_user_args(); var tx := {}
	for n in ["cwall_a", "cwall_n", "noise_a", "grime_a", "under_a", "asphalt_a", "asphalt_n"]: tx[n] = _tex(a[1], n)
	rig = load("res://core/sky_rig.gd").new(); root.add_child(rig); var cam := Camera3D.new(); root.add_child(cam); cam.current = true; cam.near = 0.15; cam.far = 9000.0; cam.keep_aspect = Camera3D.KEEP_WIDTH; cam.fov = 58.0
	Presets.apply("high", root, rig, Streamer.new(), "taa"); root.scaling_3d_mode = Viewport.SCALING_3D_MODE_BILINEAR; root.scaling_3d_scale = 1.0; root.use_taa = false; root.msaa_3d = Viewport.MSAA_2X
	root.size = Vector2i(int(OS.get_environment("W")) if OS.has_environment("W") else 1280, int(OS.get_environment("H")) if OS.has_environment("H") else 720)
	rig.env.sdfgi_enabled = false
	var g := _sh("ground"); var road := Color(0.128, 0.126, 0.122).linear_to_srgb(); var wear := Image.create(4, 4, false, Image.FORMAT_RGBA8); wear.fill(Color(0.35, 0.1, 1.0, 0.0)); var wt := ImageTexture.create_from_image(wear)
	var under := _mat(_sh("under"), tx, "cwall")
	if OS.has_environment("PLAIN"): under = _mat(g, tx, "cwall", {"kind": 0, "size": 2.6, "tint": Color(0.38, 0.365, 0.33).linear_to_srgb(), "bumpiness": 0.6, "rough": 0.1})
	var plain := StandardMaterial3D.new(); plain.albedo_color = Color(0.75, 0.75, 0.72); plain.roughness = 0.7
	var mats := {"asphalt": _mat(g, tx, "asphalt", {"kind": 1, "size": 2.6, "tint": road, "wear_t": wt}), "road_concrete": _mat(g, tx, "cwall", {"kind": 1, "size": 3.6, "tint": Color(0.46, 0.44, 0.385).linear_to_srgb(), "wear_t": wt}),
		"pavement": _mat(g, tx, "cwall", {"kind": 2, "size": 2.8, "tint": Color(0.40, 0.375, 0.335).linear_to_srgb()}), "soil": _mat(g, tx, "cwall", {"kind": 0, "size": 2.2, "tint": Color(0.20, 0.19, 0.12).linear_to_srgb()}),
		"barrier": _mat(_sh("wall"), tx, "cwall"), "concrete": under, "paint": plain}
	var U: Node3D = load("res://core/under.gd").new(); U.main = self; root.add_child(U)
	var way: Array = JSON.parse_string(FileAccess.get_file_as_string("res://director/paths/miami.json")).line; var car: Node3D = load("res://standin/car.gd").new(); root.add_child(car)
	var world := {}; var starts := [[3250, 3560], [8850, 9130], [14640, 14940], [16280, 16660]]
	for shot in a.slice(3):
		var s := shot.split(","); var m := float(s[1]) * 1000.0; var i := int(m / 5.0); var f := m / 5.0 - i; var P := func(k: int) -> Vector3: var q: Array = way[k]; return Vector3(q[0], q[1], q[2])
		var at: Vector3 = (P.call(i) as Vector3).lerp(P.call(i + 1), f); var dir: Vector3 = (P.call(i + 2) - P.call(i - 1)).normalized(); var o := PackedFloat64Array([snappedf(at.x, 256.0), 0.0, snappedf(at.z, 256.0)]); var O := Vector3(o[0], 0, o[2])
		RenderingServer.global_shader_parameter_set("p992_origin", O)
		for k in 4:
			if m < starts[k][0] or m > starts[k][1]: continue
			if not world.has(k):
				for w: Node in world.values(): w.queue_free()
				world.clear(); var d := GLTFDocument.new(); var st := GLTFState.new(); d.append_from_file(a[0].path_join("site%d.glb" % k), st); var n := d.generate_scene(st); root.add_child(n); world[k] = n
				for mi: MeshInstance3D in n.find_children("*", "MeshInstance3D", true, false):
					for q in mi.mesh.get_surface_count(): mi.set_surface_override_material(q, mats[mi.mesh.surface_get_material(q).resource_name])
			world[k].position = -O
		var off := s.size() > 6 and s[6] == "off"
		if off: U.sites = []; for c in U.get_children(): c.queue_free()
		elif U.sites.is_empty(): U.open("miami", a[0])
		at -= O; car.transform = Transform3D(Basis.looking_at(Vector3(dir.x, 0, dir.z)), at)
		cam.look_at_from_position(at - dir * 6.4 + Vector3.UP * 1.95, at + dir * 9.0 + Vector3.UP * (1.25 + float(OS.get_environment("UP")) if OS.has_environment("UP") else 1.25))
		var utc := Time.get_unix_time_from_datetime_string("2026-03-20T" + s[2] + ":00") + 5.0 * 3600.0; var w := {"cloud": float(s[3]), "rain": float(s[4]), "wetness": float(s[5]) if s.size() > 5 else 0.0}; rig.ev_bias = 0.0; U.opened = 0.0
		RenderingServer.global_shader_parameter_set("p992_time", 100.0)
		for t in int(OS.get_environment("FRAMES")) if OS.has_environment("FRAMES") else 14:
			rig.update(utc, 25.78, -80.19, w, 0.0 if t < 6 else 0.05); U.frame({"x": at.x + O.x, "z": at.z + O.z}, w, o, cam, 0.0); await RenderingServer.frame_post_draw
		root.get_texture().get_image().save_png(a[2] + s[0] + ".png")
		print(s[0], " cover %.2f roof %.1f echo %.2f stops %.2f lamps %d ev %.2f flow %.2f" % [U.cover, U.roof, U.echo, U.opened, U.lit, rig.ev, U.flow])
	quit()
