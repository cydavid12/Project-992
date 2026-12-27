extends SceneTree
## Where the Porsche stands, for how long and why, over whole laps (no picture, traffic only): no stand may be longer than a normal red light.
##   godot --headless --path Runtime/app -s <repo>/Runtime/director/tests/stands.gd -- [seed=1] [laps=1] [hour=14.4] [day=2026-12-25] [sky=0] [km=0] [length=0] [most=100] [data=<dir>] [out=<json>]
## km and length: only a piece of the lap, begun there. Exit code 1 when a stand lasted longer than `most` seconds.
const World := preload("res://director/world_director.gd")


func _init() -> void:
	var A := {"seed": "1", "laps": "1", "hour": "14.4", "day": "2026-12-25", "sky": "", "km": "0", "length": "0", "most": "100", "out": "", "data": ProjectSettings.globalize_path("res://").path_join("../../cache/director").simplify_path()}
	for a in OS.get_cmdline_user_args():
		if "=" in a: A[a.get_slice("=", 0)] = a.get_slice("=", 1)
	var D := World.new()
	D.travel = false
	D.fixed_place = "miami"
	if not D.begin(A.data, "", Time.get_unix_time_from_datetime_string(A.day + "T00:00:00") + float(A.hour) * 3600.0, int(A.seed)): print("no graph"); quit(2); return
	if float(A.km) > 0.0:
		var i := 0
		while i < D.path.size() - 1 and D._from_m[i + 1] < float(A.km) * 1000.0: i += 1
		var st: Dictionary = D.state(); st.edge = D.path[i]; st.s = 9.0; st.path_i = i
		D.resume(st)
	if A.sky != "": D.weather.state = int(A.sky); D.weather.aim = int(A.sky); D.weather._targets(D.weather._month(D.local)); D.weather.rain = D.weather._rate; D.weather.cloud = D.weather._c_aim
	var S = D.sim
	var G = D.graph
	var all := []
	var now := {}
	var ring := D.path.size()
	var done := 0
	var was := -1
	var m := 0.0
	var t := 0.0
	var goal: float = float(A.length) * 1000.0
	while t < 5400.0 * float(A.laps):
		D.tick()
		t += 0.1
		m += S.v[0] * 0.1
		var i: int = D.path.find(D._edge)
		if i >= 0:
			if was > ring * 0.8 and i < ring * 0.2: done += 1
			was = i
		if (goal > 0.0 and m > goal) or done >= int(A.laps): break
		if S.still[0] > 1.0:
			if now.is_empty(): now = {"km": snappedf(D._km() / 1000.0, 0.01), "s": 0.0, "red": 0.0, "why": {}, "first": {}}
			now.s = S.still[0]
			var red := false
			var p: PackedInt32Array = S.path[0]
			for k in range(S.pi[0], p.size()):
				if p[k] >= G.nl and G.conn_tls[p[k] - G.nl] >= 0: red = G.signal_of(p[k] - G.nl, S.now) == G.RED; break
			if red: now.red += 0.1
			if S.tick % 50 == 0:                               # who stands at the head of the queue, and what for
				var j := 0
				for n in 12:
					var best := -1; var at := 1e9
					for q in range(1, S.CAP):
						if S.on[q] == 0 or q == j: continue
						var b: Array = S._box(q, S.odo[q]); var me: Array = S._box(j, S.odo[j]); var d: Vector2 = b[0] - me[0]
						if d.dot(me[1]) > 2.0 and d.dot(me[1]) < 12.0 and absf(d.cross(me[1])) < 1.4 and b[1].dot(me[1]) > 0.8 and d.length() < at: at = d.length(); best = q
					if best < 0 or S.v[best] > 0.6: break
					j = best
				if S.must_change and int(S.still[0]) % 40 < 1:
					var nb := []
					for q3 in range(1, S.CAP): if S.on[q3] == 1 and (S._box(q3, S.odo[q3])[0] - S._box(0, S.odo[0])[0]).length() < 30.0: nb.append("%s lane %d s %.0f v %.1f %s" % [S.kind[q3], S.lane_of(q3), S.s_of(q3), S.v[q3], S.why[q3]])
					print("   waits for its lane at km %.2f: lane %d s %.0f of %.0f, wants %d, check %d; %s" % [D._km() / 1000.0, S.lane_of(0), S.s_of(0), G.lane_len[S.lane_of(0)], S.lc_dir[0], S.lc_why, nb])
				var w := "%s: %s" % ["itself" if j == 0 else "head of the queue", "red" if S.why[j].begins_with("red") or red and j == 0 else S.why[j] if S.why[j] != "" else "?"]
				now.why[w] = now.why.get(w, 0) + 5
		elif not now.is_empty() and S.v[0] > 1.0:
			all.append(now); now = {}
	if not now.is_empty(): all.append(now)
	all.sort_custom(func(a, b): return a.s > b.s)
	var over := all.filter(func(q): return q.s > float(A.most))
	print("seed %s, %s h: %.1f km in %d min, %d stands, longest %d s, %d longer than %s s; red %d, left the drive %d, cleared %d" % [A.seed, A.hour, m / 1000.0, t / 60.0, all.size(), all[0].s if not all.is_empty() else 0, over.size(), A.most, S.stat.red_ego, D.off_path, S.stat.get("cleared", 0)])
	for q in all.slice(0, 8): print("   km %.2f %3d s, lamp red %d s, %s" % [q.km, q.s, q.red, q.why])
	if A.out != "": var f := FileAccess.open(A.out, FileAccess.WRITE); f.store_string(JSON.stringify({"args": A, "km": m / 1000.0, "minutes": t / 60.0, "stands": all})); f.close()
	quit(1 if not over.is_empty() else 0)
