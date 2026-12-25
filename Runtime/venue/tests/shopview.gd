extends SceneTree
## Pictures of the hero shops where they stand in the real place: --world=miami --kinds=surf,hotel --hours=13:00,21:30 --out=/abs/x [--far=9] [--side=2.5]
func _init() -> void: run.call_deferred()
func run() -> void:
	var main: Node3D = load("res://main.tscn").instantiate(); var o := Options.new(); root.add_child(main); main.set_process(false); main.fixed_step = 0.05; main.clock_frozen = main.civil_unix() - main.elapsed; main.weather_fixed = load("res://core/lab.gd").sky_for(o.text("weather", "clear")); RenderingServer.render_loop_enabled = false
	var all: Array = JSON.parse_string(FileAccess.get_file_as_string("user://worlds/%s/shops.json" % main.slug)).shops; var n := 0; var g: Object = main.director.core.graph
	for kind in o.text("kinds").split(","):
		var s: Dictionary = {}; var seen := int(o.num("nth", 0)); for q: Dictionary in all: if q.kind == kind: s = q; seen -= 1; if seen < 0: break
		if s.is_empty(): print("no ", kind); continue
		var best := -1; var bs := 0.0; var near := 1e9
		for e: int in g.edges_near(s.x, s.z, 60.0):
			for i in int(g.edge_len[e] / 4.0):
				var p: Vector3 = g.pos(g.edge_lane0[e], i * 4.0); var d := Vector2(p.x - s.x, p.z - s.z).length()
				if d < near: near = d; best = e; bs = i * 4.0
		for h in o.text("hours", "13:00").split(","):
			main._set_clock(h); main.director.step(0.0, main._clock()); main.rig.snap()
			var st: Dictionary = main.director.save_state(); st.edge = best; st.s = clampf(bs - 14.0, 6.0, 1e4); main.director.load_state(st); main._rebase(main.director.ego(), true); main.cam.cut(); main._frame(0.0, true)
			var shop: Node = main.venue.part("shops"); var until := Time.get_ticks_msec() + 25000
			while Time.get_ticks_msec() < until and not shop.shops.any(func(q: Dictionary) -> bool: return q.x == s.x and q.z == s.z and q.get("goods") != null): main.venue.frame(main.director.ego(), main.weather_fixed, 0.001); await process_frame
			main._frame(0.05, false); var t: Transform3D = main.pose({"x": s.x, "y": s.y, "z": s.z, "yaw": s.yaw}); var eye := Camera3D.new(); eye.fov = 50; eye.near = 0.1; eye.far = 6000; root.add_child(eye)
			eye.position = t * Vector3(o.num("side", 2.5), 1.6, o.num("far", 9.0)); eye.look_at(t * Vector3(0, 1.7, 0)); eye.current = true; RenderingServer.render_loop_enabled = true
			for r in 12: main.rig.update(main._clock().utc, main.place.lat, main.place.lon, main.weather_fixed, 0.0); await RenderingServer.frame_post_draw
			root.get_texture().get_image().save_png(o.text("out") + "_%d.png" % n); RenderingServer.render_loop_enabled = false; eye.queue_free(); main.cam.current = true; print("picture ", n, " ", kind, " ", h, " ", s.street, " ev ", snappedf(main.rig.ev, 0.1)); n += 1
	quit()
