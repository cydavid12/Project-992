extends SceneTree
## Swept solids: a 40 m/s step must stop on a trunk, not sample past it. godot --headless --path . -s tests/solids.gd
var bad := 0
var n := 0
var hits: Array = []

func ok(c: bool, what: String) -> void:
	n += 1
	if not c:
		bad += 1
		print("FAIL ", what)

func _init() -> void:
	var S := preload("res://director/solids.gd")
	_tunnel(S)
	_glance(S)
	_parked(S)
	_guard(S)
	_remove(S)
	_present(S)
	_same(S)
	_time(S)
	_night(S)
	print("solids: %d checks, %d failed" % [n, bad])
	quit(1 if bad else 0)

func _xf(x: float, z: float) -> Transform3D:
	return Transform3D(Basis(), Vector3(x, 0.0, z))

func _body(x: float, z: float, vx: float) -> Dictionary:
	return {"x": x, "z": z, "yaw": -PI * 0.5, "vx": vx, "vz": 0.0, "w": 0.0, "length": 4.5, "width": 1.8, "mass": 1500.0, "crumple": 0.0}

func _wall(at: float) -> Transform3D:
	var b := Basis()
	b.x = Vector3(0, 0, 1)                                 # length runs across the road, so the segment faces a car going +X
	b.y = Vector3.UP
	b.z = Vector3(-1, 0, 0)
	return Transform3D(b, Vector3(at, 0.0, 0.0))

func _listen(sw) -> void:
	hits = []
	if not sw.hit.is_connected(_hit):
		sw.hit.connect(_hit)

func _hit(kind: String, pos: Vector3, energy: float, dir: Vector3) -> void:
	hits.append({"kind": kind, "pos": pos, "energy": energy, "dir": dir})

## Nose stays on the approach side. A sideways shove after tunnelling would still look "apart".
func _before(b: Dictionary, face: float, what: String) -> void:
	var nose: float = b.x + b.length * 0.5
	ok(nose < face + 0.02, "%s nose %.3f still before %.3f (x %.3f z %.3f vx %.2f)" % [what, nose, face, b.x, b.z, b.vx])
	ok(absf(b.z) < 0.45, "%s stayed on the road, z %.3f" % [what, b.z])
	ok(absf(b.vx) < 3.0, "%s forward speed killed, vx %.2f" % [what, b.vx])
	ok(b.crumple > 0.0 and b.crumple <= 1.0, "%s crumple %.3f" % [what, b.crumple])

func _tunnel(S) -> void:
	var sw = S.new()
	_listen(sw)
	sw.add("tree", _xf(25.0, 0.0), Vector3(0.2, 6.0, 0.0), "t")
	var b := _body(0.0, 0.0, 40.0)
	sw.sweep(b, 1.0)                                       # 40 m in one frame: an endpoint sample would be past the trunk
	_before(b, 25.0 - 0.2, "tree 40 m/s dt=1")
	ok(b.x > 18.0, "tree stop is near the trunk, x %.3f" % b.x)
	ok(sw.apart(b), "tree apart after the stop")
	ok(hits.size() >= 1 and hits[0].kind == "tree" and hits[0].energy > 1000.0 and hits[0].dir.x > 0.5, "tree hit signal %s" % hits)
	var slow := _body(0.0, 0.0, 40.0)
	for _i in 40:
		sw.sweep(slow, 0.025)
	_before(slow, 25.0 - 0.2, "tree 40 m/s dt=0.025")
	var post = S.new()
	post.add("post", _xf(25.0, 0.0), Vector3(0.08, 1.2, 0.0), "t")
	var p := _body(0.0, 0.0, 40.0)
	post.sweep(p, 1.0)
	_before(p, 25.0 - 0.08, "post 40 m/s dt=1")
	ok(post.apart(p), "post apart")
	var wall = S.new()
	wall.add("wall", _wall(12.0), Vector3(8.0, 0.8, 0.2), "t")
	var w := _body(0.0, 0.0, 40.0)
	wall.sweep(w, 0.5)
	_before(w, 12.0 - 0.1, "wall 40 m/s dt=0.5")
	ok(wall.apart(w), "wall apart")
	var rail = S.new()
	rail.add("rail", _wall(12.0), Vector3(8.0, 0.9, 0.16), "t")
	var ahead: Dictionary = rail.nearest_ahead(Vector2(0, 0), Vector2(1, 0), 30.0, 0.9)
	ok(ahead.get("kind", "") == "rail" and ahead.d > 10.7 and ahead.d < 11.3, "nearest rail %.3f" % ahead.get("d", -1))
	ok(rail.nearest_ahead(Vector2(0, 0), Vector2(0, 0), 30.0, 0.9).is_empty(), "no direction, no nearest")

func _glance(S) -> void:
	var sw = S.new()
	_listen(sw)
	sw.add("tree", _xf(1.5, 0.0), Vector3(0.35, 5.0, 0.0), "t")
	var b := _body(0.0, 1.6, 22.0)
	b.vz = -3.0                                            # mostly along the road, drifting toward the trunk: a scrape, not a square stop
	sw.sweep(b, 0.45)
	ok(b.vx > 12.0, "glance keeps forward speed, vx %.2f vz %.2f" % [b.vx, b.vz])
	ok(b.z > 1.15 and b.vz > 0.0, "glance stays off the trunk and the drift reversed, z %.3f vz %.2f" % [b.z, b.vz])
	ok(absf(b.w) > 0.05, "glance spins, w %.3f" % b.w)
	ok(b.crumple > 0.0 and b.crumple <= 1.0, "glance crumple %.3f" % b.crumple)
	ok(sw.apart(b), "glance apart")
	ok(b.x > 3.0, "glance carried on past the trunk, x %.3f" % b.x)
	ok(hits.size() >= 1 and hits[0].kind == "tree" and hits[0].energy > 0.0, "glance signal")

func _parked(S) -> void:
	var sw = S.new()
	_listen(sw)
	sw.add("parked", _wall(16.0), Vector3(1.8, 1.4, 4.6), "p")
	var b := _body(0.0, 0.0, 15.0)
	sw.sweep(b, 1.0)
	_before(b, 16.0 - 2.3, "parked")
	ok(b.x > 9.0, "parked stop is close, x %.3f" % b.x)
	ok(sw.apart(b), "parked apart")
	ok(hits.size() >= 1 and hits[0].kind == "parked", "parked signal %s" % hits)

func _guard(S) -> void:
	var sw = S.new()
	var path := PackedVector2Array([Vector2(0, 0), Vector2(1000, 0)])
	var lane := {"a": Vector2(0, 4), "b": Vector2(500, 4), "half": 1.6}
	sw.add("tree", _xf(80.0, 0.0), Vector3(0.2, 6.0, 0.0), "tile")
	sw.add("tree", _xf(120.0, 4.0), Vector3(0.15, 5.0, 0.0), "tile")
	sw.add("post", _xf(40.0, 8.0), Vector3(0.08, 1.0, 0.0), "tile")
	sw.add("tree", _xf(60.0, 0.0), Vector3(0.2, 6.0, 0.0), "other")
	var moved: Array = sw.guard("tile", path, 1.90, [lane])
	ok(moved.size() == 2, "two solids in the lane, got %d" % moved.size())
	ok(moved[0].kind == "tree" and absf(moved[0].km - 0.080) < 0.0005 and moved[0].dropped == false, "path tree km %.4f" % moved[0].get("km", -1))
	ok(moved[1].km > 0.11 and moved[1].km < 0.13 and moved[1].dropped == false, "lane tree km %.4f" % moved[1].get("km", -1))
	ok(sw.notes.size() == 2 and sw.notes[0].contains("km 0.080") and sw.notes[0].contains("moved off the lane"), "log line %s" % sw.notes)
	var blocked: Dictionary = sw.nearest_ahead(Vector2(0, 0), Vector2(1, 0), 200.0, 0.95 + 0.3)
	ok(blocked.get("kind", "") == "tree" and blocked.d > 50.0 and blocked.d < 62.0, "an unguarded tile still stands in the lane, d %.2f" % blocked.get("d", -1))
	var post: Dictionary = sw.nearest_ahead(Vector2(40, 0), Vector2(0, 1), 20.0, 0.2)
	ok(post.get("kind", "") == "post" and post.d > 6.0, "post off the lane stays, d %.2f" % post.get("d", -1))
	var kept: Array = sw.guard("other", path, 1.90, [])
	ok(kept.size() == 1 and kept[0].dropped == false, "other tile still guarded on its own")
	var clear: Dictionary = sw.nearest_ahead(Vector2(0, 0), Vector2(1, 0), 200.0, 0.95 + 0.3)
	ok(clear.is_empty(), "corridor ahead is empty once every live tile is guarded %s" % clear)
	ok(sw.count() == 4, "guard moves, it does not delete a tree that fits beside the lane, count %d" % sw.count())

func _remove(S) -> void:
	var sw = S.new()
	sw.add("tree", _xf(10.0, 0.0), Vector3(0.3, 4.0, 0.0), "a")
	sw.add("tree", _xf(30.0, 0.0), Vector3(0.3, 4.0, 0.0), "b")
	sw.add("bollard", _xf(50.0, 3.0), Vector3(0.07, 1.0, 0.0), "a")
	ok(sw.remove("a") == 2, "tile a drops its two solids")
	ok(sw.count() == 1 and sw.live(), "tile b remains")
	ok(sw.remove("missing") == 0, "unknown tile removes nothing")
	var b := _body(0.0, 0.0, 30.0)
	sw.sweep(b, 1.0)
	ok(b.x > 12.0, "removed trunk is not still solid, x %.3f" % b.x)
	_before(b, 30.0 - 0.3, "remaining trunk")
	sw.clear()
	ok(not sw.live() and sw.count() == 0 and sw.notes.is_empty(), "clear empties the hash")
	var free := _body(0.0, 0.0, 30.0)
	sw.sweep(free, 1.0)
	ok(is_equal_approx(free.x, 30.0) and free.crumple == 0.0, "empty hash does not move the car")

func _pose(cx: float, cz: float, length: float) -> Transform3D:
	var yaw := -PI * 0.5
	var fx := -sin(yaw)
	var fz := -cos(yaw)
	var basis := Basis()
	basis.x = Vector3(-fz, 0.0, fx)
	basis.y = Vector3.UP
	basis.z = Vector3(-fx, 0.0, -fz)
	var axle := length * 0.28
	return Transform3D(basis, Vector3(cx - fx * axle, 1.0, cz - fz * axle))

func _present(S) -> void:
	var sw = S.new()
	_listen(sw)
	sw.add("tree", _xf(25.0, 0.0), Vector3(0.2, 6.0, 0.0), "t")
	var length := 4.5
	var axle := length * 0.28
	var a: Dictionary = sw.present(7, _pose(0.0, 0.0, length), 40.0, length, 1.8, "sedan", 0.016, 3.0, axle)
	ok(not sw.holding(7) and is_equal_approx(a.pose.origin.x, -axle), "first sight only records the rear axle")
	var b: Dictionary = sw.present(7, _pose(40.0, 0.0, length), 40.0, length, 1.8, "sedan", 0.016, 3.0, axle)
	var centre: float = b.pose.origin.x + axle
	ok(sw.holding(7), "a hit holds the car off the sim pose")
	ok(centre + length * 0.5 < 25.0 - 0.2 + 0.02, "present nose %.3f before the trunk" % (centre + length * 0.5))
	ok(b.crumple > 0.5 and b.speed < 3.0, "present crumple %.3f speed %.2f" % [b.crumple, b.speed])
	var c: Dictionary = sw.present(7, _pose(80.0, 0.0, length), 40.0, length, 1.8, "sedan", 0.016, 3.0, axle)
	ok(c.pose.origin.x < 30.0, "held car does not follow the sim through the trunk, x %.3f" % c.pose.origin.x)
	var d: Dictionary = sw.present(7, _pose(80.0, 0.0, length), 40.0, length, 1.8, "sedan", 0.016, 9.0, axle)
	ok(not sw.holding(7) and d.pose.origin.x > 70.0, "a new life is not still held at the old crash")
	var q := {"id": "wreck", "x": 0.0, "z": 0.0, "yaw": -PI * 0.5, "speed": 30.0, "length": 4.5, "width": 1.8, "y": 0.2, "seed": 4}
	sw.present_guest(q, 0.1)
	q.x = 36.0
	sw.present_guest(q, 0.1)
	ok(q.x == 36.0, "guest dict is not written back")
	ok(sw.guest.has("gwreck") and sw.guest["gwreck"].pose.origin.x < 24.0, "guest stopped for cast, x %.3f" % sw.guest["gwreck"].pose.origin.x)

func _run(S) -> Dictionary:
	var sw = S.new()
	sw.add("tree", _xf(18.0, 0.4), Vector3(0.25, 5.0, 0.0), 2)
	sw.add("post", _xf(8.0, -1.2), Vector3(0.06, 1.0, 0.0), 2)
	var b := _body(0.0, 0.0, 27.0)
	b.vz = -1.0
	sw.sweep(b, 0.6)
	sw.sweep(b, 0.6)
	return {"x": b.x, "z": b.z, "yaw": b.yaw, "vx": b.vx, "vz": b.vz, "w": b.w, "crumple": b.crumple}

func _same(S) -> void:
	var a := _run(S)
	var b := _run(S)
	ok(a == b, "equal sequences match bit for bit %s / %s" % [a, b])

func _time(S) -> void:
	var sw = S.new()
	for i in 5000:
		sw.add("tree", _xf(float(i % 100) * 8.0, float(i / 100) * 8.0), Vector3(0.12, 7.0, 0.0), "grid")
	ok(sw.count() == 5000, "five thousand trunks")
	var cars: Array = []
	for i in 60:                                       # one trunk beside each car, far enough that the box does not touch it
		cars.append(_body(float(i % 10) * 8.0, float(i / 10) * 8.0 + 3.2, 14.0))
	for _w in 5:
		for c in cars:
			sw.sweep(c, 0.05)
	var t0 := Time.get_ticks_usec()
	var frames := 40
	for _f in frames:
		for c in cars:
			sw.sweep(c, 0.05)
	var us := float(Time.get_ticks_usec() - t0) / float(frames)
	print("solids frame us ", us)
	ok(us < 300.0, "frame under 0.3 ms with 5000 solids and 60 cars, measured %.1f us" % us)
	ok(cars[0].crumple == 0.0 and cars[0].x > 3.0, "gap cars are not dragged into the grid")


## Ten laps past the same trees: no more places are used than stand there at once, and a used place holds the new solid only.
func _night(S) -> void:
	var a = S.new()
	for lap in 10:
		for t in 6:
			for i in 50:
				a.add("tree" if i % 2 else "wall", _xf(t * 100.0 + i, 3.0), Vector3(0.3, 0, 0.3), "t%d" % t)
			if t > 0:
				a.remove("t%d" % (t - 1))
		a.remove("t5")
	ok(a.count() == 0 and a._ax.size() <= 100 and a._in.size() == a._ax.size() and a._hash.is_empty(), "a night of laps reuses its places (%d kept, %d cells)" % [a._ax.size(), a._hash.size()])
	a.add("tree", _xf(20.0, 0.0), Vector3(0.3, 0, 0), "new")
	var r: Dictionary = a.sweep(_body(10.0, 0.0, 40.0), 0.5)
	ok(a._kind[a._by["new"][0]] == "tree" and a.count() == 1 and float(r.get("x", 99.0)) < 20.0, "a tree in a used place still stops a car %s" % r)
	for k in 200:
		a.present_guest({"id": "wreck%d" % k, "x": k * 50.0, "z": 50.0, "speed": 0.0}, 0.1)
	a.forget_guests()
	ok(a._car.is_empty() and a.guest.is_empty(), "wrecks that are gone are forgotten")
