extends SceneTree
## Pictures of the made-up parking street (garage_street.py). Own small project, plain grey plaster, one sun or street lamps: it shows shapes and the deck shader, not the app's light.
## arguments: folder, [name x z(south +) height look_x look_z look_y fov hour lod] ...
func _init() -> void: _run.call_deferred()
func _shader(d: String, n: String) -> Shader:
	var s := FileAccess.get_file_as_string(d.path_join(n + ".gdshader"))
	for i in ["common", "wallfn", "roomfn", "bounce"]: s = s.replace("#include " + i, FileAccess.get_file_as_string(d.path_join(i + ".inc")))
	var sh := Shader.new(); sh.code = s; return sh
func _flat(c: Color) -> ImageTexture:
	var im := Image.create(4, 4, false, Image.FORMAT_RGBA8); im.fill(c); return ImageTexture.create_from_image(im)
func _run() -> void:
	var a := OS.get_cmdline_user_args(); var dir := a[0]; var sd := a[1]
	root.size = Vector2i(1600, 1000); root.msaa_3d = Viewport.MSAA_4X
	var im := Image.load_from_file(dir.path_join("noise_a.png")); im.generate_mipmaps(); var noise := ImageTexture.create_from_image(im)
	var mats := {}
	for p: Array in [["wall", "wall"], ["facade", "facade"], ["pane", "pane"], ["trim", "trim"], ["roof_unit", "trim"], ["rail_glass", "glass"], ["awning", "awning"], ["sign", "sign"], ["deck_inside", "deck_inside"]]:
		var m := ShaderMaterial.new(); m.shader = _shader(sd, p[1])
		for q: Array in [["noise_t", noise], ["a_t", _flat(Color(0.665, 0.665, 0.665, 0.8))], ["n_t", _flat(Color(0.5, 0.5, 1))], ["g_t", _flat(Color(0.665, 0.665, 0.665))], ["shops_t", _flat(Color(0.4, 0.35, 0.3))]]: m.set_shader_parameter(q[0], q[1])
		mats[p[0]] = m
	for n in ["road", "walk", "concrete", "roof", "roof_tile", "corrugated", "roller"]:
		var m := ShaderMaterial.new(); m.shader = Shader.new(); m.shader.code = "shader_type spatial; render_mode diffuse_burley; uniform sampler2D n : filter_linear_mipmap, repeat_enable; uniform vec3 t = vec3(1.0); uniform float slab = 0.0; void fragment() { vec3 k = COLOR.rgb * t; float g = texture(n, UV / 9.0).g * 0.6 + texture(n, UV / 1.1).b * 0.4; vec2 f = abs(fract(UV / 1.5) - 0.5); ALBEDO = k * mix(0.72, 1.12, g) * (1.0 - slab * 0.4 * step(0.492, max(f.x, f.y))); ROUGHNESS = 0.9; }"
		m.set_shader_parameter("n", noise); m.set_shader_parameter("t", {"concrete": Vector3(0.36, 0.35, 0.32)}.get(n, Vector3.ONE)); m.set_shader_parameter("slab", 1.0 if n == "walk" else 0.0); mats[n] = m
	var scenes := []
	for l in 2:
		var gd := GLTFDocument.new(); var st := GLTFState.new(); gd.append_from_file(dir.path_join("street_%d.glb" % l), st); var sc := gd.generate_scene(st); root.add_child(sc); scenes.append(sc); sc.hide()
		for mi: MeshInstance3D in sc.find_children("*", "MeshInstance3D", true, false):
			for i in mi.mesh.get_surface_count(): mi.set_surface_override_material(i, mats.get(mi.mesh.surface_get_material(i).resource_name, mats.wall))
	var env := Environment.new(); env.background_mode = Environment.BG_SKY; env.sky = Sky.new(); var sm := ProceduralSkyMaterial.new(); env.sky.sky_material = sm
	env.ambient_light_source = Environment.AMBIENT_SOURCE_SKY; env.tonemap_mode = Environment.TONE_MAPPER_AGX; env.ssao_enabled = true; env.ssao_radius = 1.5; env.glow_enabled = true; env.glow_intensity = 0.4
	var attr := CameraAttributesPhysical.new(); attr.auto_exposure_enabled = false
	var we := WorldEnvironment.new(); we.environment = env; we.camera_attributes = attr; root.add_child(we)
	var sun := DirectionalLight3D.new(); sun.shadow_enabled = true; sun.directional_shadow_max_distance = 160.0; root.add_child(sun)
	var lamps := Node3D.new(); root.add_child(lamps)
	for i in 14:
		var s := SpotLight3D.new(); s.position = Vector3(-140 + i * 29, 8.5, 6.6 * (1 if i % 2 else -1)); s.rotation = Vector3(-PI / 2, 0, 0); s.spot_angle = 70; s.spot_range = 26; s.light_intensity_lumens = 9000; s.light_color = Color(1, 0.86, 0.66); lamps.add_child(s)
	var cam := Camera3D.new(); root.add_child(cam); cam.make_current()
	var o := a.slice(2)
	while o.size() >= 10:
		var f := Array(o.slice(1, 10)).map(func(s: String) -> float: return float(s))
		cam.position = Vector3(f[0], f[2], f[1]); cam.look_at(Vector3(f[3], f[5], f[4])); cam.fov = f[6]
		var night := f[7] > 19.5 or f[7] < 5.0; var low := f[7] > 17.0 and not night
		sun.visible = not night; lamps.visible = night
		sun.rotation = Vector3(deg_to_rad(-12.0 if low else -48.0), deg_to_rad(-52.0 if low else -28.0), 0); sun.light_intensity_lux = 22000.0 if low else 85000.0; sun.light_color = Color(1, 0.72, 0.45) if low else Color(1, 0.96, 0.9); sun.light_angular_distance = 0.5
		sm.sky_top_color = Color(0.02, 0.022, 0.035) if night else Color(0.22, 0.40, 0.68); sm.sky_horizon_color = Color(0.10, 0.09, 0.08) if night else Color(0.72, 0.78, 0.84); sm.ground_horizon_color = sm.sky_horizon_color; sm.ground_bottom_color = Color(0.03, 0.03, 0.03) if night else Color(0.30, 0.29, 0.27)
		env.background_intensity = 3.0 if night else 2600.0 if low else 9000.0
		attr.exposure_sensitivity = 1600.0 if night else 100.0; attr.exposure_shutter_speed = 40.0 if night else 125.0 if low else 250.0; attr.exposure_aperture = 2.0 if night else 5.6 if low else 8.0
		RenderingServer.global_shader_parameter_set("p992_night", 1.0 if night else 0.0)
		for k in ["home", "shop", "office"]: RenderingServer.global_shader_parameter_set("p992_lit_" + k, 0.5 if night else 0.05)
		for l in 2: scenes[l].visible = l == int(f[8])
		for i in 5: await process_frame
		await RenderingServer.frame_post_draw
		root.get_texture().get_image().save_png(dir.path_join(o[0] + ".png")); print("shot ", o[0]); o = o.slice(10)
	quit()
