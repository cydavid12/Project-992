extends SceneTree
## Pictures of demo_driven.py's scenes with the app's sky, exposure and street lamps: the worn road beside its older state, same camera, one run.
##   Tools/draw --path Runtime/app --resolution 1920x1080 --script <abs>/driven_shot.gd -- <repo root> <out prefix> <shots.json>
## shots: [{"name", "scene": "street|causeway|deck", "eye": [x, y, z], "at": [...] (x east, y up, z south), "time": local "2026-01-15T10:00", "weather": {...}, "night", "old": true (shaders in res://streets_old), "fov"}]
## Scans come straight from cache/streets/pack, so nothing has to be baked.
func _init() -> void: _run.call_deferred()
var pack := ""
func _arr(names: Array, size: int) -> Texture2DArray:
	var L: Array[Image] = []
	for n: String in names:
		var im: Image; var own := pack + n + ".mip"
		if FileAccess.file_exists(own):
			var b := FileAccess.get_file_as_bytes(own); var k := 2048; var o := 0
			while k > size: o += k * k * 4; k /= 2
			im = Image.create_from_data(k, k, true, Image.FORMAT_RGBA8, b.slice(o))
		else: im = Image.load_from_file(pack + n + ".png"); im.resize(size, size); im.generate_mipmaps()
		L.append(im)
	var t := Texture2DArray.new(); t.create_from_images(L); return t
func _run() -> void:
	var a := OS.get_cmdline_user_args(); var top := a[0]; pack = top + "/cache/streets/pack/"; var shots: Array = JSON.parse_string(FileAccess.get_file_as_string(a[2]))
	var wear := Image.load_from_file(pack + "wear.png"); wear.generate_mipmaps()
	var tex := {"road_ah": _arr(["road_07_ah", "road_08_ah"], 2048), "road_nra": _arr(["road_07_nra", "road_08_nra"], 2048), "pave_ah": _arr(["pave_00_ah"], 512), "pave_nra": _arr(["pave_00_nra"], 512), "macro_ah": _arr(["macro_00_ah"], 1024), "wear_tex": ImageTexture.create_from_image(wear)}
	var world := Node3D.new(); root.add_child(world); var rig := SkyRig.new(); root.add_child(rig); var cam := Camera3D.new(); root.add_child(cam); cam.current = true; cam.near = .15; cam.far = 6000.; cam.keep_aspect = Camera3D.KEEP_WIDTH
	Presets.apply("high", root, rig, Streamer.new(), "taa"); root.scaling_3d_mode = Viewport.SCALING_3D_MODE_BILINEAR; root.scaling_3d_scale = 1.; root.use_taa = false; root.msaa_3d = Viewport.MSAA_4X; rig.env.sdfgi_enabled = false; rig.env.volumetric_fog_enabled = false; Engine.max_fps = 0
	for s: Dictionary in shots:
		for c in world.get_children(): c.queue_free()
		world.add_child(_scene(top, s, tex)); var e: Array = s.eye; var t: Array = s.at; var eye := Vector3(e[0], e[1], e[2]); cam.fov = s.get("fov", 62.); cam.look_at_from_position(eye, Vector3(t[0], t[1], t[2]))
		var utc := Time.get_unix_time_from_datetime_string(s.time + ":00") + 5. * 3600.; var w: Dictionary = s.get("weather", {"cloud": .3}); var way := PackedFloat64Array(); for i in 20: way.append_array([eye.x, 0., eye.z - i * 10.])
		await process_frame
		for i in 10: rig.update(utc, 25.78, -80.13, w, 6.)
		root.scaling_3d_scale = .25
		for i in 3: rig.update(utc, 25.78, -80.13, w, .5); rig.travel(Vector3(eye.x, .3, eye.z), way, PackedFloat64Array([0., 0., 0.]), .1); await RenderingServer.frame_post_draw
		root.scaling_3d_scale = 1.
		for i in 2: rig.update(utc, 25.78, -80.13, w, .03); RenderingServer.global_shader_parameter_set("p992_wetness", float(w.get("wetness", 0.))); await RenderingServer.frame_post_draw
		if s.has("probe"): print("PROBE ", root.get_camera_3d() == cam, cam.global_position, " fps ", " aabb ", world.get_child(world.get_child_count() - 1).find_children("*", "MeshInstance3D", true, false)[0].get_aabb(), " draws ", RenderingServer.viewport_get_render_info(root.get_viewport_rid(), 0, 1), " tris ", RenderingServer.viewport_get_render_info(root.get_viewport_rid(), 0, 2))
		root.get_texture().get_image().save_png(a[1] + s.name + ".png"); print("SHOT ", s.name)
	quit()
func _scene(top: String, s: Dictionary, tex: Dictionary) -> Node3D:
	var old: bool = s.get("old", false); var dir := "res://streets_old/" if old else "res://streets/"; var cfg: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(dir + "regions.json")).miami; var kit: GDScript = load("res://streets/street_kit.gd")
	var base := top + "/cache/streets/demo/driven_" + String(s.scene) + ("_old" if old else ""); var im := Image.load_from_file(base.trim_suffix("_old") + "_wear.png"); im.generate_mipmaps()
	if s.scene == "deck": im = Image.create(4, 4, false, Image.FORMAT_RGBA8); im.fill(Color(.35, .1, 1., 0.))
	var mats := {}; var pale := {"albedo": [0.66, 0.645, 0.595], "polish": -0.6, "lane_tone": 0.1, "oil_line": 1.3, "spots": 0.4, "tar": 0.05, "age": 0.2}; var kerb := {"main_a": [0.72, 0.60, 0.53], "main_b": [0.77, 0.67, 0.60], "band_a": [0.76, 0.66, 0.60]}
	for row: Array in [["asphalt", "road_wg", cfg.road, {}], ["road_concrete", "road_wg", cfg.road, pale], ["paint", "paint_wg", cfg.road, {}], ["pavement", "pave_wg", cfg.pave, {"surface": 1}], ["kerb", "pave_wg", cfg.pave, {"surface": 0}]]:      # as Runtime/worldgen/godot/pack.gd does it
		var m := ShaderMaterial.new(); m.shader = load(dir + row[1] + ".gdshader"); var names := m.shader.get_shader_uniform_list().map(func(u: Dictionary) -> String: return u.name)
		for k: String in tex: if k in names: m.set_shader_parameter(k, tex[k])
		var p: Dictionary = row[2].duplicate(); p.merge(row[3], true)
		if row[0] == "road_concrete" and cfg.has("concrete"): p.merge(cfg.concrete, true)
		if row[2] == cfg.pave: p.merge(kerb, true); p["layer"] = [0, 0, 0]
		for l in ["layer_a", "layer_b", "layer_old"]: if p.has(l): p[l] = 0. if int(p[l]) == 7 else 1.      # only two scans are loaded here
		for k: String in p: if k in names: m.set_shader_parameter(k, kit.conv(k, p[k], m.shader))
		if "wear_t" in names: m.set_shader_parameter("wear_t", ImageTexture.create_from_image(im))
		if "deck" in names and s.scene == "deck": m.set_shader_parameter("deck", 1.)
		if row[0] == "paint": m.render_priority = 1
		mats[row[0]] = m
	var g := StandardMaterial3D.new(); g.albedo_color = Color(.24, .30, .14); g.roughness = .95; mats["grass"] = g
	var d := GLTFDocument.new(); var st := GLTFState.new(); d.append_from_file(base + ".glb", st); var r := d.generate_scene(st)
	print("SCENE ", s.scene, " ", r.find_children("*", "", true, false).map(func(q: Node) -> String: return q.get_class()))
	for n: Node in r.find_children("*", "MeshInstance3D", true, false): for i in n.mesh.get_surface_count(): n.set_surface_override_material(i, mats[n.mesh.surface_get_material(i).resource_name])
	if s.get("night", false):      # posts of the town, 4000 K, both sides
		for i in 8: for x in [-1, 1]: var l := OmniLight3D.new(); l.light_color = Color(1., .80, .58); l.omni_range = 32.; l.omni_attenuation = 1.4; l.position = Vector3(128 + x * 10.5, 8.5, 20 + i * 30 + (15 if x > 0 else 0)); l.light_energy = float(s.get("lamp", 1.)); l.light_specular = 1.; r.add_child(l)
	return r
