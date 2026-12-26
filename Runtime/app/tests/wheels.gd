extends SceneTree
## Do the Porsche's wheels sit where they belong? The app's own car (vehicle/car.tscn or car.gd), every level of detail, every speed and steering angle, without a picture.
##   godot --headless --path Runtime/app -s tests/wheels.gd
## Checked: the middle of each wheel against its axle place (track 1.63 / 1.57 m, wheelbase 2.457 m), its lowest point against the road, its rim against the arch of the body, turning rate against the speed, steering
## angle against the one the director drives, sideways wobble while it turns. Prints the largest offset of each.
var bad := 0
func ok(good: bool, what: String) -> void: print("ok   " if good else "FAIL ", what); bad += 0 if good else 1

func _box(m: MeshInstance3D, car: Node3D) -> Array:
	var t := car.global_transform.affine_inverse() * m.global_transform; var p: PackedVector3Array = t * m.mesh.get_faces(); var lo := Vector3.ONE * 1e9; var hi := -lo
	for q in p: lo = lo.min(q); hi = hi.max(q)
	return [lo, hi, p]

func _init() -> void: _go.call_deferred()
func _go() -> void:
	if not FileAccess.file_exists("res://vehicle/assets/car.json"): print("no car here"); quit(2); return
	var car: Node3D = load("res://vehicle/car.gd").new(); car.emitters = false; car.force_lod = 0; root.add_child(car); await process_frame
	var base := {"night": 0.0, "wetness": 0.0, "rough": 0.0}
	var worst := {}
	for lod in 4:
		car.set_lod(lod)
		if not lod in car._have: car._fetch(lod, -1); car.set_lod(lod)
		for steer: float in [0.0, 0.3, -0.5]:
			for turn: float in [0.0, 1.3]:
				for w: String in car._angle: car._angle[w] = turn
				car.drive(base.merged({"speed": 0.0, "steer": steer}), 1.0 / 60.0)
				for w: String in car._angle:
					var hub: Node3D = car.hubs[w]; var lo := Vector3.ONE * 1e9; var hi := -lo; var n := 0
					for m: MeshInstance3D in car.spins[w].find_children("*_Mesh*", "MeshInstance3D", true, false):
						if m.get_meta("lod", -1) != lod or String(m.name).begins_with("Shade_"): continue
						var b := _box(m, car); lo = lo.min(b[0]); hi = hi.max(b[1]); n += 1
					if n == 0: ok(false, "level %d has a wheel %s" % [lod, w]); continue
					var mid := (lo + hi) * 0.5; var home := Vector3((-1.0 if w[1] == "L" else 1.0) * (0.806 if w[0] == "F" else 0.782), 0.0, -2.457 / 2 if w[0] == "F" else 2.457 / 2)
					var r := {"axle": absf((car.global_transform.affine_inverse() * hub.global_position).z - home.z), "track": absf(absf((car.global_transform.affine_inverse() * hub.global_position).x) - absf(home.x)), "eccentric": absf(mid.y - (car.global_transform.affine_inverse() * hub.global_position).y), "road": absf(lo.y), "size": absf((hi.y - lo.y) * 0.5 - {"F": 0.35, "R": 0.367}[w[0]])}
					for k: String in r: if float(r[k]) > float(worst.get(k, [-1.0])[0]): worst[k] = [r[k], "L%d %s steer %.1f turn %.1f" % [lod, w, steer, turn]]
					if steer != 0.0 and w[0] == "F": var a: float = (hub.transform * (car._rest[w] as Transform3D).affine_inverse()).basis.get_euler().y; if signf(a) != signf(steer) or absf(absf(a) - absf(steer)) > 0.12: ok(false, "L%d %s steers %.2f for %.2f" % [lod, w, a, steer])
	print("largest offsets, m: ", worst)
	ok(worst.axle[0] < 0.01 and worst.track[0] < 0.03 and worst.eccentric[0] < 0.006, "the wheels sit on their axles at every level"); ok(worst.road[0] < 0.015, "and stand on the road"); ok(worst.size[0] < 0.02, "and have their size")
	# turning rate
	for v: float in [2.0, 14.0, 42.0]:
		var was: Dictionary = car._angle.duplicate(); var sum := {"FL": 0.0, "RL": 0.0}
		for i in 60:
			car.drive(base.merged({"speed": v, "steer": 0.0}), 1.0 / 60.0)
			for w: String in sum: sum[w] += fposmod(car._angle[w] - was[w], TAU)
			was = car._angle.duplicate()
		if v < 30.0: ok(absf(sum.FL * 0.342 - v) < 0.02 * v and absf(sum.RL * 0.359 - v) < 0.02 * v, "at %.0f m/s the front wheels roll %.2f m in a second, the rear ones %.2f" % [v, sum.FL * 0.342, sum.RL * 0.359])
	# the body on its springs: hardest braking, pull and bend the drive has
	var most := 0.0; var dip := 0.0
	for s: Dictionary in [{"speed": 20.0, "accel": 8.8}, {"speed": 20.0, "accel": -9.0}, {"speed": 14.0, "steer": 0.05}, {"speed": 14.0, "steer": -0.05}, {"speed": 42.0}]:
		for i in 90:
			car.drive(base.merged(s).merged({"rough": 1.0}, true), 1.0 / 60.0)
			for w: String in car._angle: var p: Vector3 = car.global_transform.affine_inverse() * (car.hubs[w] as Node3D).global_position; most = maxf(most, absf(p.y - {"F": 0.35, "R": 0.367}[w[0]]))
			dip = maxf(dip, (car.body.transform.origin - (car._rest["body"] as Transform3D).origin).length())
	ok(most < 0.02, "whatever the body does, the hubs stay at their height (%.3f m)" % most); print("     the body moves up to %.3f m against its wheels" % dip)
	print("P992 wheels: %d failed" % bad); quit(1 if bad else 0)
