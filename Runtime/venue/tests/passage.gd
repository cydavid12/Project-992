extends SceneTree
## Drives through a tunnel in the real app and checks that nothing jumps: the car against the tunnel walls, the camera against the car, height, speed.
##   godot --headless --path Runtime/app -s <abs>/passage.gd -- --world=miami --world-root=<dir with two worlds> --tour=auto --time=16:47:40 [--shots=/abs/x] [--to=loop]
var main: Node3D
var n := 0; var bad := 0
func ok(c: bool, what: String) -> void:
	n += 1
	if not c: bad += 1; print("FAIL ", what)
func _init() -> void: run.call_deferred()
func run() -> void:
	main = load("res://main.tscn").instantiate(); var o := Options.new(); var step := o.num("step", 1.0 / 30.0); OS.set_environment("P992_KEEP", "1")
	root.add_child(main); main.set_process(false); for c: Node in main.get_children(): if c.get_script() and (c.get_script() as Script).resource_path.ends_with("wallpaper.gd"): c.set_process(false)      # no sleep rules here: this renderer stalls for longer than a sleep
	main.fixed_step = step; main.clock_frozen = main.civil_unix() - main.elapsed
	var g: Object = main.director.core.graph; var goal := -1; var start := -1
	for c in g.conn_to.size():
		var e: int = g.lane_edge[g.conn_to[c]]
		if g.edge_flags[e] & 4 and g.conn_jump[c] == 0:
			var name: String = g.names[g.edge_name[e]]
			if name == o.text("road", "Collins Avenue"): goal = e
	for l in g.nl:
		for c in range(g.lane_conn0[l], g.lane_conn0[l + 1]): if g.lane_edge[g.conn_to[c]] == goal and g.conn_dir[c] == 0 and (start < 0 or g.edge_len[g.lane_edge[l]] > g.edge_len[start]): start = g.lane_edge[l]
	print("portal ", goal, " from ", start, " len ", g.edge_len[start]); var st: Dictionary = main.director.save_state(); st.edge = start; st.s = maxf(g.edge_len[start] - 60.0, 6.0); main.director.load_state(st)
	var core: Object = main.director.core; core.leaving = true; core.sim.route = PackedInt32Array([start, goal]); core.sim.ridx = 0
	main._rebase(main.director.ego(), true); main.cam.cut(); main._frame(0.0, true)
	var j: Node3D = main.venue.journey; var was := {}; var from: String = main.slug; var t0 := Time.get_ticks_msec(); var worst := {"side": 0.0, "along": 0.0, "up": 0.0, "cam": 0.0, "yaw": 0.0, "ms": 0.0}; var crossed := false; var drawn := DisplayServer.get_name() != "headless"
	var shots: Array = Array(o.text("at", "-190,-120,-70,-2,3,60,120,150").split(",")).map(func(s: String) -> float: return float(s)); var k := 0; var seconds := 0.0
	# On this machine the next place loads in real time, the drive does not: hold the car at the start until it is ready.
	RenderingServer.render_loop_enabled = false
	while not main.venue.journey.next.get("ready", false) and Time.get_ticks_msec() - t0 < (25000 if DisplayServer.get_name() == "headless" else 400000) and o.text("to") != "loop":
		main.venue.frame(main.director.ego(), main.director.weather(), 0.0); main.venue._wait = 0.0; await process_frame
	print(main.venue.plan, main.venue.built); print("waited ", Time.get_ticks_msec() - t0, " ms: ", j.log_line, " next ", j.next.keys())
	for i in 1400:
		var m0 := Time.get_ticks_usec(); main._frame(step, false); var ms := (Time.get_ticks_usec() - m0) / 1000.0; seconds += step
		if o.has("talk") and i % 15 == 0: print("   %4d edge %d s %.1f X %.1f speed %.1f act %s" % [i, j._edge(), j._core().sim.s_of(0), j.x_now, main.director.ego().speed, j.act.get("crossed", "-")])
		if j.x_now < INF and not j.act.is_empty() and j.act.b:
			var join: Transform3D = j._joined().affine_inverse(); var c: Vector3 = join * main.car.position; var q: Vector3 = join * main.cam.position; var y: float = (join.basis * main.car.basis).get_euler().y
			if not was.is_empty() and absf(j.x_now) < 139.0:
				worst.side = maxf(worst.side, absf(c.x - was.c.x)); worst.along = maxf(worst.along, absf((c.z - was.c.z) + main.director.ego().speed * step)); worst.up = maxf(worst.up, absf(c.y - was.c.y)); worst.cam = maxf(worst.cam, ((q - c) - (was.q - was.c)).length()); worst.yaw = maxf(worst.yaw, absf(angle_difference(y, was.y)))
				if o.has("talk") and absf(c.x - was.c.x) > 0.12 or ((q - c) - (was.q - was.c)).length() > 0.12 or absf((c.z - was.c.z) + main.director.ego().speed * step) > 0.25: print("   jump at X ", snappedf(j.x_now, 0.1), " car ", (c - was.c).snappedf(0.01), " camera ", ((q - c) - (was.q - was.c)).snappedf(0.01), " speed ", snappedf(main.director.ego().speed, 0.1), " crossed ", j.act.crossed)
				if absf(j.x_now) > 8.0: worst.ms = maxf(worst.ms, ms)
				elif ms > 20.0: print("   crossing frame took ", snappedf(ms, 0.1), " ms")
			was = {"c": c, "q": q, "y": y}; crossed = crossed or j.act.crossed
			if drawn and k < shots.size() and j.x_now >= shots[k]:
				RenderingServer.render_loop_enabled = true
				for r in 22: main._frame(0.0, false); await RenderingServer.frame_post_draw
				root.get_texture().get_image().save_png(o.text("shots") + "_%d.png" % k); print("shot ", k, " X ", snappedf(j.x_now, 0.1), " ev ", snappedf(main.rig.ev, 0.01), " in ", main.slug, " traffic ", main._traffic.size(), " ghosts ", j._ghosts.size(), " pitch ", snappedf(rad_to_deg(main.director.ego().pitch), 0.1), " car ", main.car.rotation_degrees.snappedf(0.1), " cam above ", snappedf(main.cam.position.y - main.car.position.y, 0.01)); k += 1; RenderingServer.render_loop_enabled = false
		elif crossed: break
		if i % 8 == 0: await process_frame
	print("worst per frame ", worst); print(j.log_line)
	ok(crossed, "the car crossed the join"); ok(o.text("to") == "loop" or main.slug != from, "arrived in another place: " + main.slug)
	ok(worst.side < 0.12, "no sideways jump"); ok(worst.along < 0.25, "no jump along the road"); ok(worst.up < 0.06, "no step in height"); ok(worst.cam < 0.12, "camera keeps its place"); ok(worst.yaw < 0.01, "no turn")
	for r in 60: main._frame(step, false); await process_frame
	ok(main.off_map == 0, "still on the map"); print("passage: %d checks, %d failed; %.1f s of driving" % [n, bad, seconds]); quit(1 if bad else 0)
