extends SceneTree
## The probes alone in a short street of blocks, no light rig, for a crowded machine: does a picture taken one face a frame look like the engine's own, and does the car's own come nearer to the truth?
## Tools/draw --path Runtime/light/test -s probe_mini.gd -- PREFIX [direct,spread]      writes PREFIX_direct.png, _spread.png, _truth.png (a probe exactly where the car stands) and prints the differences on the car
var car: MeshInstance3D
var cam := Camera3D.new()

func _put(m: Mesh, c: Color, at: Vector3, rough := 0.9, metal := 0.0) -> MeshInstance3D:
	var s := StandardMaterial3D.new(); s.albedo_color = c; s.roughness = rough; s.metallic = metal; var n := MeshInstance3D.new(); n.mesh = m; n.material_override = s; n.position = at; root.add_child(n); return n

func _cube(s: Vector3) -> BoxMesh: var b := BoxMesh.new(); b.size = s; return b

func _shot(name_: String) -> Image:
	for i in 3: await process_frame
	await RenderingServer.frame_post_draw; var im := root.get_texture().get_image(); im.save_png("%s_%s.png" % [OS.get_cmdline_user_args()[0], name_]); print(name_, " ", Time.get_ticks_msec() / 1000, " s"); return im

func _init() -> void:
	root.size = Vector2i(480, 270); await process_frame
	var e := Environment.new(); var sky := Sky.new(); sky.sky_material = ProceduralSkyMaterial.new(); sky.radiance_size = Sky.RADIANCE_SIZE_64; e.background_mode = Environment.BG_SKY; e.sky = sky
	var physical := bool(ProjectSettings.get_setting("rendering/lights_and_shadows/use_physical_light_units")); var w := WorldEnvironment.new(); w.environment = e
	if physical: var ca := CameraAttributesPhysical.new(); ca.exposure_aperture = 4.0; ca.exposure_shutter_speed = 60.0; ca.exposure_sensitivity = 28.8; w.camera_attributes = ca; e.background_intensity = 4000.0
	root.add_child(w); var sun := DirectionalLight3D.new(); sun.rotation_degrees = Vector3(-42, 35, 0); sun.shadow_enabled = true; sun.directional_shadow_max_distance = 120.0; if physical: sun.light_intensity_lux = 12000.0
	root.add_child(sun); var r := RandomNumberGenerator.new(); r.seed = 5; _put(_cube(Vector3(200, 0.2, 300)), Color(0.24, 0.24, 0.24), Vector3(0, -0.1, -40))
	for side: float in [-1.0, 1.0]:
		var z := 70.0
		while z > -150.0:
			var l := r.randf_range(9, 16); var h := r.randf_range(6, 18); _put(_cube(Vector3(10, h, l - 0.5)), Color.from_hsv(r.randf(), 0.55, 0.85), Vector3(side * 17.0, h / 2, z - l / 2))
			for k in 2: _put(_cube(Vector3(0.1, 1.4, l * 0.6)), Color(0.05, 0.06, 0.07), Vector3(side * 11.95, 2.0 + 3.0 * k, z - l / 2), 0.2)
			z -= l
	var sp := SphereMesh.new(); sp.radius = 0.5; sp.height = 1.0; car = _put(sp, Color(0.85, 0.87, 0.9), Vector3(0, 0.62, 0), 0.04, 1.0); car.scale = Vector3(1.95, 1.15, 4.4); car.layers = 2
	cam.fov = 38; root.add_child(cam); cam.look_at_from_position(Vector3(0.6, 1.8, 6.2), Vector3(0, 0.7, 0)); cam.current = true
	var way := PackedVector3Array(); for i in range(1, 12): way.append(Vector3(0, 0, -10.0 * i))
	var got := {}
	var modes := Array(OS.get_cmdline_user_args()[1].split(",")) if OS.get_cmdline_user_args().size() > 1 else ["direct", "spread"]
	for mode: String in modes:
		var p := P992StreetProbes.new(); p.mirror = false; p.spread = mode == "spread"; p.car_step = 12.0; p.ahead = 0; p.behind = 1; root.add_child(p); var n := 0
		while not p.settled() and n < 120: p.update(Vector3(0, 0, maxf(14.0 - 1.4 * n, 0.0)), way, 0.7); await process_frame; n += 1      # the station lies 14 m behind; the car rolls to its place at 2 m/s, so its own picture is taken a few metres off, as in the app
		print(mode, " settled after ", n, " frames; probes ", p.get_children().filter(func(c: Node) -> bool: return c is ReflectionProbe).map(func(c: ReflectionProbe) -> String: return "%s at %s size %s" % [c.visible, c.position.snapped(Vector3.ONE * 0.1), c.size.snapped(Vector3.ONE * 0.1)]))
		if not p._car.is_empty(): print("the car's picture was taken %.1f m from where it stands" % absf(p._car[0].s - p._travel))
		if p._eye: print("metres to the houses left right ahead behind above ", p._eye._eyes.slice(0, 5).map(func(q: P992ProbeDepth) -> float: return snappedf(q.wall, 0.1)))
		got[mode] = await _shot(mode); p.queue_free(); await process_frame
	var t := ReflectionProbe.new(); t.size = Vector3(200, 200, 200); t.position = Vector3(0, 0.9, 0); t.max_distance = 220.0; t.cull_mask = 0xFFFFF & ~2; t.enable_shadows = true; root.add_child(t); for i in 12: await process_frame
	got.truth = await _shot("truth")
	for mode: String in modes:
		var d := 0.0; var k := 0
		for y in range(80, 230, 2): for x in range(150, 330, 2): var q: Color = got[mode].get_pixel(x, y); var u: Color = got.truth.get_pixel(x, y); d += (absf(q.r - u.r) + absf(q.g - u.g) + absf(q.b - u.b)) / 3.0; k += 1
		print("%s: %.1f %% of white from the truth round the car" % [mode, 100.0 * d / k])
	quit()
