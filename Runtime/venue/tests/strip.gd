extends SceneTree
## Pictures of the made-up shop street (tests/strip.py) with the app's own sky and light. Tools/draw --path Runtime/app -s <abs>/strip.gd -- <folder with strip*.glb> <cache/worldgen/shared/tex> <textures of the place> <shots.json> <out prefix>
## shots.json: [{"name", "eye": [x, y, z], "at": [x, y, z], "time": "2026-06-21T18:30", "fov", "lod": 0, "wet": 0, "ev": stops brighter}] in metres, x along the street, y up, z across
func _init() -> void: run.call_deferred()
func _sh(root_: String, n: String) -> Shader:
	var p := root_ + "/Runtime/places/miami/shaders/%s.gdshader" % n; if not FileAccess.file_exists(p): p = root_ + "/Runtime/worldgen/godot/shaders/%s.gdshader" % n
	var s := FileAccess.get_file_as_string(p); for i in ["common", "wallfn", "roomfn", "bounce"]: s = s.replace("#include " + i, FileAccess.get_file_as_string(root_ + "/Runtime/worldgen/godot/shaders/%s.inc" % i))
	var sh := Shader.new(); sh.code = s; return sh
func _tx(p: String) -> Texture2D:
	var im := Image.load_from_file(p); if im == null: im = Image.create(8, 8, false, Image.FORMAT_RGBA8); im.fill(Color(0.665, 0.665, 0.665, 0.8) if not p.ends_with("_n.png") else Color(0.5, 0.5, 1.0)); print("stand-in for ", p.get_file())      # the scans of the plaster cannot be fetched on every machine
	im.generate_mipmaps(); return ImageTexture.create_from_image(im)
func run() -> void:
	var a := OS.get_cmdline_user_args(); var top := (get_script() as Script).resource_path.get_base_dir().path_join("../../..").simplify_path(); var world := Node3D.new(); root.add_child(world); var tx := {}
	for n in ["noise_a", "plaster_a", "plaster_n", "grime_a", "shops_a", "signs_a"]: tx[n] = _tx(a[1].path_join(n + ".png"))
	for n in ["rooms_a", "shows_a", "fronts_a"]: tx[n] = _tx(a[2].path_join(n + ".png"))
	var mats := {}
	for q: Array in [["wall", "wall", {"a_t": "plaster_a", "n_t": "plaster_n", "g_t": "grime_a"}], ["facade", "facade", {"a_t": "plaster_a", "n_t": "plaster_n", "g_t": "grime_a", "shops_t": "shops_a"}], ["trim", "trim", {}], ["roof_unit", "trim", {}], ["pane", "pane", {"shops_t": "shops_a"}], ["awning", "awning", {}], ["sign", "sign", {"a_t": "signs_a"}], ["rail_glass", "glass", {}],
			["shopglass", "shopglass", {"rooms_t": "rooms_a", "shows_t": "shows_a", "signs_t": "fronts_a"}], ["shopart", "shopart", {"a_t": "fronts_a"}], ["shopcut", "shopcut", {"a_t": "fronts_a"}]]:
		var m := ShaderMaterial.new(); m.shader = _sh(top, q[1]); m.set_shader_parameter("noise_t", tx.noise_a); for k: String in q[2]: m.set_shader_parameter(k, tx[q[2][k]])
		mats[q[0]] = m
	for q: Array in [["pavement", Color(0.62, 0.58, 0.53), 0.85], ["asphalt", Color(0.36, 0.36, 0.355), 0.9]]: var m := StandardMaterial3D.new(); m.albedo_color = q[1]; m.roughness = q[2]; mats[q[0]] = m
	for q: Array in [["asphalt_lot", Color(0.38, 0.38, 0.37)], ["road_concrete", Color(0.6, 0.6, 0.57)], ["grass", Color(0.3, 0.36, 0.18)], ["paint", Color(0.8, 0.8, 0.78)], ["other", Color(0.62, 0.6, 0.56)]]: var m := StandardMaterial3D.new(); m.albedo_color = q[1]; m.roughness = 0.9; mats[q[0]] = m
	# tiles.json in the folder: real tiles of a city build instead of the made-up street: [{"file", "x", "z"}]
	var lods := []; var real := []; if FileAccess.file_exists(a[0].path_join("tiles.json")): real = JSON.parse_string(FileAccess.get_file_as_string(a[0].path_join("tiles.json")))
	for l in (real.size() if real else 2):
		var d := GLTFDocument.new(); var st := GLTFState.new(); d.append_from_file(a[0].path_join(real[l].file if real else "strip%d.glb" % l), st); var r := d.generate_scene(st)
		for n: Node in r.find_children("*", "MeshInstance3D", true, false) + r.find_children("*", "ImporterMeshInstance3D", true, false):
			if String(n.name).ends_with("_body") or String(n.name).ends_with("_plain") or String(n.name).ends_with("_far"): continue
			var im: Resource = n.mesh; if im is ImporterMesh: im = im.get_mesh()
			var out := ArrayMesh.new()
			for i in im.get_surface_count():
				var arr: Array = im.surface_get_arrays(i); arr[Mesh.ARRAY_TANGENT] = null; var fl := Mesh.ARRAY_FLAG_COMPRESS_ATTRIBUTES; if arr[Mesh.ARRAY_CUSTOM0] != null: fl |= Mesh.ARRAY_CUSTOM_RGBA_FLOAT << Mesh.ARRAY_FORMAT_CUSTOM0_SHIFT      # as rt/worldgen's pack.gd stores houses
				out.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arr, [], {}, fl); out.surface_set_material(i, mats.get(im.surface_get_material(i).resource_name, mats.other))
			var mi := MeshInstance3D.new(); mi.mesh = out; mi.gi_mode = GeometryInstance3D.GI_MODE_DISABLED; if real: mi.position = Vector3(real[l].x, 0, real[l].z)
			world.add_child(mi); lods.append(mi)
		r.free()
	var rig := SkyRig.new(); root.add_child(rig); var cam := Camera3D.new(); root.add_child(cam); cam.current = true; cam.near = 0.1; cam.far = 4000.0; cam.keep_aspect = Camera3D.KEEP_WIDTH
	Presets.apply("high", root, rig, Streamer.new(), "taa"); root.scaling_3d_mode = Viewport.SCALING_3D_MODE_BILINEAR; root.scaling_3d_scale = 1.0; root.use_taa = false; root.msaa_3d = Viewport.MSAA_2X; Engine.max_fps = 0
	for s: Dictionary in JSON.parse_string(FileAccess.get_file_as_string(a[3])):
		for l in lods.size(): lods[l].visible = not real.is_empty() or l == int(s.get("lod", 0))
		cam.fov = s.get("fov", 60.0); cam.look_at_from_position(Vector3(s.eye[0], s.eye[1], s.eye[2]), Vector3(s.at[0], s.at[1], s.at[2])); rig.ev_bias = s.get("ev", 0.0); var utc := Time.get_unix_time_from_datetime_string(s.time + ":00") + 4.0 * 3600.0
		for i in int(s.get("frames", 6)): rig.update(utc, 25.78, -80.13, {"cloud": 0.2, "wetness": s.get("wet", 0.0), "rain": 0.0}, 0.05); await RenderingServer.frame_post_draw
		root.get_texture().get_image().save_png(a[4] + s.name + ".png"); print(s.name, " draws ", RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_DRAW_CALLS_IN_FRAME), " triangles ", RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_PRIMITIVES_IN_FRAME))
	quit()
