extends SceneTree
## The plan of the reflection probes, without a picture: godot --headless -s check_probes.gd   (project: this folder)
var bad := 0
func ok(c: bool, what: String) -> void:
	if not c: bad += 1
	print("ok   " if c else "FAIL ", what)

func _line(p: Vector3, yaw: float) -> PackedVector3Array:
	var o := PackedVector3Array(); var d := Vector3(sin(yaw), 0, -cos(yaw))
	for i in range(1, 27): o.append(p + d * 10.0 * i)
	return o

func _init() -> void:
	await process_frame
	var n := PackedInt32Array(); n.resize(16); n[6] = 100; ok(absf(P992ProbeDepth.distance(n) - 2.0 * pow(2.0, 6.4 / 2.3)) < 0.01, "a wall in one step of distance")
	n[1] = 20; n[15] = 30; ok(P992ProbeDepth.distance(n) > 11.0 and P992ProbeDepth.distance(n) < 17.0, "a palm in front and a gap between houses do not move the wall (%.1f m)" % P992ProbeDepth.distance(n))
	n.fill(0); n[15] = 50; ok(P992ProbeDepth.distance(n) > 100.0, "open sky is far")
	var big := 1e9; var grows := true; var over := 0.0
	for i in 400:
		var w := PackedFloat32Array([fmod(i * 7.3, 60.0), fmod(i * 3.1, 90.0) - 1.0, fmod(i * 17.0, 200.0), fmod(i * 11.0, 200.0), fmod(i * 5.0, 100.0)])
		var c := P992StreetProbes.box_of(w, true, i); var l: float = ((c[0] + c[1]) * 0.5).length(); grows = grows and l < big; big = l
		var s := P992StreetProbes.box_of(w, false, i); over = maxf(over, ((s[0] + s[1]) * 0.5).length()); grows = grows and minf(minf(c[0].x, c[1].x), minf(c[0].y, c[1].y)) >= 1.39 and minf(c[0].z, c[1].z) >= 75.0
	ok(grows, "every new picture of the car is smaller than the one before, so the engine takes it first, and the car is inside it")
	for v: float in [0.0, 4.0, 13.0, 31.0]:
		var p := P992StreetProbes.new(); p.mirror = false; p.spread = true; p.car_step = 14.0 if v < 20.0 else 30.0; p.refresh_s = 1e9; root.add_child(p); var at := Vector3.ZERO; var yaw := 0.0
		var most := 0; var faces := 0; var twice := 0; var was := 99; var gap := 0; var seen_twice := 0; var no_car := 0; var jump := 0.0; var far := 0.0; var old := {}; var late := 0
		for f in 1500:
			if f > 300: at += Vector3(sin(yaw), 0, -cos(yaw)) * v / 30.0; yaw += v / 30.0 * (0.012 if f % 600 > 450 else 0.0)
			p.update(at, _line(at, yaw), 1.0 / 30.0)
			var face: int = p._eye._face if p._eye else 99
			if face != was and face in [1, 2, 3, 4, 5, 6]: faces += 1; late += 1 if f > 300 else 0
			if face < 99 and was < 99 and face - was > 1: twice += 1
			was = face
			var all := p.get_children().filter(func(c: Node) -> bool: return c is ReflectionProbe); most = maxi(most, all.size())
			for c: ReflectionProbe in all: var k: float = c.intensity if c.visible else 0.0; jump = maxf(jump, absf(k - old.get(c, 0.0)) if k > 0.0 or c.reflection_mask != 2 else 0.0); old[c] = k      # a car picture is let go only when the next one covers it
			if f > 300:
				if not p._live.has(int(floor(p._travel / p.spacing))): gap += 1
				if p._live.values().any(func(q: Dictionary) -> bool: return q.p.reflection_mask & 2): seen_twice += 1
				if p._car.is_empty() or p._car[-1].fade < 1.0: no_car += 1
				else:
					far = maxf(far, absf(p._travel - p._car[-1].s)); var c: ReflectionProbe = p._car[-1].p; var l := c.global_transform.affine_inverse() * (at + Vector3.UP * 0.6)
					if absf(l.x) > c.size.x * 0.5 or absf(l.y) > c.size.y * 0.5 or absf(l.z) > c.size.z * 0.5: no_car += 1
			if f % 60 == 0: await process_frame
		ok(gap == 0 and no_car == 0 and twice == 0, "%2.0f m/s: a picture for the street and for the car at any time, never two faces in one frame (missing %d and %d)" % [v, gap, no_car])
		ok(seen_twice == 0, "%2.0f m/s: the stations do not cover the car's own picture" % v)
		ok(most <= P992StreetProbes.MOST + 1, "%2.0f m/s: %d probes at most, the atlas holds 13" % [v, most]); ok(jump < 0.12, "%2.0f m/s: no weight jumps (largest step %.3f)" % [v, jump])
		ok((late == 0 or v > 0.0) and far <= maxf(14.0, v * 1.2) + v * (0.25 + P992StreetProbes.fade_s(v)) + 2.0, "%2.0f m/s: %d faces in 40 s (%.2f a frame), the car's picture is from at most %.0f m away" % [v, late, late / 1200.0, far])
		var before: Vector3 = p._car[0].p.position; p.shift(Vector3(100, 0, 50)); ok(p._car[0].p.position.is_equal_approx(before + Vector3(100, 0, 50)) and p._car[0].p.cull_mask != P992ProbeEye.LAYER, "the origin moves: the pictures in use move along"); p.cut(); ok(p._live.is_empty() and p._car.is_empty() and p._job.is_empty(), "a jump starts afresh")
		p.free()
	print("%d wrong" % bad); quit(1 if bad else 0)
