extends SceneTree
## Numbers behind the rig, no picture: godot --headless --path Runtime/app --script res://vehicle/check.gd . Exit code 1 on failure.
var bad := 0
## Box round the real points, not round rotated boxes (a turned wheel's box is 1.4 times too large).
static func points_box(list: Array, up: Transform3D) -> AABB:
	var lo := Vector3.ONE * 99; var hi := -lo
	for m: MeshInstance3D in list:
		var x := up.affine_inverse() * m.global_transform
		for i in m.mesh.get_surface_count():
			for v: Vector3 in m.mesh.surface_get_arrays(i)[Mesh.ARRAY_VERTEX]: var q := x * v; lo = lo.min(q); hi = hi.max(q)
	return AABB(lo, hi - lo)
func ok(what: String, fine: bool, more := "") -> void:
	print("ok    " if fine else "FAIL  ", what, "  ", more); if not fine: bad += 1
func _initialize() -> void: _run()
func _run() -> void:
	var car: Node3D = (load("res://vehicle/car.tscn") as PackedScene).instantiate(); root.add_child(car); await process_frame
	for w: String in ["FL", "FR", "RL", "RR"]: ok("node " + w, car.hubs[w] != null and car.spins[w] != null)
	# Straight: 100 m at 20 m/s turns each wheel by 100 / rolling radius.
	for i in 150: car.drive({"speed": 20.0}, 1.0 / 30.0)
	for w: String in ["FL", "RR"]:
		var want := fposmod(100.0 / car.RADIUS[w[0]], TAU); ok("no slip " + w, absf(angle_difference(car._angle[w], want)) < 0.01, "%.3f / %.3f rad" % [car._angle[w], want])
	# Left curve: inner front wheel turns further, both aim at one centre on the rear axle.
	for i in 90: car.drive({"speed": 8.0, "steer": 0.20}, 1.0 / 30.0)
	var al: float = (car.hubs.FL as Node3D).global_basis.get_euler().y; var ar: float = (car.hubs.FR as Node3D).global_basis.get_euler().y
	ok("Ackermann", al > ar and ar > 0.15, "left %.3f right %.3f" % [al, ar])
	var cl := 2.457 / tan(al) + 0.806; var cr := 2.457 / tan(ar) - 0.806; ok("one turning centre", absf(cl - cr) < 0.5, "%.2f m and %.2f m" % [cl, cr])
	var roll: float = car._spring.roll.x; ok("body leans out of the curve", roll < -0.001 and roll > -0.06, "%.2f deg" % rad_to_deg(roll))
	var body_up: Vector3 = car.body.global_basis.y; var hub_y: float = (car.hubs.RL as Node3D).global_position.y; ok("wheels stay on the road", absf(hub_y - 0.359) < 0.002, "hub %.4f m, body lean %.3f" % [hub_y, body_up.x])
	for i in 60: car.drive({"speed": 20.0, "accel": -8.0, "brake": 1.0, "night": 1.0, "indicator": 1, "indicator_lit": true, "wetness": 1.0, "travel": {"FL": 0.03}}, 1.0 / 30.0)
	ok("nose dips under braking", car._spring.pitch.x < -0.005, "%.2f deg" % rad_to_deg(car._spring.pitch.x)); ok("one wheel over a bump", absf((car.hubs.FL as Node3D).global_position.y - 0.342 - 0.03) < 0.003, "%.4f" % (car.hubs.FL as Node3D).global_position.y)
	ok("lamps", car.channels.brake == 1.0 and car.channels.head == 1.0 and car.channels.indicator_r == 1.0 and car.channels.indicator_l == 0.0); ok("spray", (car._spray[2] as GPUParticles3D).emitting)
	for i in 90: car.drive({"speed": 0.0}, 1.0 / 30.0)
	var near: Array = car.find_children("*_Mesh_L1", "MeshInstance3D", true, false); var size := points_box(near, Transform3D()); print("Porsche size ", size.size, " low ", size.position.y)
	ok("length and height of the datum", absf(size.size.z - 4.572) < 0.03 and absf(size.size.y - 1.322) < 0.03, "4.572 long, 1.322 high"); ok("tyres meet the road", absf(size.position.y + 0.008) < 0.006, "%.4f m, 0.008 is the tyre's own flattening" % size.position.y); car.free()
	var n := 0
	for f in ResourceLoader.list_directory("res://vehicle/traffic"):
		if not f.ends_with(".tscn"): continue
		var t: Node3D = (load("res://vehicle/traffic/" + f) as PackedScene).instantiate(); root.add_child(t); await process_frame
		for id in 4: t.drive({"id": id, "seed": id * 7, "speed": 10.0, "brake": id == 1, "indicator": id - 1, "lights": true, "steer": 0.1}, 0.033)
		var i: Dictionary = t._now.info; var box := points_box(t._now.parts.filter(func(m: MeshInstance3D) -> bool: return m.get_meta("lod") == 0), t.global_transform)
		# the sheet of the snowplough leaves out its blade (0.81 m)
		if absf(box.size.z - float(i.L) - (0.81 if f.begins_with("snowplough") else 0.0)) > 0.45 or absf(box.position.y) > 0.03: ok(f, false, "size %s low %.3f, sheet %.2f x %.2f x %.2f" % [box.size, box.position.y, i.L, i.W, i.H])
		n += 1; t.free()
	ok("traffic kinds built and driven", n >= 26 + 9, str(n)); print("FAILED %d" % bad if bad else "ALL PASS"); quit(1 if bad else 0)
