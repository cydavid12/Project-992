extends SceneTree
## args: out_prefix mode hour [weather] [frames] : linear picture of the canyon in kcd/m2 (float) and a preview. mode: sky ssao sdfgi sdfgi_occ sdfgi_ssil rig
func _init():
	var a := OS.get_cmdline_user_args()
	root.size = Vector2i(384, 216)
	root.use_hdr_2d = true
	var rig := P992Light.new(); rig.quality = "test"
	var cam := Camera3D.new(); cam.position = Vector3(1.8, 1.5, 4); cam.fov = 58; cam.far = 4000; root.add_child(cam); cam.make_current()
	for b in JSON.parse_string(FileAccess.get_file_as_string("res://canyon.json")):
		var m := MeshInstance3D.new(); m.mesh = BoxMesh.new(); m.mesh.size = Vector3(b[1][0], b[1][1], b[1][2]); m.position = Vector3(b[0][0], b[0][1], b[0][2])
		var s := StandardMaterial3D.new(); s.albedo_color = Color(b[2][0], b[2][1], b[2][2]).linear_to_srgb(); s.roughness = 1.0; s.metallic_specular = 0.0
		m.material_override = s; m.gi_mode = GeometryInstance3D.GI_MODE_STATIC; root.add_child(m)
	rig.set_place("miami"); rig.set_weather(a[3] if a.size() > 3 else "clear", 0.0); rig.set_time({"year": 2026, "month": 12, "day": 25}, float(a[2]))
	root.add_child(rig)
	await process_frame
	root.size = Vector2i(384, 216)
	var e: Environment = rig.env
	rig.overlay.visible = false; rig.env.glow_enabled = false;e.tonemap_mode = Environment.TONE_MAPPER_LINEAR; rig.lens.enabled = false; rig.air.enabled = false
	var m: String = a[1]
	e.ssao_enabled = m != "sky"; e.ssil_enabled = "ssil" in m; e.sdfgi_enabled = "sdfgi" in m; e.sdfgi_use_occlusion = "occ" in m; e.sdfgi_bounce_feedback = 0.5
	if "fine" in m: e.sdfgi_min_cell_size = 0.2
	if m == "none": e.ambient_light_energy = 0.0; e.ambient_light_sky_contribution = 0.0; e.ambient_light_source = Environment.AMBIENT_SOURCE_DISABLED; e.ssao_enabled = false
	if "probe" in m:
		for z in [-6, -36, -72]:
			var r := ReflectionProbe.new(); r.position = Vector3(0, 3.0 if "low" in m else 6.0, z); r.size = Vector3(48, 90, 44); r.origin_offset = Vector3.ZERO; r.blend_distance = 8.0; r.max_distance = 300.0
			r.enable_shadows = true; r.box_projection = false; r.ambient_mode = ReflectionProbe.AMBIENT_ENVIRONMENT; r.update_mode = ReflectionProbe.UPDATE_ONCE; root.add_child(r)
	if "ao" in m.split("_"): e.ssao_radius = 6.0; e.ssao_intensity = 3.0; e.ssao_power = 1.3; e.ssil_radius = 8.0; e.ssil_intensity = 1.0
	if m == "chain":
		var c := P992StreetProbes.new(); c.ahead = 3; root.add_child(c); e.ssil_enabled = true; e.ssao_radius = 6.0; e.ssao_intensity = 3.0
		var way := PackedVector3Array()
		for i in 20: way.append(Vector3(1.8, 0, -10.0 * i))
		var n := 0
		while not c.settled() and n < 200: c.update(Vector3(1.8, 0, 2), way, 0.1); await process_frame; n += 1
		print("chain settled after ", n, " frames, probes ", c.get_child_count())
	else: for i in int(a[4]) if a.size() > 4 else 26: await process_frame
	await RenderingServer.frame_post_draw
	var im := root.get_texture().get_image(); im.convert(Image.FORMAT_RGBF)
	var v := im.get_data().to_float32_array(); var k: float = 1.0 / rig.kcd_to_picture()
	for i in v.size(): v[i] *= k
	var f := FileAccess.open("%s_%s.bin" % [a[0], m], FileAccess.WRITE); f.store_buffer(v.to_byte_array())
	var s: Vector3 = rig.sun_klux; var d: Vector3 = rig.state.sun_dir
	FileAccess.open(a[0] + "_light.json", FileAccess.WRITE).store_string(JSON.stringify([s.x, s.y, s.z, d.x, d.y, d.z]))
	quit()
