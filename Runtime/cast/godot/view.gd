extends Node3D
## Close look without a city: tools/play.sh res://cast/view.tscn 1200x500 -- --out=/abs/a.png --people=summer [--clips=walk_walk,wait,...] [--dist=8] [--night] [--spin=0] | --actor=<name> [--at=seconds] [--dist=..] [--high=..]
func arg(k: String, d := "") -> String:
	for a in OS.get_cmdline_user_args(): if a.begins_with("--" + k): return a.get_slice("=", 1) if "=" in a else "1"
	return d

func _ready() -> void:
	var night := arg("night") != ""; var env := WorldEnvironment.new(); var e := Environment.new(); var sky := Sky.new(); var sm := ProceduralSkyMaterial.new(); sky.sky_material = sm; e.background_mode = Environment.BG_SKY; e.sky = sky; e.ambient_light_source = Environment.AMBIENT_SOURCE_SKY; e.tonemap_mode = Environment.TONE_MAPPER_AGX
	if night: sm.sky_top_color = Color(0.01, 0.012, 0.03); sm.sky_horizon_color = Color(0.05, 0.04, 0.05); sm.ground_horizon_color = Color(0.03, 0.03, 0.03); sm.ground_bottom_color = Color.BLACK
	e.ssao_enabled = true; env.environment = e; add_child(env)
	var sun := DirectionalLight3D.new(); sun.rotation = Vector3(-0.8, 0.7, 0.0); sun.light_energy = 0.05 if night else 2.2; sun.shadow_enabled = true; sun.light_intensity_lux = 1.0; e.background_intensity = 1.0; sun.directional_shadow_max_distance = 90.0; add_child(sun)
	var g := MeshInstance3D.new(); var pm := PlaneMesh.new(); pm.size = Vector2(900, 900); g.mesh = pm; var gm := StandardMaterial3D.new(); gm.albedo_color = Color(0.22, 0.22, 0.21); gm.roughness = 0.9; g.material_override = gm; add_child(g)
	RenderingServer.global_shader_parameter_set("p992_night", 1.0 if night else 0.0)
	var cam := Camera3D.new(); add_child(cam); cam.fov = 40.0; cam.far = 20000.0; var d := float(arg("dist", "8")); var at := float(arg("at", "0")); cam.position = Vector3(0, float(arg("high", "1.6")), d); cam.look_at(Vector3(0, float(arg("aim", "0.9")), 0)); cam.current = true
	get_viewport().msaa_3d = Viewport.MSAA_4X
	if arg("people") != "":
		var c := CastCrowd.new(); add_child(c); c.load_season(arg("people")); var clips := arg("clips", "walk_walk,wait,phone,chat,sit_sit,sit_phone,walk_coffee,walk_umbrella").split(","); var n := int(arg("n", "10")); var first := int(arg("first", "0")); var lod := float(arg("far", "0"))
		for i in n:
			var b := (first + i) % c.bodies.size(); var clip := clips[i % clips.size()]
			if not c.has_clip(b, clip): clip = "wait"
			c.add(b, i % 16, Vector3((i - (n - 1) * 0.5) * 0.95, 0, 0), PI + 0.5 * sin(i * 2.1) + float(arg("spin", "0")), c.row(b, clip, i * 0.37 + at), 0, 0, lod, "umbrella" in clip)
		c.flush()
	if arg("sky") != "":                                     # --sky=drones:11:900
		var v := arg("sky").split(":"); var n := CastSkyShow.new(); add_child(n); var c := {"x": 0.0, "y": 0.0, "z": 0.0, "fwd": Vector2(0, -1), "origin": [0.0, 0.0, 0.0], "eye": cam.position, "night": 1.0 if night else 0.0, "sun": Vector3(0.3, 0.3, 0.9)}
		n.start({"f": v[0], "e": {"seed": 5, "distance": float(v[2]), "bearing": 0.0}}, Vector3.FORWARD, c); cam.fov = 54.0; cam.keep_aspect = Camera3D.KEEP_WIDTH
		for i in 6: n.run(float(v[1]) + i * 0.02, 0.02, c, null); await RenderingServer.frame_post_draw
		if n.pts: print("CAST first ", n.pts.multimesh.get_instance_transform(3), n.pts.multimesh.get_instance_color(3))
	if arg("sheet") != "":                                  # name:seconds:distance:camera height:aim height:turn, ... -> one picture each, joined in rows of --cols
		var shots: Array[Image] = []
		for q in arg("sheet").split(","):
			var v := q.split(":"); var a: Node3D = load("res://cast/actor.gd").new(); add_child(a)
			if not a.open(v[0], v[0] == "holo_fish"): print("CAST missing ", v[0]); continue
			cam.position = Vector3(0, float(v[3]), float(v[2])); cam.look_at(Vector3(0, float(v[4]), 0)); a.rotation.y = float(v[5]); a.at(float(v[1])); g.position.y = float(v[6]) if v.size() > 6 else 0.0
			for i in 3: await RenderingServer.frame_post_draw
			shots.append(get_viewport().get_texture().get_image()); a.queue_free()
		var cols := int(arg("cols", "4")); var w := shots[0].get_width(); var h := shots[0].get_height(); var all := Image.create_empty(w * cols, h * ceili(shots.size() / float(cols)), false, shots[0].get_format())
		for i in shots.size(): all.blit_rect(shots[i], Rect2i(0, 0, w, h), Vector2i(i % cols * w, i / cols * h))
		all.save_png(arg("out")); print("CAST sheet"); get_tree().quit(); return
	if arg("actor") != "":
		var s: Node3D = load("res://cast/actor.gd").new(); add_child(s); s.open(arg("actor")); s.rotation.y = float(arg("spin", "0")); s.at(at)
	for i in 5: await RenderingServer.frame_post_draw
	get_viewport().get_texture().get_image().save_png(arg("out", "user://view.png")); print("CAST view"); get_tree().quit()
