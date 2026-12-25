extends SceneTree
## Pictures of the grime bench: -- <old|new|bare> <out folder> [view ...]. Same cameras for all three.
const VIEW := {   # eye, target (x east, up, -north), sun height, sun direction
	"wall_noon": [Vector3(6, 1.5, 0.5), Vector3(11.5, 4.6, -10), 48.0, 150.0], "wall_low": [Vector3(45, 1.5, 1.0), Vector3(52, 4.8, -10), 14.0, 112.0],
	"south_shade": [Vector3(26, 1.5, -1.0), Vector3(33, 4.4, 10), 40.0, 150.0], "street": [Vector3(-9, 2.1, 2.2), Vector3(40, 3.2, -4), 34.0, 118.0], "shops": [Vector3(66, 1.6, 1.5), Vector3(78, 3.4, -10), 45.0, 200.0],
	"foot": [Vector3(20, 1.1, -5.4), Vector3(24.5, 1.0, -10.2), 40.0, 150.0], "barrier": [Vector3(-46, 1.4, -0.5), Vector3(-36, 0.4, -5.5), 38.0, 140.0], "kerb": [Vector3(18, 1.2, -3.4), Vector3(23, 0.0, -6.2), 38.0, 150.0],
	"posts": [Vector3(-13.0, 1.45, -4.2), Vector3(-10.2, 1.0, -9.0), 40.0, 145.0], "night": [Vector3(-2, 1.6, 2.0), Vector3(12, 3.6, -10), -1.0, 0.0]}
var tex := {}; var kind := "new"
func _init() -> void: run.call_deferred()
func png(n: String) -> Texture2D:
	if not tex.has(n): var i := Image.load_from_file("res://%s.png" % n); i.generate_mipmaps(); tex[n] = ImageTexture.create_from_image(i)
	return tex[n]
func plain(c: Color, r := 0.9) -> StandardMaterial3D:
	var m := StandardMaterial3D.new(); m.albedo_color = c; m.roughness = r; return m
func material(n: String) -> Material:
	if n == "kerb": return plain(Color(0.60, 0.58, 0.54))
	if n == "grime":
		if kind != "new": var z := plain(Color(0, 0, 0, 0)); z.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA; return z
		var g := ShaderMaterial.new(); g.shader = load("res://new_grime.gdshader"); g.set_shader_parameter("a_t", png("grime_decals_a")); g.render_priority = -2; return g
	var s: String = {"barrier": "wall", "roof": "ground", "roof_tile": "wall", "roof_unit": "trim", "rail_glass": "glass", "corrugated": "sheet", "roller": "sheet", "concrete": "wall"}.get(n, n)
	var m := ShaderMaterial.new(); m.shader = load("res://%s_%s.gdshader" % ["old" if kind == "old" else "new", s])
	for u in m.shader.get_shader_uniform_list():
		var t: String = {"noise_t": "noise_a", "a_t": "signs_a" if s == "sign" else "plaster_a", "n_t": "plaster_n", "g_t": "grime_a", "shops_t": "shops_a"}.get(u.name, "")
		if t != "": m.set_shader_parameter(u.name, png(t))
	return m
func slab(w: Node3D, c: Vector3, s: Vector2, m: Material) -> void:
	var g := MeshInstance3D.new(); var p := PlaneMesh.new(); p.size = s; g.mesh = p; g.position = c; g.material_override = m; w.add_child(g)
## Street furniture of rt/streets, when cache/bench/grime/furniture holds its models: one of each in a row, the wear growing to the right.
func posts(w: Node3D) -> void:
	var l := ["lamp_cobra", "hydrant", "sign_us_stop", "signal_ped_post", "bollard_yellow", "signal_mast", "sign_us_no_parking", "mailbox", "lamp_highway", "cabinet", "hydrant", "sign_us_stop"]; var i := 0
	var m := ShaderMaterial.new(); m.shader = load("res://%s_furniture.gdshader" % ["old" if kind == "old" else "new"]); if FileAccess.file_exists("res://signs.png"): m.set_shader_parameter("signs_tex", png("signs"))
	for a: String in l:
		var d := GLTFDocument.new(); var st := GLTFState.new(); if not FileAccess.file_exists("res://furniture/%s.glb" % a) or d.append_from_file("res://furniture/%s.glb" % a, st) != OK: continue
		for n: Node in d.generate_scene(st).get_children():
			if not "_LOD0" in String(n.name) or "_pane" in String(n.name): continue
			var mm := MultiMesh.new(); mm.transform_format = MultiMesh.TRANSFORM_3D; mm.use_custom_data = true; mm.mesh = n.mesh; mm.instance_count = 1; mm.set_instance_transform(0, Transform3D(Basis(), Vector3(-13.6 + i * 0.95, 0.15, -8.6 - (i % 2) * 0.9))); mm.set_instance_custom_data(0, Color(0.75, fposmod(i * 0.377, 1.0), 0, 0.1 + 0.8 * i / l.size()))
			var mi := MultiMeshInstance3D.new(); mi.multimesh = mm; mi.material_override = m; w.add_child(mi)
		i += 1
func run() -> void:
	var a := OS.get_cmdline_user_args(); kind = a[0]; var w := Node3D.new(); root.add_child(w)
	var d := GLTFDocument.new(); var st := GLTFState.new(); d.append_from_file("res://street.glb", st); var g := d.generate_scene(st); w.add_child(g)
	for mi: MeshInstance3D in g.find_children("*", "MeshInstance3D", true, false):
		for i in mi.mesh.get_surface_count(): mi.set_surface_override_material(i, material(mi.mesh.surface_get_material(i).resource_name))
	slab(w, Vector3(40, 0, 0), Vector2(400, 12), plain(Color(0.38, 0.375, 0.37)))
	for z in [-1, 1]: slab(w, Vector3(40, 0.149, z * 106.14), Vector2(400, 200), plain(Color(0.62, 0.55, 0.50)))
	posts(w)
	var sun := DirectionalLight3D.new(); sun.shadow_enabled = true; sun.directional_shadow_max_distance = 160.0; sun.light_angular_distance = 0.5; w.add_child(sun)
	var we := WorldEnvironment.new(); var e := Environment.new(); var sky := Sky.new(); var ps := ProceduralSkyMaterial.new(); sky.sky_material = ps; e.sky = sky; e.background_mode = Environment.BG_SKY; e.tonemap_mode = Environment.TONE_MAPPER_AGX; e.ssao_enabled = true; we.environment = e; w.add_child(we)
	var lamp := OmniLight3D.new(); lamp.position = Vector3(8, 6.5, -6.6); lamp.omni_range = 22.0; lamp.light_energy = 6.0; lamp.light_color = Color(1, 0.83, 0.62); lamp.shadow_enabled = true; w.add_child(lamp)
	var cam := Camera3D.new(); cam.fov = 46.0; cam.far = 1200.0; w.add_child(cam); cam.make_current()
	for v: String in (a.slice(2) if a.size() > 2 else PackedStringArray(VIEW.keys())):
		var q: Array = VIEW[v]; var day: bool = q[2] > 0.0; cam.look_at_from_position(q[0], q[1]); sun.visible = day; lamp.visible = not day; sun.rotation_degrees = Vector3(-q[2], q[3], 0.0); sun.light_energy = 2.3; sun.light_color = Color(1, 0.95, 0.87) if q[2] > 20.0 else Color(1, 0.78, 0.55)
		ps.sky_top_color = Color(0.2, 0.4, 0.75) if day else Color(0.01, 0.012, 0.03); ps.sky_horizon_color = Color(0.66, 0.74, 0.82) if day else Color(0.03, 0.03, 0.05); ps.ground_horizon_color = ps.sky_horizon_color * 0.8; e.tonemap_exposure = 0.9 if day else 0.8
		RenderingServer.global_shader_parameter_set("p992_night", 0.0 if day else 1.0)
		for f in 4: await process_frame
		root.get_texture().get_image().save_png("%s/%s_%s.png" % [a[1], v, kind])
	quit()
