extends SceneTree
## Processor time of the main-thread scripts, part by part, without a picture and without the built city (made-up plants, people, lamps, street things round a real drive).
##   Tools/heavy godot --headless --path Runtime/app -s tools/cpu_bench.gd -- --world=nocturne --time=21:30 --step=0.0333333 --frames=600 [--out=<file.json>] [--dump]
## "ran" is the time the thread really had; use it on a shared machine. Needs plug_in.sh (light, director, nature, cast, vehicle scripts); parts that are not there are left out and named. The numbers compare two versions on
## one machine; they are not the Mac's. --dump prints a checksum of what every part drew: equal before and after = the same picture.
const PARTS := ["frame", "cast", "shadows", "speed", "plants"]
var main: Node; var got := {}; var opt: Options; var field: Node3D; var sum := 0; var way := PackedVector3Array(); var kinds := {}

func _init() -> void: _run.call_deferred()

func _t(k: String, f: Callable) -> Variant:
	var c := _ran(); var a := Time.get_ticks_usec(); var r: Variant = f.call(); var d := Time.get_ticks_usec() - a; ran[k] = ran.get(k, 0.0) + (_ran() - c)
	got.get_or_add(k, PackedFloat64Array()).append(d / 1000.0); return r

## Milliseconds this thread has really run (Linux): a busy machine does not count. It is kept in steps of 4 ms, so only the mean over many frames says something.
var ran := {}
func _ran() -> float:
	var f := FileAccess.open("/proc/thread-self/schedstat", FileAccess.READ); return f.get_line().get_slice(" ", 0).to_float() / 1e6 if f else Time.get_ticks_usec() / 1000.0

func _run() -> void:
	seed(992); opt = Options.new(); main = load("res://main.tscn").instantiate(); root.add_child(main); if not main.is_node_ready(): await main.ready
	while main.director == null: await process_frame
	var g: Object = main.director.core.graph; var sim: Object = main.director.core.sim; var o := Vector3(main.origin[0], 0.0, main.origin[2])
	for e: int in (main.director.core.path if not main.director.core.path.is_empty() else sim.route):      # the line that is driven, a point every 4 m
		var l: int = g.edge_lane0[e]; var s := 0.0
		while s < g.lane_len[l]: way.append(g.pos(l, s)); s += 4.0
	if not opt.has("no-cast"): _people(g)
	_street(o); _lamps(); _plants(o)
	for n: Node in [main, main.get_node_or_null("Cast"), main.shadows, main.speed]: if n: n.set_process(false)
	main.standins.erase("world"); main.tiles.max_jobs = 0          # no tiles of the made-up world: they are not in the finished app
	var cast: Node = main.get_node_or_null("Cast"); var frames := int(opt.num("frames", 600)); var dt := opt.num("step", 1.0 / 30.0); var warm := 90; var check := {}; var km := 0.0
	for i in frames + warm:
		await process_frame
		if i == warm: got.clear(); ran.clear(); check = {}; km = 0.0
		_t("frame", main._frame.bind(dt, false))
		if field: _t("plants", field.follow.bind(main.cam, Vector3(main.origin[0], main.origin[1], main.origin[2])))
		if cast: _t("cast", cast._process.bind(dt))
		_t("shadows", main.shadows._process.bind(dt)); _t("speed", main.speed._process.bind(dt))
		km += main.director.ego().speed * dt / 1000.0
		if opt.has("dump") and i % 10 == 0:
			var st := _state()
			for k: String in st: check[k] = hash([check.get(k, 0), st[k]])
			if i == frames + warm - 10 and opt.has("rows"): FileAccess.open(opt.text("rows"), FileAccess.WRITE).store_string(var_to_str(st))
		var all := 0.0
		for k: String in PARTS: if got.has(k): all += got[k][-1]
		got.get_or_add("ALL", PackedFloat64Array()).append(all)
	for k: String in PARTS: ran.ALL = ran.get("ALL", 0.0) + ran.get(k, 0.0)
	_single(cast, dt)
	var names := got.keys(); print("P992 cpu %s %s, %d frames, %.2f km, traffic %d, parked %d, walkers %d" % [main.slug, opt.text("time"), frames, km, main._traffic.size(), cast.parked._on.size() if cast else 0, cast.people.walkers.size() if cast else 0])
	var out := {}
	for k: String in names:
		var v: PackedFloat64Array = got[k]; var a := 0.0
		for x in v: a += x
		v.sort(); a /= v.size(); out[k] = {"cpu": snappedf(ran[k] / v.size(), 0.001), "mean": snappedf(a, 0.001), "p50": snappedf(v[v.size() / 2], 0.001), "p99": snappedf(v[int(v.size() * 0.99)], 0.001), "max": snappedf(v[-1], 0.001)}
		print("%-26s ran %7.3f | clock: mean %7.3f  p50 %7.3f  p99 %7.3f  max %7.3f ms" % [k, out[k].cpu, a, out[k].p50, out[k].p99, out[k].max])
	if opt.has("dump"): print("P992 cpu checksum ", check)
	if opt.has("out"): var f := FileAccess.open(opt.text("out"), FileAccess.WRITE); f.store_string(JSON.stringify(out, "\t"))
	quit()

## What the parts have decided, for the comparison of two versions: name -> numbers.
func _state() -> Dictionary:
	var s := {"ego": [main.director.ego()], "camera": [main.cam.global_transform], "traffic": [], "walkers": [], "parked": [], "lamps": [], "shade": []}
	for id: Variant in main._traffic: s.traffic.append([id, main._traffic[id].transform, main._traffic[id].get("_sent")])
	var c: Node = main.get_node_or_null("Cast")
	if c: for w: Dictionary in c.people.walkers: s.walkers.append([w.p, w.yaw, w.dist])
	if c: for i: int in c.parked._on: s.parked.append(c.parked._on[i].transform)
	for l: SpotLight3D in main.rig.lamps._pool: s.lamps.append([l.visible, l.position, l.light_energy, l.shadow_bias, l.shadow_normal_bias, l.shadow_opacity])
	if main.shadows._pad:
		var q: PackedFloat32Array = main.shadows._pad._rows; var n: int = q.size() / maxi(main.shadows._pad.count(), 1)
		for i in main.shadows._pad.count(): s.shade.append(q.slice(i * n, i * n + n))
		s.shade.sort()                       # the order says nothing
	return s

## Single calls on the last state, to see which one is dear.
func _single(cast: Node, dt: float) -> void:
	var d: Node = main.director; var c: Object = d.core; var S: Object = c.sim
	for i in 80:
		_t("  director.step 1/30", d.step.bind(dt, main._clock())); _t("  sim.step (10 a second)", S.step); _t("  director.traffic", d.traffic); _t("  director.traffic, 2nd", d.traffic); _t("  director.weather", d.weather); _t("  director.ego", d.ego)
		_t("  route_ahead 900/96", d.route_ahead.bind(900.0, 96.0)); _t("  route_ahead 340/4", d.route_ahead.bind(340.0, 4.0)); _t("  ambient", c.ambient.at_time.bind(c.local, Vector2.ZERO, 6000.0, 12.0, 3.0, 9000.0)); _t("  director.people", c._people_now)
		_t("  car.frame", c.car.frame.bind(0.5, 0.0)); _t("  rig.update", main.rig.update.bind(main._clock().utc, float(main.place.lat), float(main.place.lon), d.weather(), dt))
		_t("  rig.travel", main.rig.travel.bind(main.car.position, d.route_ahead(260.0, 10.0), main.origin, dt)); _t("  lamps.update", main.rig.lamps.update.bind(main.cam, main.rig.lamp_level, main.rig)); _t("  _place_traffic", main._place_traffic.bind(dt))
		_t("  car.drive", main.car.drive.bind(d.ego(), dt)); _t("  fall.follow", main.fall.follow.bind(main.cam, main.cam.global_position, Vector3.ZERO, d.weather(), main.rig.grey_card(), dt)); _t("  signals.update", main.signals.update.bind(d, main.origin, self, dt)); _t("  _govern", main._govern.bind(dt))
		_t("  tiles._plan", main.tiles._plan.bind(d.ego().x, d.ego().z, d.route_ahead(900.0, 96.0)))
		if cast: _t("  people.step", cast.people.step.bind(dt, cast.ctx)); _t("  parked.step", cast.parked.step.bind(dt, cast.ctx)); _t("  events.step", cast.events.step.bind(dt, cast.ctx, d, cast.ctx.traffic)); _t("  life.step", cast.life.step.bind(dt, cast.ctx, cast.events, cast.people, 1.0))
		if cast: _t("  shadows._people", main.shadows._people.bind(main.shadows.TABLE[main.preset_name])); _t("  shadows._feet_now", main.shadows._feet_now); _t("  shadows._cars_feet", main.shadows._cars_feet)
		if field: _t("  plants, all anew", field.follow.bind(main.cam, Vector3(main.origin[0], main.origin[1], main.origin[2]), true))

# ------------------------------------------------------------------ made-up city round the drive
func _people(g: Object) -> void:
	var cast: Node = main.get_node_or_null("Cast")
	if cast == null: print("no cast plugged in"); return
	cast._process(0.0); var walk := PackedFloat32Array(); var n := PackedInt32Array(); var bays := PackedFloat32Array(); var yaws := PackedFloat32Array(); var spots := PackedFloat32Array(); var spot_a := PackedFloat32Array(); var r := RandomNumberGenerator.new(); r.seed = 7
	for i in range(0, way.size() - 26, 25):
		for side: float in [-9.0, 9.0]:
			for k in 50:
				var a := way[i + k / 2]; var b := way[i + k / 2 + 1]; var q := a.lerp(b, (k % 2) * 0.5); var d := Vector3(b.x - a.x, 0.0, b.z - a.z).normalized(); var x := q + Vector3(-d.z, 0.0, d.x) * side; walk.append_array([x.x, x.y, x.z])
				if k % 6 == 0: bays.append_array([q.x - d.z * side * 0.7, q.y, q.z + d.x * side * 0.7]); yaws.append(atan2(-d.x, -d.z))
				if k % 5 == 0: spots.append_array([x.x, x.y, x.z]); spot_a.append_array([r.randf() * TAU, 1.0, r.randf()])
			n.append(50)
	var p := OS.get_user_data_dir().path_join("cpu_bench"); DirAccess.make_dir_recursive_absolute(p); var arr := {}; var body := PackedByteArray()
	for q: Array in [["walk_p", walk], ["walk_n", n], ["bay_p", bays], ["bay_yaw", yaws], ["spot_p", spots], ["spot_a", spot_a], ["seat_p", PackedFloat32Array()], ["seat_yaw", PackedFloat32Array()]]:
		arr[q[0]] = ["i4" if q[1] is PackedInt32Array else "f4", body.size(), q[1].size()]; body.append_array(q[1].to_byte_array())
	var h := JSON.stringify({"meta": {}, "arrays": arr}).to_utf8_buffer(); var f := FileAccess.open(p.path_join("cast.p9ca"), FileAccess.WRITE); f.store_buffer("P9CA".to_ascii_buffer()); f.store_32(h.size()); f.store_buffer(h); f.store_buffer(body); f.close()
	cast.people.open(p, 992); cast.parked.open(p)

func _tile_spots() -> Dictionary:      # tile -> points of the drive in it
	var t := {}
	for i in range(0, way.size(), 3): t.get_or_add(Vector2i(floori(way[i].x / 256.0), floori(way[i].z / 256.0)), []).append(way[i])
	return t

func _street(o: Vector3) -> void:      # 40 kinds of street things in each tile of the drive near the start, as the finest tiles bring them
	var t := _tile_spots(); var here := Vector3(main.director.ego().x, 0, main.director.ego().z); var made := 0
	for k: Vector2i in t:
		if Vector2(k.x * 256.0 + 128.0 - here.x, k.y * 256.0 + 128.0 - here.z).length() > 420.0: continue
		var tile := Node3D.new(); main.tiles.add_child(tile); tile.position = Vector3(k.x * 256.0, 0.0, k.y * 256.0) - o; made += 1
		for j in 40:
			var b := BoxMesh.new(); b.size = Vector3(0.5, 0.9, 0.5); var mm := MultiMesh.new(); mm.transform_format = MultiMesh.TRANSFORM_3D; mm.mesh = b; mm.instance_count = 7; var n := MultiMeshInstance3D.new(); n.name = "st_bin_%d" % j; n.multimesh = mm
			for i in 7: var q: Vector3 = t[k][(j * 7 + i) % t[k].size()]; mm.set_instance_transform(i, Transform3D(Basis(Vector3.UP, i), q - Vector3(k.x * 256.0, 0.0, k.y * 256.0) + Vector3(randf_range(-12, 12), 0.0, randf_range(-12, 12))))
			tile.add_child(n)
		main.shadows._tile(tile)
	kinds.street = made

func _lamps() -> void:
	var o := Vector3(main.origin[0], main.origin[1], main.origin[2]); var t := _tile_spots(); var n := 0
	for k: Vector2i in t:
		var at: Array[Transform3D] = []
		for i in range(0, t[k].size(), 3): at.append(Transform3D(Basis(), t[k][i] - o + Vector3(7, 9, 0)))
		if n < 40: main.rig.lamps.add_group(k, at, "led"); n += 1

func _plants(o: Vector3) -> void:
	if not ResourceLoader.exists("res://nature/scripts/nature_field.gd"): print("no plants plugged in"); return
	var N: GDScript = load("res://nature/scripts/nature_lib.gd"); var mesh := BoxMesh.new(); var kind := []
	if N._info.is_empty():
		var info := {}
		for q: Array in [["palm_coconut", 12.0, 3.4, [12, 30, 72, 0], 100.0], ["liveoak", 9.0, 5.5, [15, 37, 88, 0], 133.0], ["bougainvillea", 2.0, 1.2, [6, 14, 33, 0], 0.0], ["hedge", 1.2, 0.8, [14, 40, 200, 0], 0.0]]: info[q[0]] = {"height": q[1], "radius": q[2], "lod": q[3], "least": q[4]}
		N._info = info
		for s: String in info: for v in 4: for l in 4: for e in ["", "w", "s", "sw"]: N._mesh["%s_%d_%d%s" % [s, v, l, e]] = mesh
	for s: String in N._info: if not s.begins_with("_") and not s.begins_with("g_"): for v in 4: kind.append("%s|%d" % [s, v])
	field = load("res://nature/scripts/nature_field.gd").new(); root.add_child(field); var r := RandomNumberGenerator.new(); r.seed = 5; var t := _tile_spots(); var n := 0
	for k: Vector2i in t:
		var p := {}
		for i in 130: var q: Vector3 = t[k][r.randi() % t[k].size()]; p.get_or_add(kind[r.randi() % kind.size()], []).append_array([q.x - k.x * 256.0 + r.randf_range(-40, 40), q.y, q.z - k.y * 256.0 + r.randf_range(-40, 40), r.randf() * TAU, r.randf_range(0.8, 1.2), r.randf(), r.randf()])
		field.add_tile(k, [k.x * 256.0, 0.0, k.y * 256.0], p); n += 130
	kinds.plants = n
