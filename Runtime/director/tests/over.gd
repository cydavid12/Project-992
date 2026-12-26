extends SceneTree
## How the Porsche changes lanes, measured from what is drawn at 60 pictures a second, against a calm driver.
##   godot --headless --path Runtime/app -s <repo>/Runtime/director/tests/over.gd -- [n=10] [seed=5] [km=4.7,21.5,16,28] [data=<dir>]
## Calm driver: general figures for everyday lane changes (four to seven seconds; sideways 0.7 to 1.4 m/s; up to about 1 m/s2, more is felt as hasty; a sports car leans 1.5 to 2.5 degrees for 1 g), not measured for this car.
const World := preload("res://director/world_director.gd")


func _init() -> void:
	var A := {"n": "10", "seed": "5", "km": "4.7,21.5,16,28", "data": ProjectSettings.globalize_path("res://").path_join("../../cache/director").simplify_path()}
	for a in OS.get_cmdline_user_args():
		if "=" in a: A[a.get_slice("=", 0)] = a.get_slice("=", 1)
	var D := World.new()
	D.travel = false
	D.fixed_place = "miami"
	D.begin(A.data, "", float(Time.get_unix_time_from_datetime_string("2026-12-23T11:00:00")), int(A.seed))
	var out := []
	for at: String in String(A.km).split(","):
		var i := 0
		while i < D.path.size() - 1 and D._from_m[i + 1] < float(at) * 1000.0: i += 1
		var st: Dictionary = D.state()
		st.edge = D.path[i]
		st.path_i = i
		st.s = 9.0
		D.resume(st)
		D.density_scale = 0.3
		var S = D.sim
		var G = D.graph
		var now := {}
		var side := 1
		for f in 60 * 60 * 4:
			var F: Dictionary = D.frame(1.0 / 60.0, false)
			var l: int = S.lane_of(0)
			if S.latq[0] >= 1.0 and now.is_empty() and l < G.nl and S.v[0] > 5.0 and S.lc_dir[0] == 0 and not S.over.has(0) and G.lane_len[l] - S.s_of(0) > 80.0:
				var e: int = G.lane_edge[l]
				for d in [side, -side]:
					if l + d >= G.edge_lane0[e] and l + d < G.edge_lane0[e] + G.edge_lanes[e] and S.room.get(l + d, 0.0) - S.s_of(0) > 500.0:
						S.over[0] = [d, 9.0, l, true]
						side = -d
						break
			var p: Transform3D = F.car.pose
			var h: Vector2 = G.dir(l, S.s_of(0) - 3.5)
			var y := p.basis.get_euler().y
			var off := rad_to_deg(angle_difference(atan2(-h.x, -h.y), y))
			if S.latq[0] < 1.0:
				if now.is_empty(): now = {"t": 0.0, "v": S.v[0], "w": absf(S.lat0[0]), "off": 0.0, "side": 0.0, "acc": 0.0, "yaw": 0.0, "roll": 0.0, "slip": 0.0, "at": p.origin, "y": y, "vs": 0.0, "wheel": 0.0, "km": D._km() / 1000.0, "bend": 0.0, "s": [], "T": S.latT[0]}
				else:
					var d := Vector2(p.origin.x - now.at.x, p.origin.z - now.at.z)
					var fwd := Vector2(-p.basis.z.x, -p.basis.z.z).normalized()
					var vs := d.cross(h) * 60.0
					now.t += 1.0 / 60.0
					now.s.append(vs)
					now.side = maxf(now.side, absf(vs))
					now.off = maxf(now.off, absf(off))
					now.yaw = maxf(now.yaw, absf(rad_to_deg(angle_difference(now.y, y))) * 60.0)
					now.roll = maxf(now.roll, absf(rad_to_deg(F.car.roll)))
					now.wheel = maxf(now.wheel, absf(rad_to_deg(F.car.steering_wheel)))
					if d.length() > 0.02: now.slip = maxf(now.slip, absf(rad_to_deg(d.angle_to(fwd))))
					now.at = p.origin
					now.y = y
			elif not now.is_empty():
				for k in range(12, now.s.size()): now.acc = maxf(now.acc, absf(now.s[k] - now.s[k - 12]) / 0.2)
				out.append(now)
				print("km %5.2f at %2.0f km/h: %.1f m in %.1f s; sideways up to %.2f m/s, %.2f m/s2; points up to %.1f degrees over, turns %.1f degrees/s, steering wheel %.0f, leans %.2f degrees; rear axle rolls %.1f degrees off its heading" % [now.km, now.v * 3.6, now.w, now.t, now.side, now.acc, now.off, now.yaw, now.wheel, now.roll, now.slip])
				now = {}
				if out.size() >= int(A.n) * (String(A.km).split(",").find(at) + 1) / String(A.km).split(",").size(): break
	var worst := {}
	for k in ["side", "acc", "off", "yaw", "roll", "slip"]:
		var v := out.map(func(q): return q[k]); v.sort(); worst[k] = [snappedf(v[v.size() / 2], 0.01), snappedf(v[-1], 0.01)] if not v.is_empty() else []
	print("%d lane changes; half and most of them: %s" % [out.size(), worst])
	var good: bool = out.size() > 2 and worst.side[1] < 1.6 and worst.acc[0] < 1.0 and worst.slip[1] < 4.0
	print("P992 over: ", "calm" if good else "NOT calm")
	quit(0 if good else 1)
