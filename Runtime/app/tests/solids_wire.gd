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
	preload("res://director/world_director.gd")          # the arming change has to parse
	_spread(S)
	_hide(S)
	_hit(S)
	_trunk(S)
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
