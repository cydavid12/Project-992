extends SceneTree
## Pictures of the test street: -- for each picture: <glb,glb..> <x,y,z> <x,y,z> <sun height> <sun direction> (degrees; height under 0 = night) <out.png>
var tex := {}
func _init() -> void: run.call_deferred()
func png(n: String) -> Texture2D:
	if not tex.has(n):
		var i := Image.load_from_file("res://%s.png" % n); i.generate_mipmaps(); tex[n] = ImageTexture.create_from_image(i)
	return tex[n]
func material(n: String) -> Material:
	var map := {"barrier": "wall", "roof": "ground", "roof_tile": "wall", "roof_unit": "trim", "rail_glass": "glass", "corrugated": "sheet", "roller": "sheet", "concrete": "wall"}
	var s: String = map.get(n, n); var m := ShaderMaterial.new(); m.shader = load("res://%s.gdshader" % s)
	for u in m.shader.get_shader_uniform_list():
		var t: String = {"noise_t": "noise_a", "a_t": "signs_a" if s == "sign" else ("keystone_a" if s == "keystone" else "plaster_a"), "n_t": "keystone_n" if s == "keystone" else "plaster_n", "g_t": "grime_a", "shops_t": "shops_a"}.get(u.name, "")
		if t != "": m.set_shader_parameter(u.name, png(t))
	return m
func plain(c: Color, r := 0.9) -> StandardMaterial3D:
	var m := StandardMaterial3D.new(); m.albedo_color = c; m.roughness = r; return m
func v3(s: String) -> Vector3:
	var a := s.split(","); return Vector3(float(a[0]), float(a[1]), float(a[2]))
func houses(w: Node3D, o: Vector3, list: String) -> Array:
	var r := []
	for f in list.split(","):
		var d := GLTFDocument.new(); var st := GLTFState.new(); d.append_from_file("res://" + f, st); var g := d.generate_scene(st); w.add_child(g); r.append(g); g.position = -o
		for mi: MeshInstance3D in g.find_children("*", "MeshInstance3D", true, false):
			for i in mi.mesh.get_surface_count(): mi.set_surface_override_material(i, material(mi.mesh.surface_get_material(i).resource_name))
	return r
func run() -> void:
	var a := OS.get_cmdline_user_args(); var w := Node3D.new(); root.add_child(w); var o := v3(a[1]); var shown := ""; var now: Array = []; o.y = 0.0
	var gr := MeshInstance3D.new(); var pm := PlaneMesh.new(); pm.size = Vector2(3000, 3000); gr.mesh = pm; gr.position.y = 1.75; gr.material_override = plain(Color(0.62, 0.52, 0.47)); w.add_child(gr)
	var road: Array = JSON.parse_string(FileAccess.get_file_as_string("res://road.json")); var sf := SurfaceTool.new(); sf.begin(Mesh.PRIMITIVE_TRIANGLES)
	for i in range(1, road.size()):
		var p := Vector2(road[i - 1][0], -road[i - 1][1]); var q := Vector2(road[i][0], -road[i][1]); var n := (q - p).normalized().orthogonal() * 6.0
		for c: Vector2 in [p - n, q + n, q - n, p - n, p + n, q + n]: sf.set_normal(Vector3.UP); sf.add_vertex(Vector3(c.x - o.x, 1.79, c.y - o.z))
	var rm := MeshInstance3D.new(); rm.mesh = sf.commit(); rm.material_override = plain(Color(0.4, 0.39, 0.38)); (rm.material_override as StandardMaterial3D).cull_mode = BaseMaterial3D.CULL_DISABLED; w.add_child(rm)
	var sun := DirectionalLight3D.new(); sun.shadow_enabled = true; sun.directional_shadow_max_distance = 220.0; sun.light_angular_distance = 0.5; w.add_child(sun)
	var we := WorldEnvironment.new(); var e := Environment.new(); var sky := Sky.new(); var ps := ProceduralSkyMaterial.new(); sky.sky_material = ps; e.sky = sky; e.background_mode = Environment.BG_SKY; e.tonemap_mode = Environment.TONE_MAPPER_AGX; e.ssao_enabled = true; e.glow_enabled = true; we.environment = e; w.add_child(we)
	var rig: Node3D = null      # the real sky and light, when the project has rt/light beside the houses
	if ResourceLoader.exists("res://light/light_rig.gd"): we.queue_free(); sun.queue_free(); rig = load("res://light/light_rig.gd").new(); rig.set("quality", "test"); root.add_child(rig)
	var cam := Camera3D.new(); cam.fov = 48.0; cam.far = 1500.0; w.add_child(cam); cam.make_current(); ps.ground_horizon_color = Color(0.6, 0.6, 0.6)
	var i := 1
	while i + 4 < a.size():
		if a[i - 1] != shown:
			for g: Node in now: g.free()
			now = houses(w, o, a[i - 1]); shown = a[i - 1]
		var eye := v3(a[i]) - o; var at := v3(a[i + 1]) - o; var h := float(a[i + 2]); cam.look_at_from_position(eye, at)
		if rig:      # <sun height> is then the hour of the day
			rig.set_time({"year": 2026, "month": 12, "day": 25}, h); rig.utc = -1.0; rig.set_weather("clear", 0.0); rig.snap()
			for f in 16: RenderingServer.global_shader_parameter_set("p992_night", rig.lamp_level); await process_frame
			await RenderingServer.frame_post_draw; root.get_texture().get_image().save_png(a[i + 4]); i += 6; print("saved ", a[i - 2]); continue
		sun.visible = h > 0.0; sun.rotation_degrees = Vector3(-h, float(a[i + 3]), 0.0); sun.light_energy = 2.6; sun.light_color = Color(1, 0.95, 0.87) if h > 20.0 else Color(1, 0.75, 0.5); e.ambient_light_source = Environment.AMBIENT_SOURCE_SKY; e.ambient_light_sky_contribution = 1.0
		ps.sky_top_color = Color(0.2, 0.4, 0.75) if h > 0.0 else Color(0.01, 0.012, 0.03); ps.sky_horizon_color = Color(0.62, 0.72, 0.82) if h > 0.0 else Color(0.03, 0.03, 0.05); e.background_energy_multiplier = 1.0 if h > 0.0 else 0.6; e.tonemap_exposure = 1.0 if h > 0.0 else 0.4
		RenderingServer.global_shader_parameter_set("p992_night", 0.0 if h > 0.0 else 1.0)
		for f in 5: await process_frame
		root.get_texture().get_image().save_png(a[i + 4]); i += 6; print("saved ", a[i - 2])
	quit()
