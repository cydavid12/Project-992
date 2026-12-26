extends SceneTree
## Who comes too near on the set drive, by the places where bodies are drawn: buses and lorries through others within 90 m of the Porsche, anything against the Porsche, and how close
## the one behind stands while the Porsche stands (the camera is there: 5.1 to 5.4 m behind its tail).
##   godot --headless --path Runtime/app --script <repo>/Runtime/director/tests/near.gd -- [minutes=40] [seed=1] [hour=17] [data=<dir>]
const World := preload("res://director/world_director.gd")
const Place := preload("res://director/director.gd")

func _init() -> void:
	var A := {"minutes": "40", "seed": "1", "hour": "17", "data": ProjectSettings.globalize_path("res://").path_join("../../cache/director").simplify_path()}
	for a in OS.get_cmdline_user_args(): A[a.get_slice("=", 0)] = a.get_slice("=", 1)
	var D := World.new(); D.travel = false; D.fixed_place = "miami"
	D.begin(A.data, "", Time.get_unix_time_from_datetime_string("2026-12-23T00:00:00") + float(A.hour) * 3600.0, int(A.seed))
	if D.path.is_empty(): print("no road graph with a set drive here"); quit(2); return
	var w: float = (Place as GDScript).get_script_constant_map().get("SHARE", 0.58); var S = D.sim; var K: Dictionary = S.KINDS; var pairs := {}; var mine := {}; var gaps := {}; var deepest := 0.0; var longs := {}
	for n in int(float(A.minutes) * 300.0):
		var f: Dictionary = D.frame(0.2, false); var P: Dictionary = Place._mid(f.car.pose, 2.457); var me := [P.x, P.z, P.yaw, 4.57, 1.9, P.y]
		var all := []
		for t: Dictionary in f.traffic:
			var q := Place._mid(t.pose, K[t.kind][0] * w); if Vector2(q.x - P.x, q.z - P.z).length() < 90.0: all.append([q.x, q.z, q.yaw, K[t.kind][0], K[t.kind][1], q.y, t.seed, t.kind, t.id])
		for i in all.size():
			var a: Array = all[i]; if a[3] >= 6.5: longs[a[6]] = true
			if absf(a[5] - me[5]) < 1.9 and depth(a, me) > 0.0: mine[a[6]] = maxf(mine.get(a[6], 0.0), depth(a, me))
			for j in range(i + 1, all.size()):
				var b: Array = all[j]; if maxf(a[3], b[3]) < 6.5 or absf(a[5] - b[5]) > 1.9 or Vector2(a[0] - b[0], a[1] - b[1]).length() > 13.0: continue
				var d := depth(a, b); if d > 0.05: var k := "%s-%s" % [mini(a[6], b[6]), maxi(a[6], b[6])]; pairs[k] = [maxf(pairs.get(k, [0.0])[0], d), a[7], b[7]]; deepest = maxf(deepest, d)
			if S.still[0] > 5.0 and S.still[a[8]] > 5.0:
				var r := Vector2(a[0] - P.x, a[1] - P.z); var fwd := Vector2(-sin(P.yaw), -cos(P.yaw)); var back: float = -r.dot(fwd) - a[3] * 0.5 - 2.285
				if back > 0.0 and back < 9.0 and absf(r.cross(fwd)) < 1.6 and absf(a[5] - me[5]) < 1.9: gaps[a[6]] = minf(gaps.get(a[6], 9.0), back)
	var g: Array = gaps.values(); g.sort()
	print("near: %.1f km, %d long vehicles seen, %d pairs of them with others (deepest %.2f m) %s" % [D.report.km, longs.size(), pairs.size(), deepest, pairs.values().slice(0, 8)])
	print("near: against the Porsche %s; stood behind it: %d, nearest %s m; kept apart %d ticks, stands over 4 min %d" % [mine.values(), g.size(), g.slice(0, 6).map(func(x: float) -> float: return snappedf(x, 0.01)), S.stat.get("kept_apart", 0), D.report.stuck])
	quit(1 if not pairs.is_empty() or not mine.is_empty() or (not g.is_empty() and g[0] < 5.4) else 0)

static func depth(a: Array, b: Array) -> float:
	var d := Vector2(b[0] - a[0], b[1] - a[1]); var least := INF; var af := Vector2(-sin(a[2]), -cos(a[2])); var bf := Vector2(-sin(b[2]), -cos(b[2])); var ar := Vector2(-af.y, af.x); var br := Vector2(-bf.y, bf.x)
	for u: Vector2 in [af, ar, bf, br]:
		var gap: float = (absf(af.dot(u)) * a[3] + absf(ar.dot(u)) * a[4] + absf(bf.dot(u)) * b[3] + absf(br.dot(u)) * b[4]) * 0.5 - absf(d.dot(u)); if gap <= 0.0: return 0.0
		least = minf(least, gap)
	return least
