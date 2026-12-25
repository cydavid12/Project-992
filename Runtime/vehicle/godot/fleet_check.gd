extends SceneTree
## Service vehicles without a picture: godot --headless --path Runtime/app --script res://vehicle/fleet_check.gd . Exit code 1 on failure.
class Bays extends Node3D:                # what FleetKerb needs of CastParked
	var _p := PackedVector3Array(); var _yaw := PackedFloat32Array(); var _cells := {}; var held := {}
	func add(p: Vector3, y: float) -> void: _cells.get_or_add(Vector2i(floori(p.x / 64.0), floori(p.z / 64.0)), []).append(_p.size()); _p.append(p); _yaw.append(y)
	func reserve(i: int) -> void: held[i] = true
	func release(i: int) -> void: held.erase(i)
var bad := 0
func ok(what: String, fine: bool, more := "") -> void:
	print("ok    " if fine else "FAIL  ", what, "  ", more); if not fine: bad += 1
func _initialize() -> void: _run()
func _run() -> void:
	# ---- where scenes may stand
	var b := Bays.new(); var y := 0.7; var f := Vector3(-sin(y), 0, -cos(y))
	for i in 7: b.add(Vector3(10, 0, 10) + f * 6.6 * i, y)
	for i in 9: b.add(Vector3(500 + 2.6 * i, 0, 500), 0.0)                     # a car park: side by side
	var home := Vector2i(floori(b._p[0].x / 64.0), floori(b._p[0].z / 64.0)); var r := FleetKerb.row(home, 4, b._p, b._yaw, b._cells)
	ok("a row of four bays along the kerb", r == PackedInt32Array([0, 1, 2, 3]), str(r)); ok("none in a car park", FleetKerb.row(Vector2i(7, 7), 2, b._p, b._yaw, b._cells).is_empty())
	var many := 0; var wrong := 0; var kinds := {}
	for i in 20000:
		var c := Vector2i(i % 200, i / 200); var h := float(i % 24); var n := FleetKerb.pick(c, int(h / 4.0), h); if n == "": continue
		many += 1; kinds[n] = kinds.get(n, 0) + 1; var s: Array = FleetKerb.SCENES[n]; if h < s[2] or h >= s[3] or n != FleetKerb.pick(c, int(h / 4.0), h): wrong += 1
	ok("share of squares with a scene", absf(many / 20000.0 - FleetKerb.SHARE) < 0.01, "%.3f" % (many / 20000.0)); ok("only at their hours, always the same", wrong == 0); ok("every scene occurs", kinds.size() == FleetKerb.SCENES.size(), str(kinds))
	# ---- the vehicles
	for k: String in FleetCar.WEAR:
		var t := 0
		while not FleetCar.ready_for(k) and t < 600: t += 1; await create_timer(0.05).timeout
		ok(k + " read beside the pictures", FleetCar.ready_for(k)); if not FleetCar.ready_for(k): continue
		var c := FleetCar.make(k); root.add_child(c); await process_frame; var cam := Camera3D.new(); root.add_child(cam); cam.position = Vector3(0, 1.7, 14); cam.current = true
		c.drive({"id": 7, "seed": 7, "speed": 14.0, "brake": 0.0, "night": 1.0}, 0.033); var own: int = c.call_mode; ok(k + " drives without lamps", own == (1 if k in ["street_sweeper", "works_site"] else 0) and not c.siren)
		c.drive({"id": 7, "seed": 7, "speed": 0.0, "night": 1.0}, 0.033); ok(k + " at rest", c.call_mode == (1 if k in FleetCar.AMBER else 0))
		c.drive({"id": 7, "seed": 7, "speed": 20.0, "night": 1.0, "call": 2}, 0.033); ok(k + " on a call", c.siren and (k == "works_site" or c._light != null and c._light.visible)); c.drive({"id": 7, "seed": 7, "night": 0.0, "call": 2}, 0.033); ok(k + " throws no light on the street by day", c._light == null or not c._light.visible)
		var body: AABB = (c._now.parts[0] as MeshInstance3D).mesh.get_aabb(); var m: Mesh = (c._now.marks as MeshInstance3D).mesh; var out := m.get_aabb(); var tris := 0
		for i in m.get_surface_count(): tris += m.surface_get_array_index_len(i) / 3
		ok(k + " marks sit on the body", body.grow(0.09).encloses(out), "%d triangles, %d surfaces, body %s" % [tris, m.get_surface_count(), body.size]); c.free(); cam.free()
	var turned := {}; var by_day := 0
	for i in 20000:
		for k: String in FleetCar.AMONG: var n := FleetCar.dress(k, hash(i * 31), 9.0); if n != k: turned[n] = turned.get(n, 0) + 1
		if FleetCar.dress("box_truck", hash(i * 31), 9.0) == "street_sweeper": by_day += 1
	ok("rare among the traffic", turned.get("police", 0) > 1400 and turned.get("police", 0) < 2200 and by_day == 0, str(turned)); ok("a car stays what it is", FleetCar.dress("sedan", 5, 9.0) == FleetCar.dress("sedan", 5, 15.0)); ok("other kinds untouched", FleetCar.dress("hatch", 1, 9.0) == "hatch")
	# ---- scenes at the kerb
	for seed_ in 400:
		var q := Bays.new(); var at := Vector3(seed_ * 640.0 + 20.0, 0, 60.0)
		for i in 7: q.add(at + Vector3(0, 0, -6.6 * i), 0.0)
		var part := 2; var sq := Vector2i(floori(at.x / 64.0), 0); var want := FleetKerb.pick(sq, part, 9.0)
		if want == "": q.free(); continue
		var kerb := FleetKerb.new(); root.add_child(kerb); kerb.parked = q; var ctx := {"x": at.x - 3.0, "z": at.z + 110.0, "fwd": Vector2(0, -1), "origin": [at.x, 0.0, at.z], "hour": 9.0, "night": 0.0, "wetness": 0.0}
		kerb.step(0.6, ctx); var s: Dictionary = kerb.on.get(sq, {}); ok("scene " + want, not s.is_empty() and s.name == want and q.held.size() == FleetKerb.SCENES[want][0])
		if s.is_empty(): kerb.free(); q.free(); continue
		var spans := []
		for e: Dictionary in s.nodes: var l := float(e.n._now.info.L); spans.append([e.p.z - l / 2, e.p.z + l / 2]); if e.p.z - l / 2 < q._p[s.bays[-1]].z - 4.6 or e.p.z + l / 2 > q._p[s.bays[0]].z + 4.6: ok("inside its bays: " + want, false, "%s of %s to %s" % [spans[-1], q._p[s.bays[0]].z, q._p[s.bays[-1]].z])
		spans.sort_custom(func(u: Array, v: Array) -> bool: return u[0] < v[0]); for i in range(1, spans.size()): ok("  room between them", spans[i][0] - spans[i - 1][1] > 0.8, "%.2f m" % (spans[i][0] - spans[i - 1][1]))
		ctx.z -= 400.0; kerb.step(0.6, ctx); ok("  gone behind us, bays free again", kerb.on.is_empty() and q.held.is_empty()); kerb.free(); q.free(); kinds.erase(want)
		if kinds.is_empty(): break
	ok("all day scenes built", kinds.keys() == ["sweeper"] or kinds.is_empty(), str(kinds.keys())); b.free(); print("FAILED %d" % bad if bad else "ALL PASS"); quit(1 if bad else 0)
