extends SceneTree
## Pictures of the numbers: a plain stage with the app's own light, cars, people, simulation and camera. NOT the city: road, kerb and pavement are flat test surfaces.
##   Tools/draw --path Runtime/app -s <repo>/Runtime/director/tests/street_shot.gd -- view=ocean|causeway life=0|1 data=<folder with miami.p9g> out=<file.jpg> [hour=14] [w=1920] [h=1080]
## Needs Runtime/app/vehicle/assets and, for people, Runtime/app/cast/assets/people_summer.res.
var A := {"view": "ocean", "life": "1", "data": "", "out": "/tmp/a.jpg", "hour": "14", "w": "1280", "h": "720", "seed": "7"}

func _init() -> void:
	for a in OS.get_cmdline_user_args(): if "=" in a: A[a.get_slice("=", 0)] = a.get_slice("=", 1)
	run.call_deferred()

func box(at: Vector3, size: Vector3, c: Color, rough := 0.85) -> void:
	var m := MeshInstance3D.new(); var b := BoxMesh.new(); b.size = size; var s := StandardMaterial3D.new(); s.albedo_color = c.linear_to_srgb(); s.roughness = rough; b.material = s; m.mesh = b; m.position = at; root.add_child(m)

func run() -> void:
	var on: bool = A.life == "1"; var Busy = load("res://director/busy.gd"); Busy.life = on; var hour := float(A.hour); root.size = Vector2i(int(A.w), int(A.h))
	RenderingServer.directional_shadow_atlas_set_size(2048, false); root.use_taa = true
	var rig = load("res://core/sky_rig.gd").new(); root.add_child(rig); rig.apply_quality("low"); var utc := Time.get_unix_time_from_datetime_string("2026-05-12T00:00:00") + (hour + 4.0) * 3600.0; var sky := {"cloud": 0.25, "rain": 0.0, "wetness": 0.0, "humidity": 0.6, "wind_x": 2.0, "wind_z": 1.0, "fog": 0.0, "visibility_m": 25000.0, "temperature": 28.0}
	rig.update(utc, 25.78, -80.13, sky, 0.0)
	var cam = load("res://core/chase_camera.gd").new(); root.add_child(cam); cam.current = true
	var pad = load("res://light/contact.gd").new(); root.add_child(pad); var cars: Array = []
	var me: Node3D = load("res://vehicle/car.tscn").instantiate() if ResourceLoader.exists("res://vehicle/assets/car_L1.glb") else load("res://vehicle/traffic/exotic_gt.tscn").instantiate(); root.add_child(me); var ego := Transform3D(); var parked; var people; var ctx := {}
	if A.view == "ocean":
		box(Vector3(0, -0.5, -300), Vector3(11.4, 1, 900), Color(0.11, 0.108, 0.10)); for x in [-1.0, 1.0]: box(Vector3(x * 9.75, -0.36, -300), Vector3(8.1, 1, 900), Color(0.36, 0.22, 0.17)); box(Vector3(x * 5.62, -0.35, -300), Vector3(0.16, 1.01, 900), Color(0.42, 0.41, 0.38)); box(Vector3(x * 17.9, 3.0, -300), Vector3(8, 8 + x * 3.0, 900), Color(0.55, 0.45, 0.38))
		for x in [-3.45, 3.45]: for i in 110: box(Vector3(x, 0.0, 40 - 6.7 * i), Vector3(0.6, 0.008, 0.1), Color(0.6, 0.6, 0.58))
		parked = load("res://cast/parked.gd").new(); root.add_child(parked); var p := PackedVector3Array(); var w := PackedFloat32Array()
		for x in [-4.57, 4.57]: for i in 110: p.append(Vector3(x, 0, 36.65 - 6.7 * i)); w.append(0.0 if x > 0 else PI)
		parked.bays(p, w); parked.fill = Busy.park_fill("miami", hour)
		if not on: parked.most = 24
		people = load("res://cast/people.gd").new(); root.add_child(people); people._r.seed = 5; people.dress(28.0); var W := PackedVector3Array()
		for x in [-11.5, -8.0, 8.0, 11.5]:
			var q := people._len.size(); people._from.append(W.size()); people._len.append(150); people._busy.append(1.0)
			for i in 150: W.append(Vector3(x, 0.14, 40 - 2.0 * i)); if i % 8 == 0: people._cells.get_or_add(people._cell(W[W.size() - 1]), []).append(Vector2i(q, i))
		people._p = W; people.density = 0.8
		ctx = {"x": 0.0, "y": 0.0, "z": 0.0, "fwd": Vector2(0, -1), "origin": [0.0, 0.0, 0.0], "hour": hour, "wetness": 0.0, "rain": 0.0, "cut": true, "slug": "miami", "pavement": Busy.pavement("ocean", hour, 0.0) if on else {}}
		ego.origin = Vector3(1.2, 0, 0)
	else:
		var W = load("res://director/world_director.gd"); var D = W.new(); D.fixed_place = "miami"; D.path_dir = "-"; D.begin(A.data, "", Time.get_unix_time_from_datetime_string("2026-05-12T00:00:00") + hour * 3600.0, int(A.seed)); var g = D.graph
		var d: Dictionary = D.state(); for e in g.ne: if String(g.names[g.edge_name[e]]).contains("MacArthur") and g.edge_len[e] > 600.0: d.edge = e
		d.s = 60.0; D.resume(d); for t in 420: D.tick()
		var o: Vector3 = D.sim.pose(0, 1.0).origin; o.y = 0.0; var h: float = D.sim.pose(0, 1.0).basis.get_euler().y
		for i in D.sim.CAP:
			if D.sim.on[i] == 0: continue
			var kind: String = D.sim.kind[i]; var x: Transform3D = D.sim.pose(i, 1.0); x.origin -= x.basis.z * (2.457 if i == 0 else W.Sim.KINDS[kind][0] * 0.58) * 0.5; x.origin -= o; x.origin.y = 0.0
			if i == 0: ego = x; continue
			var n: Node3D = load("res://vehicle/traffic/%s.tscn" % kind).instantiate(); root.add_child(n); n.transform = x; n.drive({"id": D.sim.seed_of[i], "seed": D.sim.seed_of[i], "speed": 20.0, "brake": 0.0}, 0.0); cars.append(n)
		var stage := Node3D.new(); box(Vector3(0, -0.52, 0), Vector3(4000, 1, 4000), Color(0.05, 0.10, 0.11), 0.2); var seen := {}
		for e in g.ne:
			if not String(g.names[g.edge_name[e]]).contains("MacArthur"): continue
			for l in range(g.edge_lane0[e], g.edge_lane0[e] + g.edge_lanes[e]):
				var last := g.pos(l, 0.0) as Vector3; for k in range(1, int(g.lane_len[l] / 20.0) + 1):
					var q: Vector3 = g.pos(l, k * 20.0); var m := MeshInstance3D.new(); var b := BoxMesh.new(); b.size = Vector3(3.6, 0.2, last.distance_to(q) + 0.05); var s := StandardMaterial3D.new(); s.albedo_color = Color(0.36, 0.35, 0.33); s.roughness = 0.85; b.material = s; m.mesh = b; root.add_child(m); m.look_at_from_position((last + q) * 0.5 - o - Vector3(0, 3.1, 0), q - o - Vector3(0, 3.1, 0)); last = q
		stage.free()
	me.transform = ego; me.drive({"id": 1, "seed": 1, "speed": 0.0, "brake": 0.0, "night": 0.0}, 0.0)
	cam.follow(ego, 12.0, 0.0, 0.0)
	for f in 14:
		rig.update(utc, 25.78, -80.13, sky, 0.033)
		if parked:
			ctx.eye = cam.global_position; ctx.cut = f == 0; parked.step(0.5 if f == 0 else 0.03, ctx); people.step(0.03, ctx)
			if f == 0: cars = parked._on.values()
		pad.open()
		for n: Node3D in cars + [me]: if n.global_position.distance_to(cam.global_position) < 60.0: pad.put(n.global_position + Vector3(0, 0.03, 0), Vector2(3.0, 5.9), n.global_rotation.y, 0.35, 1.0, Vector2(0.62, 0.79))
		pad.close(); await process_frame
	var R := RenderingServer; root.get_texture().get_image().save_jpg(A.out, 0.88)
	print("STREET %s life %s: cars %d, people %d, seen %d triangles %d draws, shadows %d triangles %d draws" % [A.view, A.life, cars.size(), people.walkers.size() if people else 0, R.viewport_get_render_info(root.get_viewport_rid(), 0, 1), R.viewport_get_render_info(root.get_viewport_rid(), 0, 2), R.viewport_get_render_info(root.get_viewport_rid(), 1, 1), R.viewport_get_render_info(root.get_viewport_rid(), 1, 2)]); quit()
