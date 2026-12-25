extends SceneTree
## Pictures of the test street: Tools/draw --path Runtime/posters/bench --resolution 1920x1080 -s shot.gd -- <repository> <out folder> [name:along:side:height:look_along:look_side:look_height:fov:night:wet ...]
## The bills, ink and wall shaders are the ones of the city. Light, sky, road and plaster are plain stand-ins: judge the printed things, not the street.
var R := ""; var W := ""; var mats := {}
func _initialize() -> void: _go.call_deferred()
func _shader(n: String) -> Shader:
	var d := R + "/Runtime/worldgen/godot/shaders/"; var own := R + "/Runtime/places/miami/shaders/%s.gdshader" % n; var s := FileAccess.get_file_as_string(own if FileAccess.file_exists(own) else d + n + ".gdshader")
	for i in ["common", "wallfn", "roomfn", "bounce"]: s = s.replace("#include " + i, FileAccess.get_file_as_string(d + i + ".inc"))
	var sh := Shader.new(); sh.code = s; return sh
func _tex(p: String, normal := false) -> Texture2D: var im := Image.load_from_file(p); im.generate_mipmaps(normal); return ImageTexture.create_from_image(im)
func _noise(f: float, normal := false, lo := 0.0, hi := 1.0) -> Texture2D:
	var n := FastNoiseLite.new(); n.frequency = f; n.fractal_octaves = 5; var im := n.get_seamless_image(512, 512); im.convert(Image.FORMAT_RGB8)
	if normal: im.bump_map_to_normal_map(2.0)
	else: im.adjust_bcs(lerpf(lo, hi, 0.5) * 2.0, hi - lo, 1.0)
	im.generate_mipmaps(normal); return ImageTexture.create_from_image(im)
func _go() -> void:
	var a := OS.get_cmdline_user_args(); R = a[0]; W = a[1]; var info: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(W + "/street.json")); var root := Node3D.new(); get_root().add_child(root)
	var noise := _tex(W + "/noise_a.png"); var flatc := _noise(0.02, false, 0.85, 1.0); var bump := _noise(0.05, true); var rooms := _tex(W + "/rooms.png")
	for n: String in ["bills", "ink", "bills_spill", "wall", "pane", "trim", "awning", "sign"]:
		var m := ShaderMaterial.new(); m.shader = _shader(n); m.set_shader_parameter("noise_t", noise); m.set_shader_parameter("g_t", flatc); m.set_shader_parameter("a_t", flatc); m.set_shader_parameter("n_t", bump); m.set_shader_parameter("shops_t", rooms); mats[n] = m
	mats.bills.set_shader_parameter("a_t", _tex(W + "/../bills_a.png")); mats.ink.set_shader_parameter("a_t", _tex(W + "/../ink_a.png")); mats["roof_unit"] = mats.trim; mats["roof"] = mats.trim; mats.sign.set_shader_parameter("a_t", rooms)
	for q: Array in [["road", Color(.30, .295, .285), .8], ["walk", Color(.62, .58, .53), .85]]: var m := StandardMaterial3D.new(); m.albedo_color = q[1]; m.roughness = q[2]; m.albedo_texture = _noise(0.03, false, .7, 1.0); m.normal_enabled = true; m.normal_texture = bump; m.normal_scale = .25; mats[q[0]] = m
	var plain := StandardMaterial3D.new(); plain.vertex_color_use_as_albedo = true; plain.roughness = .5; plain.metallic = .2
	for f: String in ["street"]:
		var d := GLTFDocument.new(); var st := GLTFState.new(); d.append_from_file(W + "/street.glb", st); var s := d.generate_scene(st)
		for n: Node in s.find_children("*", "MeshInstance3D", true, false): for i in n.mesh.get_surface_count(): var k: String = n.mesh.surface_get_material(i).resource_name; n.set_surface_override_material(i, mats[k])
		root.add_child(s)
	for it: Dictionary in info.items:
		var d := GLTFDocument.new(); var st := GLTFState.new()
		if d.append_from_file(R + "/cache/streets/furniture/%s.glb" % it.asset, st) != OK: continue
		var s := d.generate_scene(st); s.transform = Transform3D(Basis.from_euler(Vector3(it.pitch, it.yaw, it.roll)), Vector3(it.at[0], it.at[1], it.at[2])); root.add_child(s)
		for n: Node in s.get_children():
			n.visible = "_LOD0" in n.name and not n.name.ends_with("_pane")
			for i in n.mesh.get_surface_count(): n.set_surface_override_material(i, plain)
	var env := Environment.new(); var we := WorldEnvironment.new(); we.environment = env; root.add_child(we); var sun := DirectionalLight3D.new(); root.add_child(sun); var cam := Camera3D.new(); root.add_child(cam); cam.current = true; var at := CameraAttributesPractical.new(); we.camera_attributes = at
	var sky := Sky.new(); var sm := ProceduralSkyMaterial.new(); sky.sky_material = sm; env.sky = sky; env.background_mode = Environment.BG_SKY; env.tonemap_mode = Environment.TONE_MAPPER_AGX; env.glow_enabled = true; env.glow_intensity = .35; env.ssao_enabled = true; sun.shadow_enabled = true; sun.directional_shadow_max_distance = 120; sun.light_angular_distance = .5
	var L := Vector3(info.along[0], 0, info.along[2]); var S := Vector3(info.right[0], 0, info.right[2]); var lamps: Array[Light3D] = []
	for it: Dictionary in info.items: if it.asset == "lamp_led": var l := SpotLight3D.new(); l.position = Vector3(it.at[0], 9, it.at[2]); l.rotation.x = -PI / 2; l.spot_angle = 70; l.spot_range = 22; l.light_intensity_lumens = 9000; l.light_temperature = 3600; l.shadow_enabled = true; root.add_child(l); lamps.append(l)
	for v: String in a.slice(2):
		var q := v.split(":"); var g := q.slice(1); var x := func(i: int) -> float: return float(g[i]); var night: bool = x.call(7) > .5
		RenderingServer.global_shader_parameter_set("p992_night", 1.0 if night else 0.0); RenderingServer.global_shader_parameter_set("p992_lit_shop", .7 if night else 0.); RenderingServer.global_shader_parameter_set("p992_wetness", x.call(8))
		cam.position = L * x.call(0) + S * x.call(1) + Vector3.UP * x.call(2); cam.look_at(L * x.call(3) + S * x.call(4) + Vector3.UP * x.call(5)); cam.fov = x.call(6); at.exposure_sensitivity = 100.0; at.exposure_multiplier = 1.0
		sun.visible = not night; sun.light_intensity_lux = 90000; sun.light_temperature = 5400; sun.rotation = Vector3(-.75, atan2(L.x, L.z) + (2.6 if x.call(4) > 0 else 3.8), 0); env.background_intensity = 9000.0 if not night else 1.2; for l in lamps: l.visible = night
		sm.sky_top_color = Color(.25, .45, .8); sm.sky_horizon_color = Color(.75, .82, .9); sm.ground_horizon_color = Color(.6, .58, .55); sm.ground_bottom_color = Color(.4, .38, .35); at.exposure_multiplier = 0.000052 if not night else 0.018
		if night: sm.sky_top_color = Color(.25, .25, .4); sm.sky_horizon_color = Color(.8, .6, .45)
		for i in 10: await process_frame
		await RenderingServer.frame_post_draw; get_root().get_texture().get_image().save_jpg(W + "/" + q[0] + ".jpg", .92); print("shot ", q[0])
	quit()
