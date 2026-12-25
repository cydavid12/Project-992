extends SceneTree
## Tiles enqueue and leave, a solid in the lane is not kept, and hit reaches the same signal cast connects.
## godot --headless --path Runtime/app -s tests/solids_wire.gd
var bad := 0
var n := 0

func ok(c: bool, what: String) -> void:
	n += 1
	if not c:
		bad += 1
		print("FAIL ", what)

func _init() -> void:
	var S := preload("res://director/solids.gd")
	_spread(S)
	_hide(S)
	_hit(S)
	_trunk(S)
	_stream(S)
	_heights(S)
	_reuse(S)
	_lanes()
	_furniture(S)
	_walls(S)
	_cost(S)
	ok(n >= 43, "every part ran to its end, %d checks" % n)
	print("solids_wire: %d checks, %d failed" % [n, bad])
	quit(1 if bad else 0)

func _xf(x: float, z: float) -> Transform3D:
	return Transform3D(Basis(), Vector3(x, 0.0, z))

func _spread(S) -> void:
	var sw = S.new()
	for i in 5:
		sw.later("tree", _xf(i * 30.0, 40.0), Vector3(0.2, 6.0, 0.0), "a")
	sw.later("post", _xf(10.0, 50.0), Vector3(0.08, 3.0, 0.0), "b")
	ok(sw.count() == 0, "queued solids are not in the hash yet")
	ok(sw.pump(2) == 2 and sw.count() == 2, "two this frame")
	ok(sw.pump(10) == 4 and sw.count() == 6, "the rest arrive without a second copy")
	ok(sw.remove("a") == 5 and sw.count() == 1, "a tile takes its trunks with it")
	for i in 4:
		sw.later("tree", _xf(i * 12.0, 70.0), Vector3(0.15, 5.0, 0.0), "a")
	ok(sw.remove("a") == 0, "remove before pump drops the waiting ones")
	ok(sw.pump(10) == 0 and sw.count() == 1, "a removed tile does not come back on the next pump")
	ok(sw.remove("b") == 1 and sw.count() == 0, "the other tile is still there until it leaves")

func _hide(S) -> void:
	var path := PackedVector2Array([Vector2(0, 0), Vector2(1000, 0)])
	var lane := {"a": Vector2(0, 4), "b": Vector2(500, 4), "half": 1.6}
	var live = S.new()
	var queued = S.new()
	live.add("tree", _xf(80, 0), Vector3(0.2, 6, 0), "tile")
	live.add("tree", _xf(120, 4), Vector3(0.15, 5, 0), "tile")
	live.add("post", _xf(40, 8), Vector3(0.08, 3, 0), "tile")
	var moved: Array = live.guard("tile", path, 1.90, [lane])
	queued.arm(path, 1.90, [lane])
	var a: Dictionary = queued.later("tree", _xf(80, 0), Vector3(0.2, 6, 0), "tile")
	var b: Dictionary = queued.later("tree", _xf(120, 4), Vector3(0.15, 5, 0), "tile")
	var c: Dictionary = queued.later("post", _xf(40, 8), Vector3(0.08, 3, 0), "tile")
	queued.pump(8)
	ok(moved.size() == 2 and a.moved and b.moved and not a.dropped and not b.dropped, "the two in the lane are moved, not dropped")
	ok(not c.moved and not c.dropped and queued.count() == 3, "the post beside the lane stays")
	ok(absf(a.x - live._ax[0]) < 0.05 and absf(a.z - live._az[0]) < 0.05, "queued move matches guard (%.2f, %.2f) vs (%.2f, %.2f)" % [a.x, a.z, live._ax[0], live._az[0]])
	ok(absf(b.z - live._az[1]) < 0.05, "lane tree matches guard")
	var blocked: Dictionary = queued.nearest_ahead(Vector2(0, 0), Vector2(1, 0), 200.0, 0.95)
	ok(blocked.is_empty(), "the driven line no longer meets a trunk")
	# A band of overlapping lanes: four pushes cannot walk a trunk out, so it is not drawn.
	var band: Array = []
	for z in range(-8, 9):
		band.append({"a": Vector2(0, z), "b": Vector2(80, z), "half": 1.0})
	var drop = S.new()
	drop.arm(path, 1.90, band)
	var d: Dictionary = drop.later("tree", _xf(20, 0), Vector3(0.2, 6, 0), "bad")
	var keep: Dictionary = drop.later("tree", _xf(20, 30), Vector3(0.2, 6, 0), "bad")
	drop.pump(4)
	ok(d.dropped and not d.queued and drop.count() == 1 and keep.queued, "a trunk that cannot leave the lane is not kept")
	ok(String(drop.notes[0]).contains("not drawn"), "the log says it is not drawn")

func _hit(S) -> void:
	var sw = S.new()
	var got: Array = []
	sw.hit.connect(func(kind: String, pos: Vector3, energy: float, dir: Vector3): got.append({"kind": kind, "pos": pos, "e": energy, "dir": dir}))
	sw.add("tree", _xf(6.0, 0.0), Vector3(0.25, 8.0, 0.0), "t")
	var body := {"x": 0.0, "z": 0.0, "yaw": -PI * 0.5, "vx": 18.0, "vz": 0.0, "w": 0.0, "length": 4.6, "width": 1.9, "mass": 1500.0, "crumple": 0.0}
	sw.sweep(body, 0.5)
	ok(got.size() >= 1 and got[0].kind == "tree" and got[0].e > 0.0 and got[0].dir.length() > 0.2, "hit reaches the listener cast connects")
	ok(body.crumple > 0.0 and body.struck, "the nose crumples")

func _trunk(S) -> void:
	ok(absf(S.trunk_r(10.0, 1.0, false) - 0.45) < 1e-4, "a tall trunk is capped")
	ok(absf(S.trunk_r(8.0, 1.0, true) - 0.18) < 1e-4, "a palm is about half")
	ok(absf(S.trunk_r(1.0, 1.0, false) - 0.045) < 1e-4 or S.trunk_r(1.0, 1.0, false) >= 0.04, "a thin trunk stays at least 4 cm")

## Rows as nature and streets hand them over: kind, foot x, y, z, direction x, z, length, half thickness, height.
func _stream(S) -> void:
	var sw = S.new()
	var lane := [Vector2(-500, 0), Vector2(500, 0), 1.7, 0.0]
	var asked := [0]
	sw.lanes_from(func(_x, _z, _s): asked[0] += 1; return [lane])
	var rows := PackedFloat32Array()
	for i in 300:
		rows.append_array([0, i * 3.0, 0, 40.0 + i % 7, 1, 0, 0, 0.2, 8.0])
	rows.append_array([1, 50, 0, 1.4, 1, 0, 0, 0.1, 6.0])                 # a post 1.4 m from the middle of the lane: moved aside
	rows.append_array([1, 60, 0, 0.0, 1, 0, 0, 0.1, 6.0])                 # one in the very middle: too far to move, not drawn
	rows.append_array([2, 20, 0, -30, 0, 1, 60, 0.1, 0.8])                # a rail right across the lane: not drawn
	var lost := []
	sw.stream("s:a", rows, Vector3.ZERO, func(r, d, gone): lost.append([r, d, gone]))
	ok(sw.count() == 0 and sw.waiting() == 303, "nothing enters before work()")
	var slices := 0
	while sw.waiting() > 0 and slices < 5000:
		sw.work(30); slices += 1
	ok(slices > 1, "the tile is spread over %d slices" % slices)
	ok(sw.count() == 301, "300 trunks and the moved post are in, %d" % sw.count())
	ok(lost.size() == 3 and lost[0][0] == 300 and not lost[0][2] and absf(lost[0][1].y) > 0.3 and lost[1][2] and lost[2][2], "the owner hears of the three in the lane: %s" % [lost])
	ok(sw.nearest_ahead(Vector2(0, 0), Vector2(1, 0), 200.0, 0.95).is_empty(), "the lane is free")
	ok(asked[0] < 80, "each block of lanes is asked for once, %d" % asked[0])
	ok(sw.remove("s:a") == 301 and sw.count() == 0 and sw.nearest_ahead(Vector2(0, 40), Vector2(1, 0), 300.0, 0.95).is_empty(), "the tile leaves at once")
	sw.stream("s:b", rows, Vector3.ZERO); sw.work(30); sw.remove("s:b"); sw.work(1000000)
	ok(sw.count() == 0 and sw.waiting() == 0, "a tile that leaves while it is still entering leaves nothing behind")

func _heights(S) -> void:
	var sw = S.new()
	sw.stream("n:x", PackedFloat32Array([0, 10, 0, 0, 1, 0, 0, 0.3, 5.0]), Vector3.ZERO); sw.work(100000)
	var on_bridge := {"x": 0.0, "y": 9.0, "z": 0.0, "yaw": -PI * 0.5, "vx": 20.0, "vz": 0.0, "w": 0.0, "length": 4.6, "width": 1.9, "mass": 1500.0, "crumple": 0.0}
	var below := on_bridge.duplicate(); below.y = 0.0
	sw.sweep(on_bridge, 1.0); sw.sweep(below, 1.0)
	ok(on_bridge.x > 19.0 and not on_bridge.struck and below.x < 8.0 and below.struck, "a tree under the bridge stops only the car on the ground")
	var hi = S.new()
	hi.lanes_from(func(_x, _z, _s): return [[Vector2(0, 0), Vector2(100, 0), 1.7, 9.0]])
	hi.stream("n:x", PackedFloat32Array([0, 10, 0, 0, 1, 0, 0, 0.3, 5.0]), Vector3.ZERO); hi.work(100000)
	ok(hi.count() == 1 and hi.notes.is_empty(), "a tree under a high road is left where it stands")
	ok(sw.standing(Vector3(10.5, 0, 0.6), 0.85) and not sw.standing(Vector3(10.5, 9, 0.6), 0.85) and not sw.standing(Vector3(14, 0, 0), 0.85), "standing() for recorded crashes")

func _reuse(S) -> void:
	var sw = S.new(); var rows := PackedFloat32Array()
	for i in 400: rows.append_array([0, i % 20 * 5.0, 0, i / 20 * 5.0, 1, 0, 0, 0.2, 8.0])
	for lap in 50:
		sw.stream("n:%d" % lap, rows, Vector3(lap * 100.0, 0, 0)); sw.remove("n:%d" % (lap - 1)); sw.work(1000000)
	ok(sw.count() == 400 and sw._ax.size() <= 1200 and sw._hash.size() < 400, "fifty tiles later the tables have not grown: %d places, %d cells" % [sw._ax.size(), sw._hash.size()])

## The director's own answer from a road graph: one lane along x, one turn off it.
func _lanes() -> void:
	var W = preload("res://director/world_director.gd").new(); var G = preload("res://director/road_graph.gd").new()
	G.nl = 1; G.px = PackedFloat32Array([0, 400, 400, 410]); G.py = PackedFloat32Array([2, 2, 2, 2]); G.pz = PackedFloat32Array([10, 10, 10, 20]); G.lane_p0 = PackedInt32Array([0, 2]); G.lane_pn = PackedInt32Array([2, 2]); G.lane_len = PackedFloat32Array([400, 14.2])
	G.lane_conn0 = PackedInt32Array([0, 1]); G.edge_lane0 = PackedInt32Array([0]); G.edge_lanes = PackedInt32Array([1])
	for i in 7: G._grid[Vector2i(i, 0)] = PackedInt32Array([0])
	W.graph = G
	var a: Array = W._lanes_in(128.0, 0.0, 64.0); var b: Array = W._lanes_in(384.0, 0.0, 64.0)
	ok(a.size() >= 4 and a.size() <= 9 and a.all(func(s): return s[0].x > 60.0 and s[1].x < 260.0 and is_equal_approx(s[3], 2.0)), "only the pieces that touch the block: %d" % a.size())
	ok(b.any(func(s): return s[1].y > 18.0), "turns belong to it")
	if W is Node: W.free()

## A tile as pack.gd fills it: the numbers are stored in it, and each number knows what draws it.
func _furniture(S) -> void:
	var p := ProjectSettings.globalize_path("res://").path_join("../streets/godot/streets/street_tile.gd").simplify_path()
	var T: GDScript = load("res://streets/street_tile.gd") if ResourceLoader.exists("res://streets/street_tile.gd") else load(p)
	T.info = JSON.parse_string(FileAccess.get_file_as_string(p.get_base_dir().path_join("../../furniture.json").simplify_path()))
	var root := Node3D.new(); var mesh := BoxMesh.new(); var meshes := [[mesh, false, 0], [mesh, true, 0], [mesh, false, 1], [mesh, false, 2]]
	T.add(root, "lamp_led", [[100, 0.2, 30, 0.5, 1, 0, 0, 0, 0, 0, 0], [105, 0.2, 30, 0, 1, 0, 0, 0, 0, 0, 0], [10, 0, 10, 0, 1, 0, 0, 0, 0, 0, 0]], 0, meshes, null, null)
	T.add(root, "wbeam", [[50, 0, 60, PI * 0.5, 1, 0, 0, 0, 0, 0, 0]], 0, meshes, null, null)
	T.add(root, "stud", [[50, 0, 50, 0, 1, 0, 0, 0, 0, 0, 0]], 0, meshes, null, null)
	var w: PackedFloat32Array = root.get_meta("solids", PackedFloat32Array())
	ok(w.size() == 4 * 9, "three lamps and a rail, no stud: %d" % (w.size() / 9))
	var rail := w.slice(27)
	ok(rail[0] == 2.0 and absf(rail[6] - 3.56) < 0.02 and absf(rail[4]) < 0.01 and absf(absf(rail[5]) - 1.0) < 0.01 and absf(rail[7] - 0.125) < 0.01, "the rail turned with its row %s" % rail)
	ok(T.drawn(root, 0).size() == 5 and T.drawn(root, 1)[0][1] == 1, "a lamp is drawn by three levels, its glass and its shadow: %d" % T.drawn(root, 0).size())
	ok(T.nearest(root, 104.6, 30.2) == 1 and T.nearest(root, 70, 30) == -1, "the post that was hit is found")
	var far := Node3D.new(); T.add(far, "lamp_led", [[100, 0.2, 30, 0.5, 1, 0, 0, 0, 0, 0, 0]], 1, meshes, null, null)
	ok(not far.has_meta("solids"), "far levels carry none")
	var sw = S.new(); sw.stream("s:t", w, Vector3(256, 0, 0), T.lost.bind(root)); sw.work(100000)
	ok(sw.count() == 4 and sw.nearest_ahead(Vector2(340, 30), Vector2(1, 0), 40.0, 0.95).get("kind", "") == "post", "they stand in the world where they are drawn")
	root.free(); far.free()

## House walls near a road, one piece per straight run, no upper floors; a parapet from its material.
func _walls(S) -> void:
	var p := ProjectSettings.globalize_path("res://").path_join("../streets/godot/streets/street_tile.gd").simplify_path()
	var T: GDScript = load("res://streets/street_tile.gd") if ResourceLoader.exists("res://streets/street_tile.gd") else load(p)
	var root := Node3D.new()
	_part(root, "ground", "asphalt", [[Vector3(0, 0, 0), Vector3(200, 0, 0), Vector3(200, 0, 8), Vector3(0, 0, 8)]])
	var q := []
	for i in 6:
		for f in 3:
			q.append([Vector3(20 + i * 4, f * 3.2, 14), Vector3(24 + i * 4, f * 3.2, 14), Vector3(24 + i * 4, f * 3.2 + 3.2, 14), Vector3(20 + i * 4, f * 3.2 + 3.2, 14)])
	q.append([Vector3(20, 0, 90), Vector3(40, 0, 90), Vector3(40, 9, 90), Vector3(20, 9, 90)])
	_part(root, "houses", "facade", q)
	_part(root, "bridges", "barrier", [[Vector3(60, 7, -2), Vector3(90, 7, -2), Vector3(90, 8.1, -2), Vector3(60, 8.1, -2)]])
	var n: int = T.walls(root); var w: PackedFloat32Array = root.get_meta("solids")
	ok(n == 2, "one house front and one parapet: %d" % n)
	var by := {}
	for i in range(0, w.size(), 9): by[int(w[i])] = w.slice(i, i + 9)
	ok(by.has(4) and absf(by[4][6] - 23.8) < 0.1 and absf(by[4][3] - 14.0) < 0.11 and by[4][2] == 0.0, "six bays make one wall of 24 m, the far house is left out %s" % by.get(4))
	ok(by.has(3) and is_equal_approx(by[3][2], 7.0), "the parapet stands on the deck")
	root.free()

func _part(root: Node3D, n: String, mat: String, quads: Array) -> void:
	var arr := []; arr.resize(Mesh.ARRAY_MAX); var v := PackedVector3Array(); var ix := PackedInt32Array(); var nn := PackedVector3Array()
	for q: Array in quads:
		for i in [0, 1, 2, 0, 2, 3]: ix.append(v.size() + i)
		for a: Vector3 in q: v.append(a); nn.append(Vector3.UP)
	arr[Mesh.ARRAY_VERTEX] = v; arr[Mesh.ARRAY_NORMAL] = nn; arr[Mesh.ARRAY_INDEX] = ix
	var m := ArrayMesh.new(); m.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arr); m.surface_set_name(0, mat); var mi := MeshInstance3D.new(); mi.name = n; mi.mesh = m; root.add_child(mi)

## Costs of a real picture, printed; the machine is shared, so the quickest of many counts.
func _cost(S) -> void:
	var sw = S.new(); sw.lanes_from(func(x, z, s): return [[Vector2(x, z), Vector2(x + s, z), 1.7, 0.0], [Vector2(x, z + 4), Vector2(x + s, z + 4), 1.7, 0.0]])
	var rows := PackedFloat32Array()
	for i in 5000: rows.append_array([0, (i % 100) * 8.0 + 4.0, 0, (i / 100) * 8.0 + 6.5, 1, 0, 0, 0.2, 8.0])
	sw.stream("n:c", rows, Vector3.ZERO); var t0 := Time.get_ticks_usec(); sw.work(100000000); var each := float(Time.get_ticks_usec() - t0) / 5000.0
	var slice := 1 << 30; sw.stream("n:d", rows, Vector3(0, 0, 900))
	for i in 40: t0 = Time.get_ticks_usec(); sw.work(300); slice = mini(slice, Time.get_ticks_usec() - t0)
	t0 = Time.get_ticks_usec(); sw.remove("n:c"); var gone := Time.get_ticks_usec() - t0
	var bare = S.new(); bare.stream("n:c", rows, Vector3.ZERO); t0 = Time.get_ticks_usec(); bare.work(100000000)
	print("without lanes %.1f us" % (float(Time.get_ticks_usec() - t0) / 5000.0))
	print("one solid enters in %.1f us, a slice of 300 us took %d us, a tile of 5000 leaves in %d us" % [each, slice, gone])
	ok(sw.count() > 0, "the second tile is entering")
