extends SceneTree
## Thousands of approaches of the Porsche to a real traffic light that changes at every moment of the approach: 5 to 31 m/s, dry and wet, with and without a car ahead,
## steady, pulling away or already braking. Counts crossings on red (by the lamp itself, not by the simulation) and the hardest braking.
##   godot --headless --path Runtime/app --script <repo>/Runtime/director/tests/lamps.gd -- [place=miami] [traffic=next] [lamps=12] [cases=2500] [seed=1] [sim=<another file, to see that the test finds an old fault>]
const MOODS := ["steady", "pulling away", "already braking", "slows on the way"]


func _init() -> void:
	var A := {"place": "miami", "traffic": "", "lamps": "12", "cases": "2500", "seed": "1"}
	for a in OS.get_cmdline_user_args():
		A[a.get_slice("=", 0)] = a.get_slice("=", 1)
	var G = load("res://director/road_graph.gd").new()
	G.load_file(ProjectSettings.globalize_path("res://").path_join("../../cache/director/" + A.place + ".p9g").simplify_path())
	var P: Dictionary = JSON.parse_string(FileAccess.get_file_as_string("res://director/paths/" + A.place + ".json"))
	var S = load(A.sim if A.has("sim") else "res://director/traffic_sim%s.gd" % ("_next" if A.traffic == "next" else ""))
	var L := []                                               # lamps of the set drive behind a long lane, longest first
	for i in P.edges.size():
		var c := int(P.turns[i])
		if G.conn_tls[c] >= 0 and G.lane_len[G.conn_from[c]] > 90.0 and G.edge_len[int(P.edges[(i + 1) % P.edges.size()])] > 40.0:
			L.append([G.lane_len[G.conn_from[c]], c, i])
	L.sort_custom(func(a, b): return a[0] > b[0])
	L = L.slice(0, int(A.lamps))
	var n := 0; var tries := 0; var red := 0; var stopped := 0; var crossed := 0; var worst := 0.0; var over := 0; var bumps := 0; var red_how := []; var why := {}
	var t := Time.get_ticks_msec()
	var r := RandomNumberGenerator.new()
	var s = S.new(G, r, r)
	var redstart := {}
	while n < int(A.cases):
		r.seed = int(A.seed) * 1000003 + tries
		tries += 1
		var q: Array = L[r.randi() % L.size()]
		var c: int = q[1]
		var l: int = G.conn_from[c]
		if not redstart.has(c):                                 # a moment at which it turns red
			var at := 0.0
			while G.signal_of(c, at) == 0:
				at += 0.5
			redstart[c] = at + G.until_red(c, at)
		var turns: float = redstart[c]
		var v := r.randf_range(5.0, 31.0)
		var d: float = v * v / 3.0 + v * 3.0 + 25.0
		if d > G.lane_len[l] - 12.0:
			continue
		var wet := r.randi() % 2
		var lead := r.randi() % 2
		var mood := r.randi() % 4                                # steady, pulling away, already braking, slows down on the way for what lies behind the light
		var slows := r.randf_range(10.0, d * 0.95)
		var slower := r.randf_range(0.3, 0.8)
		var gap := r.randf_range(1.2, 3.0)
		var set_up := func(left: float) -> void:
			for i in 2:                                             # an empty road again
				if s.on[i] == 1: s.remove(i)
			s.resv.clear(); s.claims.clear(); s.pause.clear(); s.over.clear(); s.push = 0.0
			s.target = 0; s.ped_rate = 0.0; s.strict = false; s.fill = 0.0
			s.mu = 0.72 if wet else 1.0
			s.show = PackedFloat32Array(); s.show.resize(G.ne); s.show.fill((v * (1.25 if mood == 1 else 0.6 if mood == 2 else 1.0)) / G.lane_speed[l])
			s.now = turns + G.cycle * 3.0 - left
			s.place(0, "porsche", l, G.lane_len[l] - d, v)
			s.a[0] = [0.0, 1.0, -1.4, 0.0][mood]
			s.route = PackedInt32Array([int(P.edges[q[2]]), int(P.edges[(q[2] + 1) % P.edges.size()]), int(P.edges[(q[2] + 2) % P.edges.size()])])
			if lead:
				s.place(1, "sedan", l, minf(G.lane_len[l] - d + v * gap + 8.0, G.lane_len[l] - 1.0), v)
		var ease := func() -> void:
			if mood == 3 and G.lane_len[l] - s.s_of(0) < slows and s.lane_of(0) == l:
				s.show.fill(v * slower / G.lane_speed[l])
		var tls: int = G.conn_tls[c]                             # first without the lamp: when would it get there?
		G.conn_tls[c] = -1
		set_up.call(30.0)
		var k0 := 0
		while k0 < 400 and s.lane_of(0) == l:
			ease.call()
			s.step()
			k0 += 1
		G.conn_tls[c] = tls
		var left := k0 * 0.1 + (r.randf_range(-0.3, 0.1) if r.randf() < 0.6 else r.randf_range(-0.4, 2.4) if r.randf() < 0.7 else r.randf_range(-k0 * 0.1, 3.0))      # red falls close to that moment, or anywhere on the way
		set_up.call(maxf(left, 0.3))
		var hard := 0.0
		for k in 500:
			ease.call()
			s.step()
			hard = maxf(hard, -s.a[0])
			var now: int = s.lane_of(0)
			if now != l:
				crossed += 1
				if now == G.nl + c and G.signal_of(c, s.now) == 0:
					red += 1
					if red_how.size() < 8: red_how.append([c, snappedf(v, 0.1), "wet" if wet else "dry", "lead" if lead else "alone", MOODS[mood], snappedf(left, 0.1), "to red 0.3 s before: %.2f" % G.until_red(c, s.now - 0.3)])
				break
			if s.v[0] < 0.05 and k > 5:
				stopped += 1
				break
		n += 1
		worst = maxf(worst, hard)
		if hard > 4.5:
			over += 1
			var w := "%s %s, %s" % ["wet" if wet else "dry", "behind a car" if lead else "alone", MOODS[mood]]
			why[w] = [int(why.get(w, [0, 0.0])[0]) + 1, maxf(why.get(w, [0, 0.0])[1], hard)]
	print(JSON.stringify({"traffic": A.traffic if A.traffic != "" else "default", "lamps": L.size(), "approaches": n, "crossed_on_red": red, "crossed": crossed, "stopped": stopped, "hardest_brake": snappedf(worst, 0.01), "over_4_5": over, "seconds": (Time.get_ticks_msec() - t) / 1000}))
	print("on red (turn, m/s, road, traffic, mood, seconds to red at the start, lamp 0.3 s before): ", red_how)
	print("over 4.5 m/s2 [count, most]: ", why)
	quit(1 if red > 0 else 0)
