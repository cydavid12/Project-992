extends SceneTree
## A Mac that needs 0.14 s for each picture while the app hands over at most 0.1 s (core/pace.gd): the road must never be wiped clean, and the sky's clock keeps up. And a drive that
## begins on a road too short to change lane stands in the lane its next turn leaves from.
##   godot --headless --path Runtime/app --script <repo>/Runtime/director/tests/slow.gd        about three minutes
const World := preload("res://director/world_director.gd")
var bad := 0
func ok(good: bool, what: String) -> void:
	print("ok   " if good else "FAIL ", what); bad += 0 if good else 1

func _start(t: float) -> Object:
	var D := World.new(); D.travel = false; D.fixed_place = "miami"
	D.begin(ProjectSettings.globalize_path("res://").path_join("../../cache/director").simplify_path(), "", t, 5); return D

func _init() -> void:
	var t := float(Time.get_unix_time_from_datetime_string("2026-12-26T15:00:00")); var D := _start(t)
	if D.path.is_empty(): print("no road graph with a set drive for miami here"); quit(2); return
	D.follow(t, 0.0); D.frame(0.1, false); var real := t; var gone := 0; var wakes := 0; var most := 0.0; var fewest := 999
	for i in 3000:                                     # seven minutes, 120 s of them lost
		var before := {}
		var at: Vector2 = D.sim.ego_xy(); var h: Vector2 = D.graph.dir(D.sim.lane_of(0), D.sim.s_of(0))      # only what can be seen: when the Porsche leaves a causeway, the cars of the far half go behind its back, dozens at once
		for k in range(1, 128): if D.sim.on[k] == 1: var q: Vector3 = D.graph.pos(D.sim.lane_of(k), D.sim.s_of(k)); if D.sim.visible_from(Vector2(q.x, q.z), at, h, false): before[D.sim.seed_of[k]] = true
		real += 0.14; D.follow(real, 0.1); var f: Dictionary = D.frame(0.1, false)
		if f.news.any(func(n: Dictionary) -> bool: return n.what == "wake"): wakes += 1
		var left := 0
		for k in range(1, 128): if D.sim.on[k] == 1 and before.has(D.sim.seed_of[k]): left += 1
		gone = maxi(gone, before.size() - left); fewest = mini(fewest, left); most = maxf(most, absf(real - D.local))
	ok(wakes == 0 and gone < 6, "a slow Mac: %d cuts, at most %d cars in sight gone at once, never fewer than %d" % [wakes, gone, fewest]); ok(most < 180.5, "the sky's clock at most %.0f s behind" % most)
	for i in 600: real += 0.1; D.follow(real, 0.1); D.frame(0.1, false)
	var one: float = absf(real - D.local); for i in 6000: real += 0.1; D.follow(real, 0.1); D.frame(0.1, false)
	ok(absf(real - D.local) < one * 0.6 + 0.5, "quick again: from %.1f to %.1f s behind in ten minutes" % [one, absf(real - D.local)])
	real += 600.0; D.follow(real, 0.1); ok(D.frame(0.1, false).news.any(func(n: Dictionary) -> bool: return n.what == "wake") and absf(D.local - real) < 0.3, "a nap of ten minutes is a cut to now")
	# every road of the drive under 40 m
	var st: Dictionary = D.state(); var short := 0; var wrong := 0
	for i in D.path.size():
		var e: int = D.path[i]; if D.graph.edge_len[e] > 40.0 or D.graph.edge_lanes[e] < 2: continue
		st.edge = e; st.path_i = i; st.s = 6.0; D.resume(st); short += 1; var turn: int = D.plan.get(Vector2i(e, D.path[(i + 1) % D.path.size()]), -1)
		if turn >= 0 and D.sim.lane_of(0) != D.graph.conn_from[turn]: wrong += 1
	ok(short > 0 and wrong == 0, "%d short roads of the drive, begun in the wrong lane on %d" % [short, wrong])
	_over()
	print("P992 slow: %d failed" % bad); quit(1 if bad else 0)

## Changing lanes at 60 pictures a second: no step sideways beyond what the lane change itself is (at most about 1.5 m/s), and the Porsche points where it goes.
func _over() -> void:
	var D := _start(float(Time.get_unix_time_from_datetime_string("2026-12-23T17:00:00"))); var S = D.sim; var was := {}; var worst := {true: 0.0, false: 0.0}; var changes := 0; var slip := 0.0; var on := false
	for n in 36000:
		var f: Dictionary = D.frame(1.0 / 60.0, false)
		for i in range(0, 128):
			if S.on[i] != 1 or S.far[i] == 1 or S.latq0[i] >= 1.0 or S.latq0[i] > S.latq[i] or S.park[i] > 0.0 or S.leave[i] > 0.0: was.erase(i); continue
			var p: Vector3 = f.car.pose.origin if i == 0 else f.traffic.filter(func(t: Dictionary) -> bool: return t.id == i)[0].pose.origin; var h := Vector2(S.g.dir(S.lane_of(i), S.s_of(i) - S.ln[i] * 0.78))
			if was.has(i):                                    # against the lane where the rear axle is, or a bend counts as sliding
				var d := Vector2(p.x - was[i].x, p.z - was[i].z); worst[i == 0] = maxf(worst[i == 0], absf(d.cross(h)) * 60.0)
				if i == 0 and d.length() > 0.01: var fwd := Vector2(-f.car.pose.basis.z.x, -f.car.pose.basis.z.z).normalized(); slip = maxf(slip, absf(rad_to_deg(d.angle_to(fwd))))
			was[i] = p
		if (S.latq[0] < 1.0) != on: on = not on; changes += int(on)
	ok(changes > 0 and worst[true] < 2.2 and worst[false] < 2.6, "%d lane changes of the Porsche: sideways at most %.1f m/s, others %.1f" % [changes, worst[true], worst[false]]); ok(slip < 4.0, "the Porsche's rear axle rolls where it points, at most %.1f degrees off" % slip)
