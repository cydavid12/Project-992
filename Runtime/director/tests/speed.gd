extends SceneTree
## How fast the Porsche really drives over a whole lap (traffic, lamps, weather; no picture).
##   godot --headless --path Runtime/app -s <repo>/Runtime/director/tests/speed.gd -- [seed=1] [hour=14.4] [day=2026-12-23] [sky=0] [data=<dir>] [out=<json>]
## Prints shares of the driving time by speed, the share within 5 km/h of the median, the strongest pulls and brakings, overtaking, bursts, and per street the median and top speed. Fails on a red light, a stand over
## 100 s, less than three bursts over 100 km/h, or a drive that is one speed all the time. Speed curve: out=<json>, drawn by speed_curve.py.
const World := preload("res://director/world_director.gd")


func _init() -> void:
	var A := {"seed": "1", "hour": "14.4", "day": "2026-12-23", "sky": "0", "km": "0", "length": "0", "out": "", "data": ProjectSettings.globalize_path("res://").path_join("../../cache/director").simplify_path()}
	for a in OS.get_cmdline_user_args():
		if "=" in a: A[a.get_slice("=", 0)] = a.get_slice("=", 1)
	var D := World.new()
	D.travel = false
	D.fixed_place = "miami"
	if not D.begin(A.data, "", Time.get_unix_time_from_datetime_string(A.day + "T00:00:00") + float(A.hour) * 3600.0, int(A.seed)): print("no graph"); quit(2); return
	var W = D.weather
	W.state = int(A.sky); W.aim = W.state; W._targets(W._month(D.local)); W.cloud = W._c_aim; W.rain = W._rate if W.state in [4, 5, 6] else 0.0; W.wet = 1.0 if W.state in [4, 5, 6] else 0.0; W.visibility = W._vis_aim
	if float(A.km) > 0.0:                                      # only a piece: km=21 length=5
		var q := 0
		while q < D.path.size() - 1 and D._from_m[q + 1] < float(A.km) * 1000.0: q += 1
		var st: Dictionary = D.state(); st.edge = D.path[q]; st.s = 9.0; st.path_i = q; D.resume(st)
	var S = D.sim
	var G = D.graph
	var m := 0.0
	var curve := []
	var by := {}
	var order := []
	var was := -1
	var t := 0.0
	var longest := 0.0
	var where := 0.0
	var bursts := []
	var hard := []
	var passed := 0
	var behind := {}
	var contacts := 0
	var touching := false
	while t < 7200.0:
		D.tick()
		t += 0.1
		var i: int = D.path.find(D._edge)
		if i >= 0:
			if was > D.path.size() * 0.8 and i < D.path.size() * 0.2: break
			was = i
		var v: float = S.v[0] * 3.6
		m += S.v[0] * 0.1
		if float(A.length) > 0.0 and m > float(A.length) * 1000.0: break
		if S.still[0] > longest: longest = S.still[0]; where = D._km() / 1000.0
		if S.a[0] < -5.0 and (hard.is_empty() or t - hard[-1][0] > 5.0): hard.append([snappedf(t, 0.1), "km %.2f" % (D._km() / 1000.0), "%.0f km/h" % v, "%.1f m/s2" % S.a[0], "ahead %.0f m at %.0f km/h" % [S.lead0.x, S.lead0.y * 3.6] if S.lead0.x < 999.0 else "", "line in %.0f m" % S.wall0 if S.wall0 < 999.0 else "", "guard %s" % S.kind[S.blocker] if S.blocker > 0 else "", S.why[0]])
		if v > 100.0:
			if bursts.is_empty() or t - bursts[-1][1] > 4.0: bursts.append([t, t, v, D._km() / 1000.0])
			bursts[-1][1] = t; bursts[-1][2] = maxf(bursts[-1][2], v)
		if S.tick % 5 == 0:
			curve.append([snappedf(t, 0.1), snappedf(D._km() / 1000.0, 0.001), snappedf(v, 0.1), snappedf(S.a[0], 0.01)])
			var e: int = G.edge_of(S.lane_of(0))
			var name: String = G.names[G.edge_name[e]] if G.edge_name[e] >= 0 else ""
			if not by.has(name): by[name] = []; order.append(name)
			if v > 2.0: by[name].append(v)
		var me: Array = S._box(0, S.odo[0])
		var hit := false
		for j in range(1, S.CAP):
			if S.on[j] == 0 or S.far[j] == 1: behind.erase(j); continue
			var b: Array = S._box(j, S.odo[j])
			var d: Vector2 = b[0] - me[0]
			if d.length_squared() < 200.0 and S._meet(me, S.ln[0], S.wd[0], b, S.ln[j], S.wd[j]): hit = true
			if S.v[j] > 2.0 and b[1].dot(me[1]) > 0.9 and absf(d.cross(me[1])) < 6.0:
				var x := d.dot(me[1])
				if x > 4.0 and x < 40.0: behind[j] = true
				elif x < -4.0 and behind.has(j): passed += 1; behind.erase(j)
		if hit and not touching: contacts += 1
		touching = hit
	var L := curve.map(func(q): return q[2]).filter(func(q): return q > 2.0)
	L.sort()
	var n := float(L.size())
	var med: float = L[L.size() / 2]
	var near := L.filter(func(q): return absf(q - med) < 5.0).size() / n
	var bins := []
	for k in 16: bins.append("%d: %.1f" % [k * 10, 100.0 * L.filter(func(q): return int(q / 10.0) == k).size() / n])
	var ac := curve.map(func(q): return q[3]); ac.sort()
	print("seed %s, %s h, sky %s: %.1f min, %.0f km/h over all; moving: a tenth under %.0f, median %.0f, a tenth over %.0f, top %.0f km/h; %.0f %% of the time within 5 km/h of the median" % [A.seed, A.hour, A.sky, t / 60.0, m / t * 3.6, L[L.size() / 10], med, L[L.size() * 9 / 10], L[-1], near * 100.0])
	print("   share of the driving time by 10 km/h: ", ", ".join(bins))
	print("   pulls up to %.1f m/s2 (%.1f %% of the time over 2), brakes down to %.1f (%.1f %% under -2); %d vehicles passed; %d bursts over 100: %s" % [ac[-1], 100.0 * ac.filter(func(q): return q > 2.0).size() / ac.size(), ac[0], 100.0 * ac.filter(func(q): return q < -2.0).size() / ac.size(), passed, bursts.size(), ", ".join(bursts.map(func(q): return "km %.1f %.0f km/h %.0f s" % [q[3], q[2], q[1] - q[0]]))])
	print("   longest stand %.0f s at km %.2f, red %d, contacts %d, taken back %s, emergency brakings %d, left the drive %d" % [longest, where, S.stat.red_ego, contacts, S.stat.get("held_off", 0), S.stat.hard_ego, D.off_path])
	for q in hard: print("   brakes hard: ", q)
	for k in order:
		var q: Array = by[k]; q.sort()
		if q.size() > 20: print("   %-28s median %3.0f, top %3.0f km/h" % [k, q[q.size() / 2], q[-1]])
	var av := []
	for k in order: if D._stretch.size() > 0 and ["Biscayne Boulevard", "Alton Road", "41st Street", "Indian Creek Drive", "Collins Avenue", "Northeast 36th Street", "Northwest 36th Street"].has(k): av.append_array(by[k])
	av.sort()
	if av.size() > 20: print("   the avenues together: median %.0f, a tenth over %.0f, top %.0f km/h; others that ran a red %d, in sight %d %s" % [av[av.size() / 2], av[av.size() * 9 / 10], av[-1], S.stat.red_npc, S.stat.get("red_seen", 0), S.red_log])
	if A.out != "": var f := FileAccess.open(A.out, FileAccess.WRITE); f.store_string(JSON.stringify({"args": A, "curve": curve})); f.close()
	var bad: bool = S.stat.red_ego > 0 or contacts > 0 or longest > 100.0 or near > 0.25 or (float(A.length) == 0.0 and bursts.size() < 3 and int(A.sky) < 2)
	print("P992 speed: ", "FAULT" if bad else "good")
	quit(1 if bad else 0)
