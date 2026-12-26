extends SceneTree
## What one simulation step costs on a street, and which part of it: median, 95th percentile and worst of single steps, so that a spike cannot hide in a mean.
##   godot --headless --path Runtime/app --script <repo>/Runtime/director/tests/step_cost.gd -- data=<folder with miami.p9g> [street=MacArthur Causeway] [hour=13] [warm=40] [run=60] [life=1] [traffic=next]
var A := {"data": "", "street": "MacArthur Causeway", "hour": "13", "warm": "40", "run": "60", "life": "1", "traffic": "", "seed": "1000"}

func _init() -> void:
	for a in OS.get_cmdline_user_args():
		if "=" in a: A[a.get_slice("=", 0)] = a.get_slice("=", 1)
	load("res://director/busy.gd").life = A.life == "1"
	var D = load("res://director/world_director.gd").new(); D.fixed_place = "miami"; D.path_dir = "-"; D.next_traffic = A.traffic == "next"
	if not D.begin(A.data, "", Time.get_unix_time_from_datetime_string("2026-05-12T00:00:00") + float(A.hour) * 3600.0, int(A.seed)): quit(1); return
	var g = D.graph; var es := []
	for e in g.ne: if String(g.names[g.edge_name[e]]).contains(A.street) and g.edge_len[e] > 60.0: es.append(e)
	var d: Dictionary = D.state(); d.edge = es[0]; d.s = 20.0; D.path = PackedInt32Array(); D.resume(d)
	for t in int(A.warm) * 10: D.tick()
	var T := []; var p0: PackedInt64Array = D.sim.perf.duplicate(); var cars := 0; var near := 0; var by := [[], [], [], [], [], [], [], [], [], []]
	for t in int(A.run) * 10:
		var t0 := Time.get_ticks_usec(); D.tick(); var us := Time.get_ticks_usec() - t0; T.append(us); by[D.sim.tick % 10].append(us)
		for i in range(1, D.sim.CAP): if D.sim.on[i] == 1: cars += 1; near += int(D.sim.far[i] == 0)
	T.sort(); var n := T.size(); var laps := []
	for k in p0.size(): laps.append(snappedf((D.sim.perf[k] - p0[k]) / 1000.0 / n, 0.01))
	var ten := by.map(func(x): x.sort(); return snappedf(x[x.size() / 2] / 1000.0, 0.1))
	print("%s %s h life %s %s: cars %.0f (near %.0f) | ms a step: median %.2f  p95 %.2f  worst %.1f | mean of parts [table, people, drive, move, populate] %s | median by step of ten %s" % [A.street, A.hour, A.life, A.traffic, cars / float(n), near / float(n), T[n / 2] / 1000.0, T[n * 95 / 100] / 1000.0, T[-1] / 1000.0, laps, ten])
	quit()
