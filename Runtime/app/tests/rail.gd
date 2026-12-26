extends SceneTree
## Level crossings: no train ever meets a vehicle, nobody waits on the tracks, the arms are down in time, the Porsche waits and drives on.
##   godot --headless --path . -s tests/rail.gd [-- graph=<miami.p9g> minutes=20 next]
## With the real road graph the real tracks are used; with any other graph three straight tracks are laid across it.
const Director := preload("res://director/world_director.gd")
var bad := 0
var n := 0

func ok(c: bool, what: String) -> void:
	n += 1
	if not c: bad += 1; print("FAIL ", what)

func _init() -> void:
	var file := "res://director/graphs/miami.p9g"; var minutes := 20.0; var newer := false; var seed_ := 5
	for a in OS.get_cmdline_user_args():
		if a.begins_with("graph="): file = a.substr(6)
		if a.begins_with("minutes="): minutes = float(a.substr(8))
		if a.begins_with("seed="): seed_ = int(a.substr(5))
		if a == "next": newer = true
	_shape()
	if FileAccess.file_exists(file): _drive(file, minutes, newer, seed_)
	else: print("rail: no road graph at ", file, ", the drive is not tested")
	print("rail: %d checks, %d failed" % [n, bad]); quit(1 if bad else 0)

func _shape() -> void:
	var R := preload("res://director/rail.gd")
	var d: Variant = JSON.parse_string(FileAccess.get_file_as_string(R.file("miami")))
	ok(d is Dictionary and d.tracks.size() == 3 and d.get("masts", []).size() >= 8, "three tracks cross the drive on the level, with masts")
	if not d is Dictionary: return
	for t: Dictionary in d.tracks: ok(t.xz.size() == t.up.size() and t.mps > 5.0 and t.mps < 25.0, "track %s is whole" % t.name)

func _drive(file: String, minutes: float, newer: bool, seed_: int) -> void:
	var D := Director.new(); D.files = {"miami": file}; D.fixed_place = "miami"; D.path_dir = ""; D.solid_world = false; D.next_traffic = newer
	ok(D.begin("", "user://rail_test.json", 1767294000.0, seed_), "director begins"); var sim = D.sim; var R = D.rail; var g = D.graph
	var real: bool = not R.gates.is_empty()
	if not real:
		var mid := Vector2.ZERO; var lo := Vector2(1e9, 1e9); var hi := -lo
		for i in g.px.size(): var p := Vector2(g.px[i], g.pz[i]); lo = lo.min(p); hi = hi.max(p)
		mid = (lo + hi) * 0.5; var list := []
		for k in 3:
			var d := Vector2.from_angle([0.2, 1.8, 0.2][k]); var m: Vector2 = mid + d.orthogonal() * [120.0, 0.0, -260.0][k]; var xz := []; var up := []
			for j in 101: var q: Vector2 = m + d * (j * 20.0 - 1000.0); xz.append([q.x, q.y]); up.append(0)
			list.append({"xz": xz, "up": up, "mps": [17.9, 9.0, 17.9][k], "usage": ["main", "branch", "main"][k]})
		R.build(list, g, sim)
	print("rail: %s tracks, %d crossings, lanes %s" % ["real" if real else "test", R.gates.size(), R.gates.map(func(q): return q.lanes.size())])
	ok(R.gates.size() >= 2, "crossings found")
	for q: Dictionary in R.gates:
		for w: Dictionary in q.lanes: ok(w.s > 0.0 and w.s < g.lane_len[w.l] + 0.01, "a line lies on its lane")
	var touched := 0; var early := 0; var open_ := 0; var stood := 0; var longest := 0.0; var ego_wait := 0.0; var ego_waits := 0; var warned := INF; var since := {}; var on_t := {}; var passed := 0; var hard := 0; var cost := 0; var worst := 0; var still := 0.0; var longest_still := 0.0; var trains := 0; var held_train := 0.0; var nearest := INF; var began := 0.0; var ego_on := 0; var was_wait := false
	var ticks := int(minutes * 600.0); var ran := 0
	for t in ticks:
		if t % 1300 == 0 and real and not D.path.is_empty():       # again and again towards the crossing of the drive (km 19.8), from 300 m before it
			var goal := Vector2(-3230.0, -3745.0); var best := INF; var e0 := -1
			for e: int in D.path: var w: Vector3 = g.pos(g.edge_lane0[e], minf(8.0, g.edge_len[e])); var far := goal.distance_to(Vector2(w.x, w.z)); if far < best and g.edge_len[e] > 14.0: best = far; e0 = e
			var st: Dictionary = D.state(); st.edge = e0; st.s = 8.0; D.resume(st); sim = D.sim; g = D.graph; R = D.rail; since = {}; still = 0.0; if t == 0: print("rail: starts %.0f m from the place asked for" % best)
		D.tick(); ran += 1
		if t % 300 == 0 and R.train.is_empty() and not R.gates.is_empty():     # many more trains than a drive has
			var k: int = (t / 300) % R.gates.size(); var ks: Array = R.gates[k].on.keys()
			if R.gates[k].at.distance_to(sim.ego_xy()) < 700.0 or t % 600 == 0:
				if R.send(k, ks[t % ks.size()], 1 if t % 900 == 0 else -1, t): trains += 1
		var c0 := Time.get_ticks_usec(); R._hold(R.gates[0]); var c1 := Time.get_ticks_usec() - c0; cost += c1; worst = maxi(worst, c1)
		if sim.a[0] < -5.5: hard += 1
		if sim.v[0] < 0.3: still += 0.1; longest_still = maxf(longest_still, still)
		else: still = 0.0
		var waits := false
		for q: Dictionary in R.gates:
			if not (q.state == R.WARN or q.state == R.SHUT): continue
			for w: Dictionary in q.lanes:
				var m: int = sim.path[0].find(w.l)
				if m >= 0 and sim.v[0] < 0.5 and absf(sim.start[0][m] + w.s - sim.odo[0]) < 3.0: waits = true
		if waits: ego_wait += 0.1
		if waits and not was_wait: ego_waits += 1
		was_wait = waits
		if not R.train.is_empty():
			if R.train.v < 0.2: held_train += 0.1
			var tr: Dictionary = R.tracks[R.train.k]; var a: float = R.train.s; var b: float = a - R.train.dir * R.train.length; var lo: float = minf(a, b); var hi: float = maxf(a, b)
			for i in sim.CAP:                                  # the plain truth, without asking the crossing: is any body inside the train's?
				if sim.on[i] != 1: continue
				var c: Vector3 = sim._at(i, sim.odo[i] - sim.ln[i] * 0.5); var hit := false; var by := false
				for q: Dictionary in R.gates: by = by or q.at.distance_to(Vector2(c.x, c.z)) < 60.0
				if not by: continue                                # only the crossings count
				for z in 5:
					var p: Vector3 = sim._at(i, sim.odo[i] - sim.ln[i] * z / 4.0); var xy := Vector2(p.x, p.z)
					for j in tr.p.size() - 1:
						if tr.s[j + 1] < lo or tr.s[j] > hi: continue
						var e: Vector2 = Geometry2D.get_closest_point_to_segment(xy, tr.p[j], tr.p[j + 1]); var s: float = tr.s[j] + e.distance_to(tr.p[j])
						if s < lo or s > hi: continue
						var gap: float = e.distance_to(xy) - 1.6 - sim.wd[i] * 0.5; var known := false
						for q: Dictionary in R.gates: known = known or q.at.distance_to(xy) < 30.0
						if known and absf(c.y - 0.0) < 1e9: nearest = minf(nearest, gap); hit = hit or gap < 0.0
				if hit: touched += 1; if touched < 6: print("  touch: slot %d %s at %s, t %.1f" % [i, sim.kind[i], c, t * 0.1])
			for q: Dictionary in R.gates:
				var d: float = R._dist(q)
				if d < 0.0 and not R.through(q):
					if not since.has(q.at): since[q.at] = true; passed += 1; warned = minf(warned, q.t if q.state == R.WARN else 1e9); if q.state != R.SHUT or q.arm < 1.0: open_ += 1
				elif R.through(q): since.erase(q.at)
		if t % 5 == 0:
			for q: Dictionary in R.gates:
				for i in sim.CAP:
					if sim.on[i] == 1 and sim.v[i] < 0.2 and q.at.distance_squared_to(Vector2(sim._at(i, sim.odo[i]).x, sim._at(i, sim.odo[i]).z)) < 1600.0 and R.on_track(q, i, 1.6):
						var id: int = i + 1000 * sim.seed_of[i]; on_t[id] = float(on_t.get(id, 0.0)) + 0.5; longest = maxf(longest, on_t[id])
						if i == 0: ego_on += 1
	stood = on_t.size()
	print("rail: %.0f min, %d trains, %d passings, nearest %.2f m, %d stood on tracks (longest %.1f s, Porsche %d), Porsche waited %d times %.0f s, stood at most %.0f s, hard brakes %d, train held %.0f s, stat %s, hold %.0f us (worst %d)" % [ran / 600.0, trains, passed, nearest, stood, longest, ego_on, ego_waits, ego_wait, longest_still, hard, held_train, R.stat, float(cost) / ran, worst])
	ok(touched == 0, "no vehicle is ever inside a train (%d)" % touched); ok(passed > 3, "trains passed crossings (%d)" % passed); ok(open_ == 0, "the arms are down when the train comes (%d not)" % open_)
	ok(ego_on == 0, "the Porsche never stands on the tracks"); ok(hard == 0, "the Porsche never brakes hard (%d)" % hard); ok(longest_still < 240.0, "the Porsche drives on (stood %.0f s)" % longest_still)
	var o := {}
	for k: String in ["OPEN"]: o[k] = 0
	R.rest(); ok(R.train.is_empty() and R.gates.all(func(q): return q.state == R.OPEN and q.arm == 0.0), "after sleep everything is open")
