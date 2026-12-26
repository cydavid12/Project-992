extends Node3D
## Close look without a city: tools/play.sh res://cast/view.tscn 1200x500 -- --out=/abs/a.png --people=summer [--clips=walk_walk,wait,...] [--dist=8] [--night] [--spin=0] | --actor=<name> [--at=seconds] [--dist=..] [--high=..]
func arg(k: String, d := "") -> String:
	for a in OS.get_cmdline_user_args(): if a.begins_with("--" + k): return a.get_slice("=", 1) if "=" in a else "1"
	return d

## The light of a clear Miami day or a street at night, for looks without the app's own rig.
func _daylight(sm: ProceduralSkyMaterial, sun: DirectionalLight3D, e: Environment, dark: bool) -> void:
	RenderingServer.global_shader_parameter_set("p992_night", 1.0 if dark else 0.0); sun.rotation = Vector3(-0.85, float(arg("sun", "0.7")), 0.0); sun.light_color = Color(1.0, 0.94, 0.85)
	if dark: sm.sky_top_color = Color(0.01, 0.012, 0.03); sm.sky_horizon_color = Color(0.05, 0.04, 0.05); sm.ground_horizon_color = Color(0.03, 0.03, 0.03); sm.ground_bottom_color = Color.BLACK; sun.light_energy = 0.03; e.tonemap_exposure = 1.0
	else: sm.sky_top_color = Color(0.16, 0.34, 0.70); sm.sky_horizon_color = Color(0.62, 0.74, 0.88); sm.ground_horizon_color = Color(0.55, 0.52, 0.48); sm.ground_bottom_color = Color(0.40, 0.37, 0.33); sun.light_energy = 4.2; e.tonemap_exposure = 1.25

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
	if arg("street") != "":                                  # --street=metres:hour:seconds:night[:rain], ... -> a plain street with its people, from the height and with the lens of the drive; out_0.png, out_1.png ...
		var S: GDScript = load("res://cast/street_sample.gd"); S.write("user://sample"); var p := CastPeople.new(); add_child(p); p.open(ProjectSettings.globalize_path("user://sample"), int(arg("seed", "5"))); p.dress(28.0); cam.fov = 41.0; gm.albedo_color = Color(0.20, 0.20, 0.205); var made: Array[Node] = []; var k := 0
		for side: float in [-1.0, 1.0]:
			for q: Array in [[Vector3(5.6, 0.30, 330.0), Vector3(side * 9.0, 0.0, 0.0), Color(0.56, 0.47, 0.42)], [Vector3(0.4, 4.2, 330.0), Vector3(side * 11.8, 2.1, 0.0), Color(0.80, 0.74, 0.66) if side > 0.0 else Color(0.62, 0.76, 0.74)]]:
				var bx := MeshInstance3D.new(); var bm := BoxMesh.new(); bm.size = q[0]; bx.mesh = bm; var m2 := StandardMaterial3D.new(); m2.albedo_color = q[2]; m2.roughness = 0.9; bx.material_override = m2; bx.position = q[1]; add_child(bx); made.append(bx)
		for w in arg("street").split(","):
			var v := w.split(":"); var z := float(v[0]); var dark := int(v[3]) > 0; var wet := float(v[4]) if v.size() > 4 else 0.0; var lamps: Array[Node] = []; cam.position = Vector3(1.2, 1.9, z + 5.0); cam.look_at(Vector3(1.2, 1.45, z - 30.0)); _daylight(sm, sun, e, dark); RenderingServer.global_shader_parameter_set("p992_wetness", wet)
			if dark: for i in 12: var l := OmniLight3D.new(); l.light_color = Color(1.0, 0.72, 0.42); l.light_energy = 9.0; l.omni_range = 16.0; l.position = Vector3(-6.6 if i % 2 else 6.6, 4.6, z - i * 11.0); l.shadow_enabled = i < 3; add_child(l); lamps.append(l)
			for f in int(float(v[2]) * 30.0): p.step(1.0 / 30.0, S.ctx(z, cam.position, float(v[1]), f == 0, wet))
			for f in 4: p.step(1.0 / 30.0, S.ctx(z, cam.position, float(v[1]), false, wet)); await RenderingServer.frame_post_draw
			get_viewport().get_texture().get_image().save_png(arg("out").get_basename() + "_%d.png" % k); k += 1; print("CAST street ", p.walkers.size(), " ", p.still.size())
			for l in lamps: l.queue_free()
		for n in made: n.queue_free()
		p.queue_free(); RenderingServer.global_shader_parameter_set("p992_wetness", 0.0)
		if arg("folk") == "": get_tree().quit(); return
	if arg("folk") != "":                                    # --folk=first:count:step:metres:level metres:turn:set of colours:clip|clip, ... -> rows of one picture, with the light of a clear Miami day
		var c := CastCrowd.new(); add_child(c); c.load_season("summer"); var shots: Array[Image] = []; cam.fov = 24.0; gm.albedo_color = Color(0.56, 0.52, 0.47)
		_daylight(sm, sun, e, night)
		for q in arg("folk").split(","):
			var v := q.split(":"); var clips := v[7].split("|"); var n := int(v[1]); var d2 := float(v[3]); cam.position = Vector3(0, 1.5, d2); cam.look_at(Vector3(0, 0.95, 0))
			for f in 4:
				for i in n:
					var b := (int(v[0]) + i * int(v[2])) % c.bodies.size(); var clip := clips[i % clips.size()]
					if not c.has_clip(b, clip): clip = "wait"
					c.add(b, (int(v[6]) + i * 5) % 16, Vector3((i - (n - 1) * 0.5) * 0.80, 0, 0.25 * sin(i * 2.3)), PI + 0.6 * sin(i * 2.1) + float(v[5]), c.row(b, clip, i * 0.37 + at), 0, 0, float(v[4]), false, i + 1, i % 3)
				c.flush(); await RenderingServer.frame_post_draw
			shots.append(get_viewport().get_texture().get_image())
		var w := shots[0].get_width(); var h := shots[0].get_height(); var all := Image.create_empty(w, h * shots.size(), false, shots[0].get_format())
		for i in shots.size(): all.blit_rect(shots[i], Rect2i(0, 0, w, h), Vector2i(0, i * h))
		all.save_png(arg("out")); print("CAST folk"); get_tree().quit(); return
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
