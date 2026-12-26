extends SceneTree
## Pictures of the packed test street (tools/bench_tile.py, then godot/pack.gd), to judge walls: same cameras for two packs.
##   Tools/draw --path <project with the app's shader globals> --script <abs>/wall_shot.gd -- <packed folder>/bench <out prefix> [view ...]      view: a name below, or its nine numbers with / between
const VIEW := {   # eye, target (x east, up, -north), sun height, sun direction, zoom angle
	"street": [Vector3(-2, 1.7, 20), Vector3(3, 4.5, -40), 38.0, 60.0, 55.0], "low": [Vector3(3, 1.7, 40), Vector3(-6, 5.0, -10), 13.0, -65.0, 55.0], "shade": [Vector3(3, 1.7, 30), Vector3(-9, 4.0, 0), 40.0, 90.0, 55.0],
	"wall5": [Vector3(7, 1.7, 8), Vector3(12, 2.6, 2), 30.0, 50.0, 60.0], "wall20": [Vector3(-9, 1.7, 40), Vector3(12, 5.0, 28), 45.0, 40.0, 50.0], "far": [Vector3(0, 6, 60), Vector3(2, 12, -300), 42.0, 40.0, 30.0], "back": [Vector3(-110, 1.7, 40), Vector3(-101, 4.5, 10), 40.0, 60.0, 60.0]}
func _init() -> void: run.call_deferred()
func run() -> void:
	var a := OS.get_cmdline_user_args(); var w := Node3D.new(); root.add_child(w)
	var at: Vector3 = VIEW[a[2]][0] if a.size() > 2 and VIEW.has(a[2]) else (Vector3(a[2].split_floats("/")[0], 0, a[2].split_floats("/")[2]) if a.size() > 2 else Vector3.ZERO)      # tiles round the first view
	for t: Dictionary in (JSON.parse_string(FileAccess.get_file_as_string(a[0].path_join("world.json"))) as Dictionary).tiles:
		if absf((int(t.x) + 0.5) * 256.0 - at.x) > 260.0 or absf((int(t.y) + 0.5) * 256.0 - at.z) > 260.0 or int(t.lods[0].level) > 0: continue
		var n: Node3D = (load(a[0].path_join(t.lods[0].file)) as PackedScene).instantiate(); n.position = Vector3(int(t.x) * 256, 0, int(t.y) * 256); w.add_child(n)
	print("loaded ", Time.get_ticks_msec())
	var sun := DirectionalLight3D.new(); sun.shadow_enabled = true; sun.directional_shadow_max_distance = 220.0; sun.light_angular_distance = 0.5; w.add_child(sun)
	var we := WorldEnvironment.new(); var e := Environment.new(); var sky := Sky.new(); var ps := ProceduralSkyMaterial.new(); sky.sky_material = ps; e.sky = sky; e.background_mode = Environment.BG_SKY; e.tonemap_mode = Environment.TONE_MAPPER_AGX; e.ssao_enabled = true; we.environment = e; w.add_child(we)
	ps.sky_top_color = Color(0.2, 0.4, 0.75); ps.sky_horizon_color = Color(0.66, 0.74, 0.82); ps.ground_horizon_color = Color(0.5, 0.52, 0.52); ps.ground_bottom_color = Color(0.32, 0.31, 0.29); e.tonemap_exposure = 0.72
	var cam := Camera3D.new(); cam.far = 3000.0; w.add_child(cam); cam.make_current()
	RenderingServer.global_shader_parameter_set("p992_night", 0.0); RenderingServer.global_shader_parameter_set("p992_wetness", 0.0)
	for v: String in (a.slice(2) if a.size() > 2 else PackedStringArray(VIEW.keys())):
		var q: Array = VIEW.get(v, [])
		if q.is_empty(): var n := v.split_floats("/"); q = [Vector3(n[0], n[1], n[2]), Vector3(n[3], n[4], n[5]), n[6], n[7], n[8]]; v = "own%d_%d" % [int(n[0]), int(n[2])]
		 cam.fov = q[4]; cam.look_at_from_position(q[0], q[1]); sun.rotation_degrees = Vector3(-q[2], q[3], 0.0); sun.light_energy = 2.4; sun.light_color = Color(1, 0.95, 0.87) if q[2] > 20.0 else Color(1, 0.74, 0.50)
		for f in 3: await process_frame
		root.get_texture().get_image().save_jpg("%s_%s.jpg" % [a[1], v], 0.92); print(v, " ", Time.get_ticks_msec())
	quit()
