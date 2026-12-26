extends SceneTree
## What the chase camera really gets: other vehicles within 150 m (ahead in the picture and across), by street and hour, out of the running simulation.
##   godot --headless --path Runtime/app --script <repo>/Runtime/director/tests/density.gd -- data=<folder with miami.p9g> [streets="MacArthur Causeway,Ocean Drive"] [hours=3,9,13,17,22] [trials=4] [life=0] [scale=1] [path=-] [traffic=next]
## `appeared` = nearest place inside the lens where a car came out of nothing, `gone` = the same for vanishing; both should lie beyond 500 m.
var A := {"data": "", "streets": "MacArthur Causeway,Ocean Drive,Collins Avenue,Brickell Avenue", "hours": "3,9,13,17,22", "trials": "4", "life": "1", "scale": "1", "path": "-", "traffic": "", "day": "2026-05-12", "warm": "60", "run": "60"}

func _init() -> void:
	for a in OS.get_cmdline_user_args():
		if "=" in a: A[a.get_slice("=", 0)] = a.get_slice("=", 1)
	var W = load("res://director/world_director.gd"); var Busy = load("res://director/busy.gd"); Busy.life = A.life == "1"
	print("%-20s %5s %6s %6s %6s %6s %7s %8s %6s %7s" % ["street", "hour", "seen", "p10", "p90", "150m", "all", "appeared", "gone", "ms/tick"])
	for street: String in A.streets.split(","):
		for hour: String in A.hours.split(","):
			var seen := []; var round_ := []; var all := 0.0; var n := 0; var pop := 9999.0; var gone := 9999.0; var t0 := 0; var ticks := 0
			for k in int(A.trials):
				var D = W.new(); D.fixed_place = "miami"; D.path_dir = A.path; D.next_traffic = A.traffic == "next"; D.density_scale = float(A.scale)
				if not D.begin(A.data, "", Time.get_unix_time_from_datetime_string(A.day + "T00:00:00") + float(hour) * 3600.0, 1000 + k): quit(1); return
				var es := []; var g = D.graph
				for e in g.ne: if String(g.names[g.edge_name[e]]).contains(street) and g.edge_len[e] > 60.0: es.append(e)
				if es.is_empty(): break
				var d: Dictionary = D.state(); d.edge = es[k % es.size()]; d.s = 20.0; D.path = PackedInt32Array(); D.resume(d); t0 -= Time.get_ticks_usec(); var last := {}
				for t in (int(A.warm) + int(A.run)) * 10:
					D.tick(); ticks += 1
					var sim = D.sim; var here: String = g.names[g.edge_name[g.edge_of(sim.lane_of(0))]]; var at: Vector2 = sim.ego_xy(); var h: Vector2 = g.dir(sim.lane_of(0), sim.s_of(0)); var now := {}; var a := 0; var b := 0; var c := 0
					for i in range(1, sim.CAP):
						if sim.on[i] == 0: continue
						var q: Vector3 = g.pos(sim.lane_of(i), sim.s_of(i)); var v := Vector2(q.x, q.z) - at; var r := v.length(); var ins: bool = v.dot(h) > r * 0.88; c += 1
						if r < 150.0: b += 1; a += int(ins)
						now[sim.seed_of[i]] = r if ins else -r
					if t > int(A.warm) * 10 and here.contains(street):
						for id in now: if not last.has(id) and now[id] > 0.0: pop = minf(pop, now[id])
						for id in last: if not now.has(id) and last[id] > 0.0: gone = minf(gone, last[id])
						if t % 10 == 0: seen.append(a); round_.append(b); all += c; n += 1
					last = now
				t0 += Time.get_ticks_usec()
			if n == 0: print("%-20s %5s  not driven" % [street, hour]); continue
			seen.sort(); var s := 0.0; var s2 := 0.0
			for x in seen: s += x
			for x in round_: s2 += x
			print("%-20s %5s %6.1f %6d %6d %6.1f %7.0f %8.0f %6.0f %7.2f" % [street, hour, s / n, seen[n / 10], seen[n * 9 / 10], s2 / n, all / n, pop, gone, t0 / 1000.0 / ticks])
	quit()
