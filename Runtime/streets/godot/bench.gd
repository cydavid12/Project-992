extends SceneTree
## gdr --path godot -s bench.gd -- glb=<abs> cam=x,y,z,yaw,pitch,fov out=<png> [region=miami] [sky=<hdr>] [sun=elev,azim,energy] [size=1280x720] [wetness=..] [puddles=..] [place=<json>] several cams: cam=..;.. -> out_0.png
func _initialize():
	if not FileAccess.file_exists(_sky()): printerr("ERROR: no sky file"); quit(1); return
	var a := {}
	for s in OS.get_cmdline_user_args(): var k := s.split("=", true, 1); a[k[0]] = k[1]
	var sz: PackedStringArray = a.get("size", "1280x720").split("x")
	var vp := SubViewport.new(); vp.size = Vector2i(int(sz[0]), int(sz[1])); vp.render_target_update_mode = SubViewport.UPDATE_ALWAYS; vp.msaa_3d = Viewport.MSAA_2X; root.add_child(vp)
	var kit = load("res://streets/street_kit.gd").new(a.get("region", "miami"))
	for w in ["wetness", "puddles", "rain", "snow", "sand"]: if a.has(w): kit.weather(w, float(a[w]))
	if a.get("glb", "none") != "none": vp.add_child(kit.load_glb(a["glb"]))
	if a.has("place") and kit.has_method("furnish"): vp.add_child(kit.furnish(a["place"]))
	kit.mats["furniture"].set_shader_parameter("nits", .0004)   # the bench has no physical light units
	var e := Environment.new(); var sky := Sky.new(); var pm := PanoramaSkyMaterial.new()
	pm.panorama = ImageTexture.create_from_image(Image.load_from_file(a["sky"])); pm.energy_multiplier = float(a.get("skye", "1.0")); sky.sky_material = pm; sky.radiance_size = Sky.RADIANCE_SIZE_256; e.sky = sky; e.background_mode = Environment.BG_SKY
	e.ambient_light_source = Environment.AMBIENT_SOURCE_SKY; e.tonemap_mode = Environment.TONE_MAPPER_AGX; e.tonemap_exposure = float(a.get("exposure", "1.0")); e.ssao_enabled = true; e.ssao_radius = 1.2; e.ssao_intensity = 2.0
	e.ssr_enabled = a.has("wetness"); e.fog_enabled = true; e.fog_density = .0006; e.fog_light_color = Color(.75, .82, .9); e.fog_sky_affect = 0.
	var we := WorldEnvironment.new(); we.environment = e; vp.add_child(we)
	if a.has("sun"):
		var p: PackedStringArray = a["sun"].split(","); var l := DirectionalLight3D.new(); l.rotation_degrees = Vector3(-float(p[0]), float(p[1]), 0); l.light_energy = float(p[2]); l.light_color = Color(1, .95, .87); l.shadow_enabled = true
		l.directional_shadow_max_distance = 120.; l.light_angular_distance = .5; l.shadow_blur = 1.; vp.add_child(l)
	RenderingServer.directional_shadow_atlas_set_size(4096, true)
	var g := MeshInstance3D.new(); var gp := PlaneMesh.new(); gp.size = Vector2(900, 900); g.mesh = gp; g.position.y = -.25; var gm := StandardMaterial3D.new(); gm.albedo_color = Color(.22, .27, .14); g.material_override = gm; vp.add_child(g)
	if a.has("night"): kit.set_night(float(a["night"]))
	# Emission does not light the road. Lamps from furniture.json, model axes (x, y toward the arm, z up) swung into Godot like the mesh.
	if a.has("night") and float(a["night"]) > 0.2 and a.has("place"):
		var info: Dictionary = JSON.parse_string(FileAccess.get_file_as_string("res://streets/gen/furniture.json"))
		var items: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(a["place"]))["items"]
		var energy := float(a.get("lamp", "4.5")) * float(a["night"])
		for asset in items:
			if not info.has(asset): continue
			var lamps: Array = info[asset].get("lamps", [])
			if lamps.is_empty(): continue
			for it in items[asset]:
				var b := Basis.from_euler(Vector3(deg_to_rad(float(it[9])), deg_to_rad(float(it[3])), deg_to_rad(float(it[10])))).scaled(Vector3.ONE * float(it[4]))
				var base := Vector3(float(it[0]), float(it[1]), float(it[2]))
				for lp in lamps:
					var om := OmniLight3D.new(); om.position = base + b * Vector3(float(lp[0]), float(lp[2]), -float(lp[1]))
					om.light_color = Color(1., .78, .52); om.light_energy = energy; om.omni_range = 18.; om.omni_attenuation = 1.4; om.shadow_enabled = false
					vp.add_child(om)
	var cam := Camera3D.new(); cam.far = 1500; vp.add_child(cam); cam.current = true; var i := 0; var cams: PackedStringArray = a["cam"].split(";")
	for c in cams:
		var p := c.split(","); cam.position = Vector3(float(p[0]), float(p[2]), -float(p[1])); cam.rotation_degrees = Vector3(float(p[4]), -float(p[3]), 0); cam.fov = float(p[5])
		for f in (5 if i == 0 else 3): await process_frame
		vp.get_texture().get_image().save_png(a["out"].replace(".png", ("_%d" % i if cams.size() > 1 else "") + ".png")); i += 1
	quit()
func _sky() -> String:
	for s in OS.get_cmdline_user_args(): if s.begins_with("sky="): return s.substr(4)
	return ""
