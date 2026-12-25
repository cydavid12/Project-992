extends SceneTree
## One lap of a set drive: how fast on each stretch, and is it safe?   godot --headless --path Runtime/app --script <repo>/Runtime/director/tests/laps.gd -- out=<file.json> place=miami seed=1 [hour=14.4] [data=<dir>]
const World := preload("res://director/world_director.gd")


func _init() -> void:
	var A := {"place": "miami", "seed": "1", "hour": "14.4", "out": "lap.json", "day": "2026-12-25", "data": ProjectSettings.globalize_path("res://").path_join("../../cache/director").simplify_path()}
	for a in OS.get_cmdline_user_args():
		if "=" in a: A[a.get_slice("=", 0)] = a.get_slice("=", 1)
	var D := World.new()
	D.travel = false
	D.fixed_place = A.place
	D.next_traffic = A.get("traffic", "") == "next"
	D.begin(A.data, "", Time.get_unix_time_from_datetime_string(A.day + "T00:00:00") + float(A.hour) * 3600.0, int(A.seed))
	var S = D.sim
	var by := {}
	var R := {"contacts": 0, "red": 0, "stands_4min": 0, "off_drive_s": 0.0, "seconds": 0.0, "km": 0.0, "max_brake": 0.0, "max_pull": 0.0, "max_jerk": 0.0, "lane_changes": 0, "of_them_overtaking": 0, "longest_stand_s": 0.0}
	var touching := false
	var moving_over := false
	var stood := false
	var last := -1
	var where := 0
	var lap := 0
	var notes := []
	var speeds := []
	while lap < 1 and R.seconds < 10800.0 and S.still[0] < 400.0:
		D.tick()
		R.seconds += 0.1
		var e: int = D._edge
		var v: float = S.v[0]
		R.km += v * 0.0001
		if e != last:
			if last >= 0 and D.path.has(e):
				var i: int = D.path.find(e)
				if where > D.path.size() * 0.8 and i < D.path.size() * 0.2 and R.km > 5.0:
					lap += 1
				where = i
			last = e
		if e >= 0 and not D.on_drive(e): R.off_drive_s += 0.1
		var key: String = D.graph.names[D.graph.edge_name[e]] + " (" + D.stretch_style() + ")" if e >= 0 else ""
		if not by.has(key): by[key] = {"s": 0.0, "m": 0.0, "max": 0.0, "pull": 0.0, "stand": 0.0}
		var b: Dictionary = by[key]
		b.s += 0.1
		b.m += v * 0.1
		b.max = maxf(b.max, v)
		b.pull = maxf(b.pull, S.a[0])
		if v < 0.3: b.stand += 0.1
		if fmod(R.seconds, 5.0) < 0.1: speeds.append(snappedf(v * 3.6, 1.0))
		R.max_pull = maxf(R.max_pull, S.a[0])
		if S.a[0] < R.max_brake:
			R.max_brake = S.a[0]
			if S.a[0] < -4.5: notes.append(["brake", snappedf(S.a[0], 0.1), snappedf(v, 0.1), key, str(S.lead0), str(S.seen_as[0]), S.wall0, S.why[0], S._who_is(S.blocker) if S.has_method("_who_is") else S.blocker, S.kind[S.blocker] if S.blocker > 0 else "", snappedf(S.v[maxi(S.blocker, 0)], 0.1), S.latq[0]])
		R.max_jerk = maxf(R.max_jerk, absf(S.a[0] - S.a0[0]) * 10.0) if v > 0.5 else R.max_jerk
		R.longest_stand_s = maxf(R.longest_stand_s, S.still[0])
		if S.still[0] > 240.0 and not stood:
			R.stands_4min += 1
			var near := []
			for j in S.CAP:
				if S.on[j] == 1 and Vector2(S._box(j, S.odo[j])[0]).distance_to(S._box(0, S.odo[0])[0]) < 32.0: near.append([j, S.kind[j], S.lane_of(j) - D.graph.nl, snappedf(S.s_of(j), 0.1), snappedf(S.v[j], 0.1), S.why[j], str(S.seen_as[j]), snappedf(S.still[j], 1.0), S.lc_dir[j], S.path[j].size() - S.pi[j]])
			notes.append(["stand", key, "lane", S.lane_of(0), S.s_of(0), D.graph.lane_len[S.lane_of(0)], "why", S.why[0], str(S.seen_as[0]), S.wall0, "lc", S.lc_dir[0], S.lc_wait[0], S.lc_why, S.must_change, "room", S.room.get(S.lane_of(0), -1.0), "blocker", S.blocker, "path", S.path[0].slice(S.pi[0]), near])
		stood = S.still[0] > 240.0
		if S.lc_old[0] >= 0 and not moving_over:
			R.lane_changes += 1
			if not S.must_change: R.of_them_overtaking += 1
		moving_over = S.lc_old[0] >= 0
		var me: Array = S._box(0, S.odo[0])
		var hit := false
		for j in range(1, S.CAP):
			if S.on[j] == 1:
				var o: Array = S._box(j, S.odo[j])
				if o[0].distance_squared_to(me[0]) < 200.0 and S._meet(me, S.ln[0], S.wd[0], o, S.ln[j], S.wd[j]): hit = true
		if hit and not touching:
			R.contacts += 1
			var who := []
			for j in range(1, S.CAP):
				if S.on[j] == 1 and S._meet(me, S.ln[0], S.wd[0], S._box(j, S.odo[j]), S.ln[j], S.wd[j]): who.append([S.kind[j], S.lane_of(j) - D.graph.nl, snappedf(S.s_of(j), 0.1), snappedf(S.v[j], 0.1), str(S.seen_as[j]), S.lat0[j], S.latq[j], S.lc_old[j], S.pause.has(j), S.blocker == j])
			notes.push_front(["contact", key, "v", snappedf(v, 0.1), "lane", S.lane_of(0) - D.graph.nl, "s", snappedf(S.s_of(0), 0.1), "lc", S.lc_old[0], S.latq[0], str(S.seen_as[0]), who])
		touching = hit
	R.red = S.stat.red_ego
	var out := {"args": A, "lap_done": lap == 1, "result": R, "stretches": by, "notes": notes.slice(0, 20), "speed_every_5s_kmh": speeds}
	var f := FileAccess.open(A.out, FileAccess.WRITE)
	f.store_string(JSON.stringify(out))
	f.close()
	quit()
