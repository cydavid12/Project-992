extends SceneTree
## A car breaks down in the junction in front of the Porsche and never moves again: the street has to come free.
##   godot --headless --path Runtime/app --script <repo>/Runtime/director/tests/knot.gd -- data=<folder> [traffic=next]      exit 1 when it stays shut
func _init() -> void:
	var a := {}
	for x in OS.get_cmdline_user_args(): a[x.get_slice("=", 0)] = x.get_slice("=", 1)
	var D = load("res://director/world_director.gd").new(); D.fixed_place = "miami"; D.next_traffic = a.get("traffic", "") == "next"
	if not D.begin(a.data, "", Time.get_unix_time_from_datetime_string("2026-05-12T11:00:00"), 5): quit(1); return
	for t in 300: D.tick()
	var s = D.sim; var at := -1; var i := 1; var m0: int = s.pi[0]
	for t in 6000:
		for m in range(s.pi[0] + 1, s.path[0].size()):
			var l: int = s.path[0][m]
			if l >= s.g.nl and s.g.lane_len[l] > 8.0 and s.start[0][m] - s.odo[0] > 30.0: at = l; break
		if at >= 0: break
		D.tick()
	i = 1
	while i < s.CAP and s.on[i] == 1: i += 1
	if at < 0 or i == s.CAP: print("no place found"); quit(1); return
	s.place(i, "sedan", at, 6.0, 0.0); var id: int = s.seed_of[i]; var worst := 0.0; var gone := -1.0
	for t in 6000:
		if s.on[i] == 1 and s.seed_of[i] == id: s.v[i] = 0.0; s.a[i] = 0.0; s.pause[i] = s.now + 1e6
		elif gone < 0.0: gone = t * 0.1
		D.tick(); worst = maxf(worst, s.still[0])
		if gone > 0.0 and s.still[0] < 1.0: break
	print("knot %s: broken-down car gone after %.0f s, the Porsche stood %.0f s, moves again: %s" % [a.get("traffic", "default"), gone, worst, s.still[0] < 1.0]); quit(0 if gone > 0.0 and s.still[0] < 1.0 else 1)
