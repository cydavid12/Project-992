extends SceneTree
## Accidents of other cars, without a picture: godot --headless --path Runtime/app -s tests/crash.gd [-- --story=rear --seed=3 --print]
## Needs the cast's scripts in res://cast (rsync Runtime/cast/godot/ Runtime/app/cast/, or tools/plug_in.sh).
var bad := 0; var n := 0; var rise := 0.0
func ok(c: bool, what: String) -> void:
	n += 1
	if not c: bad += 1; print("FAIL ", what)

static func scene(story: String, seed_: int) -> Dictionary:
	var r := RandomNumberGenerator.new(); r.seed = seed_; var sd := 1.0 if seed_ % 2 else -1.0; var l0 := 3.6 * sd; var l1 := 7.2 * sd; var v := r.randf_range(11.0, 24.0); var cars := []
	var add := func(role: String, x: float, z: float, speed: float, kind := "sedan", len_ := 4.8, wid := 1.85) -> void: cars.append({"id": cars.size() + 1, "seed": 5, "kind": kind, "role": role, "x": x, "z": z, "speed": speed, "length": len_, "width": wid})
	match story:
		"rear": add.call("a", l0, 22.0, v + 1.0); add.call("b", l0, 0.0, v, "suv", 4.7, 1.9); add.call("by", l1, 40.0, v); add.call("by", l0, 58.0, v)
		"touch": add.call("a", l0, 9.0, v); add.call("b", l1, 0.0, v, "suv", 4.7, 1.9); add.call("by", l1, 45.0, v)
		"spin": add.call("a", l0, 0.0, clampf(v + 2.0, 13.0, 21.0), "exotic_mid", 4.5, 1.95); add.call("by", l0, 60.0, v)
		"shed": add.call("a", l0, 0.0, v, "box_truck", 8.0, 2.4); add.call("by", l0, 45.0, v)
	return {"story": story, "cars": cars, "grip": 0.85 if story != "spin" else 0.6, "outer": 7.2 + 2.6}

func _init() -> void:
	var opt := {}
	for a in OS.get_cmdline_user_args(): opt[a.trim_prefix("--").get_slice("=", 0)] = a.get_slice("=", 1)
	_impulse(); _sideways()
	for story: String in [opt.story] if opt.has("story") else ["rear", "touch", "spin", "shed"]:
		var good := 0; var most := int(opt.get("places", "8")); var why := {}; var ms := 0; var tries := 0; var dv := []
		for s in [int(opt.seed)] if opt.has("seed") else range(most):
			var b := Time.get_ticks_msec(); var p := CrashPlan.make(scene(story, s), s, 14, 60000); ms += Time.get_ticks_msec() - b; why[p.refused] = int(why.get(p.refused, 0)) + 1
			if opt.has("print"): _tell(p)
			if p.refused != "": continue
			good += 1; _judge(p, "%s %d" % [story, s])
			var top := 0.0
			for h: Dictionary in p.hits: top = maxf(top, h.dv)
			dv.append(snappedf(top, 0.1))
		print("CRASH ", story, ": ", good, " played, ", ms, " ms, refused ", why, ", hardest change of speed ", dv)
		if not opt.has("seed"): ok(good >= most / 2, "%s finds a course in at least half of the places" % story)
	print("largest rise of energy %.3f %%" % (rise * 100.0)); print("P992 crash tests: %d checks, %d failed" % [n, bad]); quit(1 if bad else 0)

## The largest rise of the energy against the lowest value before it, as a share of what there was in the beginning.
static func gain(p: CrashPlan) -> float:
	var low := 1e18; var most := 0.0
	for e in p.energy: low = minf(low, e); most = maxf(most, e - low)
	return most / maxf(p.energy[0], 1.0)

func _tell(p: CrashPlan) -> void:
	print("mistake ", p.t0, " first ", p.first, " rest ", p.rest, " aim ", p._aim, " late ", p._late, " ", p.refused)
	for h: Dictionary in p.hits: print(h)
	for i in p.cars.size(): print(i, " ", p.cars[i].role, " dents ", p.cars[i].dents, " turned ", p.cars[i].turned)
	for k in range(0, int(p.seconds() * 4.0) + 1): print(snappedf(k * 0.25, 0.01), "  ", range(p.cars.size()).map(func(i: int) -> String: var q := p.at(i, k * 0.25); return "%6.1f %6.1f %5.2f v%5.1f s%4.1f" % [q[0], q[1], q[2], q[3], q[9]]))

## Two equal cars, one standing: together they keep the momentum, and the metal takes the rest.
func _impulse() -> void:
	var p := CrashPlan.new(); p.story = "none"; p.grip = 0.0; var a := CrashPlan.Car.new(); var b := CrashPlan.Car.new(); var r := RandomNumberGenerator.new(); a.put({"x": 3.5, "z": 6.0, "speed": 10.0}, r); b.put({"x": 3.5, "z": 0.0, "speed": 0.0}, r); a.m = 1500.0; b.m = 1500.0; p.cars.append(a); p.cars.append(b)
	for i in 360: p._step(1.0 / 240.0)
	ok(absf(a.vz + b.vz + 10.0) < 0.05, "momentum kept: %.3f" % (a.vz + b.vz)); ok(-b.vz > 4.9 and -b.vz < 6.6 and -a.vz > 3.4, "hardly any spring: %.2f %.2f" % [a.vz, b.vz])
	var d := 0.0
	for c: CrashPlan.Car in [a, b]: for e: Dictionary in c.dents: d += e.d
	ok(d > 0.2 and d < 0.8, "crushed %.2f m together" % d); ok(a.dents.size() == 1 and a.dents[0].z < -2.0 and b.dents[0].z > 2.0, "nose and tail are dented, not something else")

## A push at the right front corner turns the car to the right.
func _sideways() -> void:
	var p := CrashPlan.new(); p.story = "none"; p.grip = 0.0; var a := CrashPlan.Car.new(); var b := CrashPlan.Car.new(); var r := RandomNumberGenerator.new(); a.put({"x": 0.0, "z": 6.0, "speed": 10.0}, r); b.put({"x": 1.2, "z": 0.0, "speed": 0.0}, r); p.cars.append(a); p.cars.append(b)
	for i in 240: p._step(1.0 / 240.0)
	ok(a.yaw < -0.02, "hit at the right front, turns right: %.3f" % a.yaw)

func _judge(p: CrashPlan, what: String) -> void:
	var side := signf(p.cars[0].x); var least := 99.0; var jump := 0.0
	for i in p.cars.size():
		for k in p.samples():
			var q := p.at(i, k / 60.0); least = minf(least, q[0] * side - absf(sin(q[2])) * p.cars[i].hl - absf(cos(q[2])) * p.cars[i].hw)
			if k > 0: var o := p.at(i, (k - 1) / 60.0); jump = maxf(jump, Vector2(q[0] - o[0], q[1] - o[1]).length())
	rise = maxf(rise, gain(p)); ok(gain(p) < 0.004, what + ": energy never grows, %.2f %% of it did" % (gain(p) * 100.0)); ok(least >= 1.95, what + ": the Porsche's lane stays free, %.2f m" % least); ok(jump < 0.8, what + ": nothing jumps, %.2f m" % jump)
	for i in p.cars.size():
		for e: Dictionary in p.cars[i].dents: ok(e.d < 0.95, what + ": no car folds up, %.2f" % e.d)
		for j in range(i + 1, p.cars.size()):
			var poly := p._overlap(p.cars[i], p.cars[j]); var area := 0.0
			for k in poly.size(): area += poly[k].cross(poly[(k + 1) % poly.size()]) * 0.5
			ok(absf(area) < 1.0, what + ": they do not stand in each other, %.2f m2" % absf(area))
