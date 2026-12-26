extends SceneTree
## A bascule bridge that opens in front of the Porsche, again and again, in real traffic. Needs a road graph; where the place has no such bridge one is put on a road of its set drive.
## Fails when anything stands or drives on the leaves while they are up, when the Porsche brakes harder than for a red light, or does not go on.
##   godot --headless --path Runtime/app --script <repo>/Runtime/director/tests/bridge.gd -- [place=nocturne] [traffic=next] [runs=6] [seed=1]
const World := preload("res://director/world_director.gd")
const Bascule := preload("res://director/bascule.gd")


func _init() -> void:
	var A := {"place": "nocturne", "traffic": "", "runs": "6", "seed": "1", "data": ""}
	for a in OS.get_cmdline_user_args():
		A[a.get_slice("=", 0)] = a.get_slice("=", 1)
	var data: String = A.data if A.data != "" else ProjectSettings.globalize_path("res://").path_join("../../cache/director").simplify_path()
	var out := {"traffic": A.traffic if A.traffic != "" else "default", "opened": 0, "on_open_leaf": 0, "stopped": 0, "went_on": 0, "hardest_brake": 0.0, "nearest_to_line": 1e9, "over_line": 0, "others_waited": 0, "seconds": []}
	for run in int(A.runs):
		var w = World.new()
		w.fixed_place = A.place
		w.next_traffic = A.traffic == "next"
		if not w.begin(data, "", 1.7665e9 + 43200.0 + run * 977.0, int(A.seed) + run):
			print("no road graph or no set drive for ", A.place, " ", w.refused); quit(2); return
		var g = w.graph
		var b = w.bascule
		for k in 300:                                          # traffic has filled up
			w.tick()
		if b == null:                                         # a make-believe bridge in the middle of a long road ahead
			var d: float = -w.sim.s_of(0)
			var here := []
			for i in range(w.sim.ridx, w.sim.route.size()):
				var e: int = w.sim.route[i]
				if d > 420.0 + 60.0 * run and g.edge_len[e] > 150.0:
					var l: int = g.edge_lane0[e]
					var p: Vector3 = g.pos(l, g.lane_len[l] * 0.55)
					var t: Vector2 = g.dir(l, g.lane_len[l] * 0.55)
					here = [{"name": "test", "centre": [p.x, p.z], "axis": [t.x, t.y], "leaf": 19.0, "half": 21.0, "deck": p.y, "pivots": [], "stop": 34.0}]
					break
				d += g.edge_len[e]
			if here.is_empty():
				print("no long road ahead in run ", run); continue
			var f := "user://bridge_test.json"
			var h := FileAccess.open(f, FileAccess.WRITE); h.store_string(JSON.stringify({A.place: here})); h.close()
			b = Bascule.new(g, w.seeds.of("bascule"), A.place, f)
			w.bascule = b
			w.sim.bascule = b
		if b.list.is_empty():
			print("no lane meets the bridge"); quit(1); return
		b.chance = 1.0
		var q: Dictionary = b.list[0]
		var was := -1; var began := 0; var line_gap := 1e9; var stood := false; var on_way := false; var others := {}
		for k in 12000:
			w.tick()
			var s = w.sim
			if q.state != Bascule.IDLE and was <= 0:
				out.opened += 1; began = k
			if q.state != Bascule.IDLE:
				out.hardest_brake = maxf(out.hardest_brake, -s.a[0])
				var x: Array = b.line.get(s.lane_of(0), [])
				if not x.is_empty() and s.v[0] < 0.05:
					stood = true
					line_gap = minf(line_gap, x[1] - s.s_of(0))
				for i in range(1, s.CAP):
					if s.on[i] == 1 and s.v[i] < 0.05 and b.line.has(s.lane_of(i)):
						others[i] = true
			if q.state >= Bascule.RISE and q.state <= Bascule.SINK and not b._empty(q, s):
				out.on_open_leaf += 1
			if was > 0 and q.state == Bascule.IDLE:
				out.seconds.append((k - began) / 10)
			was = q.state
			var on: Array = b.line.get(s.lane_of(0), [])
			if began > 0 and q.state == Bascule.IDLE and k > began + 600 and (on.is_empty() or s.s_of(0) - on[1] > 40.0):      # over the bridge
				on_way = true
				break
		out.stopped += int(stood)
		out.went_on += int(on_way)
		out.others_waited += others.size()
		if stood:
			out.nearest_to_line = minf(out.nearest_to_line, line_gap)
			out.over_line += int(line_gap < 0.0)
	print(JSON.stringify(out))
	quit(0 if out.opened > 0 and out.on_open_leaf == 0 and out.over_line == 0 and out.stopped == out.opened and out.went_on == out.opened and out.hardest_brake < 4.5 else 1)
