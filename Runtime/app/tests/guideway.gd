extends SceneTree
## Trains on built tracks: every car stands on the guideway at its height, moves without a jump, stops in stations; no other train is drawn in Miami. Shapes: triangles, size.
##   godot --headless --path . -s tests/guideway.gd
const Ambient := preload("res://director/ambient.gd")
var n := 0; var bad := 0
func ok(c: bool, what: String) -> void:
	n += 1; if not c: bad += 1; print("FAIL ", what)

func _init() -> void:
	var A := Ambient.new(); A.rails = A._built("miami"); A.place = "miami"
	ok(A.rails.size() == 5, "five built lines (%d)" % A.rails.size())
	var worst := 0.0; var high := 0.0; var jump := 0.0; var fast := 0.0; var rows := 0; var stood := 0; var most := 0; var last := {}; var cost := 0; var far := Vector2(-3000, 100)
	var t0 := 1767294000.0
	for step in 6000:                                      # ten minutes, every tenth of a second
		var t := t0 + step * 0.1; var out := []; var c0 := Time.get_ticks_usec()
		for k in A.rails.size(): A._on_rails(k, t, far, 12.0, out)
		cost += Time.get_ticks_usec() - c0; most = maxi(most, out.size()); var now := {}
		for m: Dictionary in out:
			rows += 1; var l: Dictionary = A.rails[m.line]
			for i: int in m.cars.size():
				var p: Vector3 = m.cars[i][0]; var d: Vector3 = m.cars[i][1]; now[[m.id, i]] = p
				ok(absf(d.length() - 1.0) < 0.01 and absf(d.y) < 0.12, "direction") if step % 50 == 0 else null
				if step % 25 == 0:
					var best := INF; var y := 0.0
					for j in l.p.size() - 1:
						var e := Geometry2D.get_closest_point_to_segment(Vector2(p.x, p.z), l.p[j], l.p[j + 1]); var q := e.distance_to(Vector2(p.x, p.z))
						if q < best: best = q; y = lerpf(l.y[j], l.y[j + 1], e.distance_to(l.p[j]) / maxf(l.p[j].distance_to(l.p[j + 1]), 0.01))
					worst = maxf(worst, best); high = maxf(high, absf(y - p.y))
				if last.has([m.id, i]): var g: float = last[[m.id, i]].distance_to(p); fast = maxf(fast, g * 10.0); stood += int(g < 0.001); if g > 1.6: jump = maxf(jump, g)
		last = now
	print("guideway: %d rows, at most %d trains near, off the line at most %.2f m, in height %.2f m, fastest %.1f m/s, jumps %.2f m, standing %d car rows, %.0f us a call" % [rows, most, worst, high, fast, jump, stood, cost / 6000.0])
	ok(rows > 3000, "trains run"); ok(worst < 0.9, "cars on the line (chord in bends)"); ok(high < 0.25, "cars at the height of the track"); ok(jump == 0.0, "no jump"); ok(stood > 100, "they stop in stations"); ok(fast < 14.0, "speed")
	var S := preload("res://cast/rail_shapes.gd"); var T: Variant = load("res://cast/trains.gd").new()
	for w: String in ["mover", "cab", "mid", "engine", "coach", "mast2"]:
		var m: ArrayMesh = T.mesh(w); var b := m.get_aabb(); var tri := m.surface_get_array_index_len(0) / 3
		print("  %-7s %5d triangles, %.2f x %.2f x %.2f m" % [w, tri, b.size.x, b.size.y, b.size.z]); ok(tri > 100 and tri < 9000 and b.position.y > -0.4, w)
	T.free(); print("guideway: %d checks, %d failed" % [n, bad]); quit(1 if bad else 0)
