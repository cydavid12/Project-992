extends SceneTree
## Long unattended drive at high speed with checks that do not trust the simulation's own counters.
##   godot --headless --path Runtime/app --script <repo>/Runtime/director/tests/longrun.gd -- out=<file.json> days=1 [place=miami] [seed=1] [start=2026-12-25] [data=<dir>] [every_day_only_slot=1] [traffic=next]
## Without place: the whole tour on the clock. With place: only its 144 minutes of each day, state written and read back in between.
var D
var A := {"days": "1", "seed": "1", "start": "2026-12-25", "place": "", "out": ""}
var R := {"overlaps_ego": 0, "overlaps_npc": 0, "red_ego": 0, "left_the_path": 0, "ego_hard_brake": 0, "red_npc": 0, "in_front_of_people": 0, "popped_into_view": 0, "pairs_near": 0, "pairs_level": 0, "pairs_near_level": 0, "popped_near": 0, "cam_times": 0, "cam_s_standing": 0.0, "cam_s_driving": 0.0, "close_times": 0, "close_s_standing": 0.0, "close_s_driving": 0.0, "held_off": 0, "vanished_in_view": 0, "npc_stood_4min": 0, "ego_stood_4min": 0, "max_ego_stand_s": 0.0, "bad_weather_steps": 0, "rain_without_cloud": 0, "snow_when_warm": 0, "sudden_weather": 0,
	"seconds": 0, "ticks": 0, "ego_max_lateral": 0.0, "ego_max_brake": 0.0, "ego_max_jerk": 0.0, "ego_off_lane_max": 0.0, "speeding_s": 0}
var notes := []
var mem := []
var states := {}
var ev := {}
var ids := {}
var grams := {}
var grams_n := 0
var gram_day := 0
var gram_visit := 0
var road_n := 0
var road_30 := 0
var last_road := {}
var chain := []
var visits := 0
var spawn_ok := {}
var before := {}
var pair_seen := {}
var pair_near := {}
var held_n := 0
var _dump := []
var trail := []
var pw := {}
var pj := 0.0
var saved := {}
var per := {}
var t_real := 0


func note(k: String, x) -> void:
	R[k] += 1
	if R[k] <= 150 and notes.size() < 900:
		notes.append([k, D.place, Time.get_datetime_string_from_unix_time(int(D.local)), x])


func _init() -> void:
	for a in OS.get_cmdline_user_args():
		if "=" in a:
			A[a.get_slice("=", 0)] = a.get_slice("=", 1)
	var repo: String = get_script().resource_path.get_base_dir()
	repo = ProjectSettings.globalize_path(repo).path_join("../../..").simplify_path()
	var data: String = A.get("data", repo.path_join("cache/director"))
	var W = load("res://director/world_director.gd")
	var st: String = A.out + ".state"
	DirAccess.remove_absolute(st)
	var t0 := Time.get_unix_time_from_datetime_string(A.start + "T00:00:00") * 1.0
	t_real = Time.get_ticks_msec()
	if A.has("spot"):                                        # one stretch of the drive many times: spot=<km> metres=700 trials=40, other traffic and another hour each time
		_spots(W, data, st)
	elif A.place == "":
		D = W.new()
		D.next_traffic = A.get("traffic", "") == "next"
		if not D.begin(data, st, t0 + 1.0, int(A.seed)):
			quit(1)
			return
		_fresh()
		run(int(float(A.days) * 864000.0) - 10)
	else:
		var slot: int = W.Clock.ORDER.find(A.place)
		for d in int(A.days):
			D = W.new()
			D.fixed_place = A.place
			D.next_traffic = A.get("traffic", "") == "next"
			if A.has("graph"):
				D.files = {A.place: data.path_join(A.graph + ".p9g")}
			if not D.begin(data, st, t0 + d * 86400.0 + slot * 8640.0 + 1.0, int(A.seed)):
				quit(1)
				return
			if d > 0 and D.planner.last_t.is_empty():
				note("bad_weather_steps", "state was not restored")
			_fresh()
			run(int(A.get("ticks", "86380")))
			D.save()
			_collect()
	if A.place == "":
		_collect()
	finish()
	quit()


func _spots(W, data: String, st: String) -> void:
	for n in int(A.get("trials", "40")):
		D = W.new()
		D.fixed_place = A.place
		D.next_traffic = A.get("traffic", "") == "next"
		var hour := fposmod(int(A.seed) * 7.0 + n * 5.0 + 8.0, 24.0)
		if not D.begin(data, "", Time.get_unix_time_from_datetime_string(A.start + "T00:00:00") + hour * 3600.0, int(A.seed) * 1000 + n + 1):
			quit(1)
			return
		var L: Array = JSON.parse_string(FileAccess.get_file_as_string("res://director/paths/" + A.place + ".json")).edge_from_m
		var i := 0
		while i < L.size() - 1 and (float(L[i + 1]) <= float(A.spot) * 1000.0 or D.graph.edge_len[D.path[i]] < 30.0):
			i += 1
		var d: Dictionary = D.state()
		d.edge = D.path[i]
		d.path_i = i
		d.s = 9.0
		D.resume(d)
		_fresh()
		var o0: float = D.sim.odo[0]
		var k := 0
		while k < int(A.get("ticks", "9000")) and D.sim.odo[0] - o0 < float(A.get("metres", "700")):
			run(1, k)
			k += 1
		_collect()
	st = ""


func _collect() -> void:
	for k in D.sim.stat:
		if D.sim.stat[k] is int:
			per[k] = per.get(k, 0) + D.sim.stat[k]
	for k in ["routes", "km", "stuck", "loops"]:
		per[k] = per.get(k, 0) + D.report[k]
	per["off_path"] = per.get("off_path", 0) + D.off_path
	per["handover"] = per.get("handover", []) + D.report.handover


var _sim
var _lane := -1
var _off := 0
func _fresh() -> void:
	visits += 1
	_sim = D.sim
	chain = []
	before = {}
	spawn_ok = {}
	pair_seen = {}
	pair_near = {}
	cam_yaw = 1e9
	cam_in = {}
	close_in = {}
	tail = []
	held_n = 0
	pw = {}
	_lane = -1


func run(n: int, from := 0) -> void:
	for t in range(from, from + n):
		var news0: int = D.news.size()
		var old = _sim
		D.tick()
		if D.sim != old:
			for k in old.stat:
				if old.stat[k] is int:
					per[k] = per.get(k, 0) + old.stat[k]
			_fresh()
		check(t)
		for i in range(news0, D.news.size()):
			if D.news[i].what == "event":
				ev[D.news[i].event.rarity] = ev.get(D.news[i].event.rarity, 0) + 1
				ids[D.news[i].event.id] = ids.get(D.news[i].event.id, 0) + 1
		D.news.clear()
		if t % 36000 == 0:
			mem.append([roundi(R.seconds / 3600.0), OS.get_static_memory_usage() / 1048576.0])
			if A.out != "" and t > 0:
				finish(true)


func check(t: int) -> void:
	var s = D.sim
	var g = D.graph
	R.ticks += 1
	if D.off_path != _off:
		_off = D.off_path
		if _off > 0:
			note("left_the_path", [_who(s, 0), _lane - s.g.nl, s.g.names[s.g.edge_name[s.g.edge_of(s.lane_of(0))]], s.route.slice(s.ridx, s.ridx + 3), s.lc_dir[0], s.lc_wait[0], s.lc_why, s.g.lane_len[s.lane_of(0)]])
	if s.jumped:
		before = {}
	if s.stat.get("held_off", 0) != held_n:              # the last safeguard took a step back
		held_n = s.stat.held_off
		note("held_off", [_who(s, 0), _who(s, s.held_by[0]), s.held_by, s.why[0], str(s.seen_as[0]), str(s.seen_as[s.held_by[0]])] if s.get("held_by") != null else [_who(s, 0), "blocked by", _who(s, maxi(s.blocker, 0)), s.why[0], str(s.seen_as[0])])
	if t % 2 == 0:                                         # the last seconds, for the faults: metres to the line, speed, acceleration, gap and speed ahead, line, wanted speed, seconds to red
		var k: int = s.pi[0]
		while k < s.path[0].size() - 1 and (k == s.pi[0] or s.path[0][k] < g.nl): k += 1
		trail.append([snappedf(s.start[0][k] - s.odo[0], 0.1), snappedf(s.v[0], 0.1), snappedf(s.a[0], 0.01), str(s.seen_as[0]), snappedf(g.until_red(s.path[0][k] - g.nl, s.now), 0.01) if s.path[0][k] >= g.nl else -1.0])
		if trail.size() > 40: trail.pop_front()
	# own look at red lamps: what the lamp shows as the nose passes the line
	var l: int = s.lane_of(0)
	if l != _lane:
		if l >= g.nl and g.conn_tls[l - g.nl] >= 0 and g.signal_of(l - g.nl, s.now) == 0:
			note("red_ego", [l - g.nl, s.stat.red_ego, s.v[0], s.a[0], g.until_green(l - g.nl, s.now), g.until_red(l - g.nl, s.now - 1.0), g.until_red(l - g.nl, s.now - 0.3), _who(s, 0), s.held[0].duplicate(), g.lane_len[_lane] if _lane >= 0 else 0.0, g.lane_len[l], _lane - g.nl, trail.duplicate()])
		if l < g.nl:
			_road(g.lane_edge[l])
		_lane = l
	if t % 10 == 0:                                          # first in line at a red lamp and at rest: metres from its nose to the end of its lane, which is 0.9 m before the painted line
		for i in s.CAP:
			var kl: int = s.pi[i]
			if s.on[i] == 1 and s.far[i] == 0 and s.still[i] >= 2.0 and s.still[i] < 3.0 and s.path[i][kl] < g.nl and kl + 1 < s.path[i].size() and g.conn_tls[s.path[i][kl + 1] - g.nl] >= 0 and g.signal_of(s.path[i][kl + 1] - g.nl, s.now) == 0:
				var d: float = s.start[i][kl + 1] - s.odo[i]
				if d < 6.0:
					var h: Array = rest_at.get_or_add("porsche" if i == 0 else "others", [0, 0, 0, 0, 0])      # past it, up to 0.5, 1.1, 2.5, more
					h[0 if d < -0.05 else 1 if d < 0.5 else 2 if d < 1.1 else 3 if d < 2.5 else 4] += 1
	R.ego_max_brake = maxf(R.ego_max_brake, -s.a[0])
	if s.a[0] < -4.5 and pj >= -4.5:
		var ah: Vector2 = s._ahead(l, s.s_of(0), 0)
		var who := []
		for i in range(1, s.CAP):
			if s.on[i] == 1 and s.pose(i, 1.0).origin.distance_to(s.pose(0, 1.0).origin) < 25.0:
				who.append(_who(s, i))
		note("ego_hard_brake", [_who(s, 0), ah.x, ah.y, s.why[0], s.g.signal_of(l - g.nl, s.now) if l >= g.nl else -1, s.wall0, str(s.lead0) + str(s.seen_as[0]) + " a " + str(snappedf(s.a[0], 0.01)), who.slice(0, 5)])
	if not s.jumped:
		R.ego_max_jerk = maxf(R.ego_max_jerk, absf(s.a[0] - pj) * 10.0)
	pj = s.a[0]
	if s.still[0] > R.max_ego_stand_s:
		R.max_ego_stand_s = s.still[0]
	if absf(s.still[0] - 240.0) < 0.05:
		note("ego_stood_4min", _queue(s))
	if t % 3 == 0:
		_overlap(s, t % 9 == 0)
	_camera(s, t)
	if A.has("dump") and t % int(A.get("every", "20")) == 0:      # dump=2026-12-27T16:18:30,2026-12-27T16:20:00 near=x,z: everybody within 45 m of a place, for finding causes
		if _dump.is_empty():
			for x in A.dump.split(","): _dump.append(Time.get_unix_time_from_datetime_string(x) * 1.0)
			for x in (A.near.split(",") if A.has("near") else ["0", "0"]): _dump.append(float(x))
		if not A.has("near"):                                  # without near: round the Porsche
			_dump[2] = s.ego_xy().x
			_dump[3] = s.ego_xy().y
		if D.local > _dump[1]:
			quit()
		elif D.local > _dump[0]:
			print("== ", Time.get_datetime_string_from_unix_time(int(D.local)))
			for i in s.CAP:
				if s.on[i] == 1:
					var q: Vector3 = s.pose(i, 1.0).origin
					if Vector2(q.x - _dump[2], q.z - _dump[3]).length() < 45.0:
						print(i, " ", _who(s, i).slice(0, 5), " at ", roundi(q.x), ",", roundi(q.z), " still ", roundi(s.still[i]), " ", s.why[i], " held ", s.held[i], " side ", (s.side.get(i, []) as Array).map(func(w): return [snappedf(w[0] - s.odo[i], 0.1), snappedf(w[1], 0.1), w[2]]) if s.get("side") != null else [], " wall ", snappedf(s.seen_as[i].z, 0.1) if s.seen_as[i].z < 1e8 else "-", " gap ", snappedf(s.seen_as[i].x, 0.1) if s.seen_as[i].x < 1e8 else "-", " pause ", s.pause.has(i), (" lane change " + str([s.lc_dir[0], s.lc_wait[0], s.lc_why, s.latq[0], s.get("lanes_off"), s.get("must_change"), s.path[0], s.pi[0], s.get("over"), s.get("backing"), s.a[0]])) if i == 0 else "")
	if t % 5 == 0:
		_crowd(s, g)
	if t % 10 == 0:
		R.seconds += 1
		_sky()
		if s.v[0] > g.lane_speed[l] * 1.03 + 0.3:
			R.speeding_s += 1


func _road(e: int) -> void:
	var L: float = D.graph.edge_len[e]
	road_n += 1
	if D.local - float(last_road.get([D.place, e], -1e9)) < 1800.0:
		road_30 += 1
	last_road[[D.place, e]] = D.local
	chain.append(e)
	var m := 0.0                                      # stretches of about 1 km: driven before in the same order?
	var i := chain.size() - 1
	while i >= 0 and m < 1000.0:
		m += D.graph.edge_len[chain[i]]
		i -= 1
	if m >= 1000.0:
		var h := hash([D.place, chain.slice(i + 1)])
		grams_n += 1
		if grams.has(h):
			if D.local - grams[h] < 8640.0:
				gram_visit += 1
			elif D.local - grams[h] < 100000.0:
				gram_day += 1
		grams[h] = D.local
	if chain.size() > 300:
		chain = chain.slice(200)


func _overlap(s, all: bool) -> void:
	var P := []
	for i in s.CAP:
		if s.on[i] == 1 and (all or i == 0 or s.far[i] == 0):
			P.append([i, s.pose(i, 1.0)])
	var c := {}
	for p in P:
		var o: Vector3 = p[1].origin - p[1].basis.z * s.ln[p[0]] * 0.28
		var k := Vector2i(floori(o.x / 14.0), floori(o.z / 14.0))
		if not c.has(k):
			c[k] = []
		c[k].append([p[0], p[1], o])
	for k in c:
		for dx in [0, 1]:
			for dz in ([0, 1] if dx == 0 else [-1, 0, 1]):
				var q = c.get(k + Vector2i(dx, dz))
				if q == null:
					continue
				for a in c[k]:
					for b in q:
						if a[0] == b[0] or (dx == 0 and dz == 0 and a[0] > b[0]) or absf(a[2].y - b[2].y) > (1.0 if s.storey(s.lane_of(a[0])) != s.storey(s.lane_of(b[0])) else 2.2 if a[0] == 0 or b[0] == 0 else 3.0) or a[2].distance_squared_to(b[2]) > 200.0:
							continue
						if _hit(s, a, b):
							var id := [mini(s.seed_of[a[0]], s.seed_of[b[0]]), maxi(s.seed_of[a[0]], s.seed_of[b[0]])]
							if not pair_seen.has(id):
								pair_seen[id] = 1
								var lev: bool = a[0] != 0 and b[0] != 0 and _level(s, a[0], b[0])
								note("overlaps_ego" if a[0] == 0 or b[0] == 0 else "overlaps_npc", [_who(s, a[0]), _who(s, b[0]), "level" if lev else "driving", _place_of(s, a[2]), snappedf(absf(a[2].y - b[2].y), 0.1), s.seen_as[a[0]].z, s.seen_as[b[0]].z, _side(s, a[0], b[0])])
								if lev:
									R.pairs_level += 1
							if a[0] != 0 and b[0] != 0 and not pair_near.has(id) and _in_window(s, a[2]):
								pair_near[id] = 1
								if _level(s, a[0], b[0]):
									R.pairs_near_level += 1
								else:
									note("pairs_near", [_who(s, a[0]), _who(s, b[0]), _place_of(s, a[2])])


## The chase camera's own space: a box 2.0 m long and 1.6 m wide round the camera, from the road to 2.2 m, where Runtime/app/core/chase_camera.gd puts it:
## 6.6 m behind the middle of the Porsche, turning after it with the same delay. And who is nearer behind its tail than 11 m (14 m above 1.8 m of height),
## measured along the way the Porsche itself has come, so in its own lane also round a bend.
const HIGH := ["suv_large", "offroad", "van", "delivery_van", "kei_van", "box_truck", "city_bus", "coach"]
var close_at := {}
var cam_yaw := 1e9
var cam_in := {}
var close_in := {}
var tail := []                                            # where the Porsche's middle has been, newest last
func _camera(s, t: int) -> void:
	var p: Transform3D = s.pose(0, 1.0)
	var f := -p.basis.z
	var yaw := atan2(-f.x, -f.z)
	cam_yaw = yaw if cam_yaw > 1e8 or s.jumped else lerp_angle(cam_yaw, yaw, 1.0 - exp(-0.1 * 3.2))
	var mid := p.origin + f * 1.23
	if s.jumped: tail = []
	if tail.is_empty() or tail[tail.size() - 1].distance_to(mid) > 0.5:
		tail.append(mid)
		if tail.size() > 80: tail.pop_front()
	if t % 2 != 0:
		return
	var b := Basis(Vector3.UP, cam_yaw)
	var eye: Vector3 = mid + b * Vector3(0.0, 0.0, 6.6)
	var box := [0, Transform3D(b, eye), eye]
	var stand: bool = s.v[0] < 0.3
	var any := false
	var near := false
	for i in range(1, s.CAP):
		if s.on[i] == 0: continue
		var q: Transform3D = s.pose(i, 1.0)
		var o: Vector3 = q.origin - q.basis.z * s.ln[i] * 0.28
		if o.distance_squared_to(mid) > 900.0 or absf(o.y - mid.y) > 2.2: continue
		var id: int = s.seed_of[i]
		if _boxes(box, 2.0, 1.6, [i, q, o], s.ln[i], s.wd[i]):
			any = true
			if s.now - cam_in.get(id, -1e9) > 3.0:
				note("cam_times", [_who(s, i), _who(s, 0), "standing" if stand else "driving", s.latq[0] < 1.0, s.why[i]])
			cam_in[id] = s.now
		var nose: Vector3 = o - q.basis.z * s.ln[i] * 0.5
		var d := _behind(nose, -q.basis.z, mid)
		if d >= 0.0 and d < (14.0 if s.kind[i] in HIGH else 11.0) and s.park[i] < 0.0 and s.leave[i] < 0.0:
			near = true
			var kk := "%s %s" % ["high" if s.kind[i] in HIGH else "low", "standing" if stand and s.v[i] < 0.1 else "driving"]
			var bin: Array = close_at.get_or_add(kk, [0.0, 0.0, 0.0, 0.0])      # seconds: less than 0.5 m short of it, 0.5 to 2 m, 2 to 5 m, more
			var short: float = (14.0 if s.kind[i] in HIGH else 11.0) - d
			bin[0 if short < 0.5 else 1 if short < 2.0 else 2 if short < 5.0 else 3] += 0.2
			if s.now - close_in.get(id, -1e9) > 3.0:
				note("close_times", [snappedf(d, 0.1), _who(s, i), _who(s, 0), "standing" if stand else "driving", s.why[i]])
			close_in[id] = s.now
	if any: R["cam_s_standing" if stand else "cam_s_driving"] += 0.2
	if near: R["close_s_standing" if stand else "close_s_driving"] += 0.2


## Metres from the Porsche's tail back to this nose along its own track, -1 when the nose is not on that track.
func _behind(nose: Vector3, h: Vector3, mid: Vector3) -> float:
	var s := nose.distance_to(mid) if tail.is_empty() else mid.distance_to(tail[tail.size() - 1])
	for k in range(tail.size() - 1, 0, -1):
		var a: Vector3 = tail[k]
		var u: Vector3 = tail[k - 1] - a
		var l := u.length()
		var x := (nose - a).dot(u) / l
		if x >= 0.0 and x < l:
			if absf((nose - a).cross(u).y) / l < 1.3 and h.dot(u) < 0.0:
				return maxf(s + x - 2.29, 0.0)
		s += l
		if s > 18.0: break
	return -1.0


func _boxes(a: Array, la: float, wa: float, b: Array, lb: float, wb: float) -> bool:
	var d: Vector3 = b[2] - a[2]
	for u in [a[1].basis.z, a[1].basis.x, b[1].basis.z, b[1].basis.x]:
		var ra: float = absf(a[1].basis.z.dot(u)) * la * 0.5 + absf(a[1].basis.x.dot(u)) * wa * 0.5
		var rb: float = absf(b[1].basis.z.dot(u)) * lb * 0.5 + absf(b[1].basis.x.dot(u)) * wb * 0.5
		if absf(d.dot(u)) > ra + rb:
			return false
	return true


## Inside what the chase camera can take in: 250 m ahead, 60 m behind, to every side.
func _in_window(s, q: Vector3) -> bool:
	var d: Vector2 = Vector2(q.x, q.z) - s.ego_xy()
	return d.length() < (250.0 if d.dot(s.g.dir(s.lane_of(0), s.s_of(0))) >= 0.0 else 60.0)


## Metres ahead of the Porsche, metres to the side, and where on the map.
func _place_of(s, q: Vector3) -> Array:
	var d: Vector2 = Vector2(q.x, q.z) - s.ego_xy()
	var h: Vector2 = s.g.dir(s.lane_of(0), s.s_of(0))
	return [roundi(d.dot(h)), roundi(h.cross(d)), roundi(q.x), roundi(q.y), roundi(q.z)]


## Two ways that cross without sharing a junction within 15 m of either car, one of them a bridge, tunnel or ramp: drawn above each other with too little height. A fault of the built city, not of the drivers; counted in overlaps_npc all the same.
func _level(s, a: int, b: int) -> bool:
	var A := _joints(s, a)
	var B := _joints(s, b)
	for k in A[0]:
		if B[0].has(k):
			return false
	return (A[1] | B[1]) != 0


var starts := {}
var rest_at := {}
func _joints(s, i: int) -> Array:
	var g = s.g
	if starts.is_empty():
		for c in g.conn_to.size():
			starts[g.lane_edge[g.conn_to[c]]] = g.edge_j[g.lane_edge[g.conn_from[c]]]
	var J := {}
	var f := 0
	for m in s.path[i].size():
		var from: float = s.start[i][m] - s.odo[i]
		if from > 15.0 or from + g.lane_len[s.path[i][m]] < -s.ln[i] - 15.0:
			continue
		var l: int = s.path[i][m]
		for e in ([g.lane_edge[l]] if l < g.nl else [g.lane_edge[g.conn_from[l - g.nl]], g.lane_edge[g.conn_to[l - g.nl]]]):
			f |= g.edge_flags[e] & 3
			if l < g.nl:
				J["e%d" % e] = 1
		if l >= g.nl:
			J[g.edge_j[g.lane_edge[g.conn_from[l - g.nl]]]] = 1
		else:
			if from + g.lane_len[l] < 15.0:
				J[g.edge_j[g.lane_edge[l]]] = 1
			if from > -s.ln[i] - 15.0 and starts.has(g.lane_edge[l]):
				J[starts[g.lane_edge[l]]] = 1
	return [J, f]


## Who waits for whom, from the Porsche to the head of the queue.
func _queue(s) -> Array:
	var out := []
	var x := 0
	var seen := {}
	while x >= 0 and not seen.has(x) and seen.size() < 14:
		seen[x] = 1
		var lines := []
		for m in range(s.pi[x] + 1, s.path[x].size()):
			if s.path[x][m] >= s.g.nl and lines.size() < 3:
				lines.append([s.path[x][m] - s.g.nl, snappedf(s.start[x][m] - s.odo[x], 0.1), s.g.signal_of(s.path[x][m] - s.g.nl, s.now)])
		out.append([x, _who(s, x), s.why[x], snappedf(s.still[x], 1.0), snappedf(s.wait[x], 1.0), s.held[x].duplicate(), lines, snappedf(s.g.lane_len[s.lane_of(x)], 0.1), str(s.seen_as[x])])
		var nx := -1
		var b := 1e9
		for m in range(s.pi[x], s.path[x].size()):
			var o = s.occ.get(s.path[x][m])
			if o == null:
				continue
			for w in range(0, o.size(), 3):
				var d: float = s.start[x][m] - s.odo[x] + o[w + 2]
				if o[w] != x and s.start[x][m] - s.odo[x] + o[w + 1] > 0.0 and d < b and d < 9.0:
					b = d
					nx = o[w]
		if x == 0 and s.blocker >= 0 and s.seen_as[0].z < 0.5:
			nx = s.blocker
			out.append(["the car's way is taken by", _who(s, nx)])
		if nx < 0 and "[" in s.why[x]:
			var q = JSON.parse_string(s.why[x].substr(s.why[x].find("[")))
			if s.why[x].begins_with("held") or s.why[x].begins_with("yield") or s.why[x].begins_with("queue"):
				nx = int(q[0])
			elif s.why[x].begins_with("room"):
				var o = s.occ.get(int(q[0]))
				if o != null:
					for w in range(0, o.size(), 3):
						if o[w] != x and (nx < 0 or s.v[o[w]] < 0.3):
							nx = o[w]
		if nx < 0 or seen.has(nx):
			for m in range(s.pi[x] + 1, mini(s.path[x].size(), s.pi[x] + 5)):
				var o2 = s.occ.get(s.path[x][m])
				if s.path[x][m] >= s.g.nl:
					var fh := []
					for q in range(s.g.conn_foe0[s.path[x][m] - s.g.nl], s.g.conn_foe0[s.path[x][m] - s.g.nl + 1]):
						if s.resv.has(s.g.foe[q] - s.g.nl):
							for h in s.resv[s.g.foe[q] - s.g.nl]:
								fh.append([h, s.g.foe[q] - s.g.nl, _who(s, h).slice(0, 4), snappedf(s.still[h], 1.0), s.why[h]])
					out.append(["way", s.path[x][m] - s.g.nl, "conflicts held by", fh, "green in", snappedf(s.g.until_green(s.path[x][m] - s.g.nl, s.now), 0.1), "for", snappedf(s.g.until_red(s.path[x][m] - s.g.nl, s.now), 0.1)])
				elif o2 != null:
					out.append(["way lane", s.path[x][m], snappedf(s.g.lane_len[s.path[x][m]], 0.1), str(o2)])
			for i in s.CAP:
				if s.on[i] == 1 and i != x and s.pose(i, 1.0).origin.distance_to(s.pose(x, 1.0).origin) < 9.0:
					out.append(["near", i, _who(s, i), s.why[i], s.held[i].duplicate(), snappedf(s.still[i], 1.0)])
		x = nx
	return out


func _who(s, i: int) -> Array:
	return [s.kind[i], s.lane_of(i) - s.g.nl, snappedf(s.s_of(i), 0.1), snappedf(s.v[i], 0.1), snappedf(s.latq[i], 0.01), snappedf(s.park[i], 0.1), snappedf(s.leave[i], 0.1)]


func _hit(s, a: Array, b: Array) -> bool:
	var d: Vector3 = b[2] - a[2]
	for u in [a[1].basis.z, a[1].basis.x, b[1].basis.z, b[1].basis.x]:
		var ra: float = absf(a[1].basis.z.dot(u)) * s.ln[a[0]] * 0.5 + absf(a[1].basis.x.dot(u)) * s.wd[a[0]] * 0.5
		var rb: float = absf(b[1].basis.z.dot(u)) * s.ln[b[0]] * 0.5 + absf(b[1].basis.x.dot(u)) * s.wd[b[0]] * 0.5
		if absf(d.dot(u)) > ra + rb - 0.15:
			return false
	return true


## Cars that appear or vanish where the camera looks. The lens covers +-28 degrees; the street-wall rule of the simulation is taken as given.
func _crowd(s, g) -> void:
	var at: Vector2 = s.ego_xy()
	var h: Vector2 = g.dir(s.lane_of(0), s.s_of(0))
	var town: bool = g.urban and (g.edge_flags[g.edge_of(s.lane_of(0))] & 64) > 0
	var now := {}
	for i in range(1, s.CAP):
		if s.on[i] == 0:
			continue
		var q: Vector3 = g.pos(s.lane_of(i), s.s_of(i))
		now[s.seed_of[i]] = Vector2(q.x, q.z)
		if s.still[i] > 239.75 and s.still[i] <= 240.25:
			note("npc_stood_4min", [_who(s, i), s.why[i], s.held[i].size(), snappedf(at.distance_to(Vector2(q.x, q.z)), 1.0)])
		var l: int = s.lane_of(i)
		if l >= g.nl and s.ped.has(g.lane_edge[g.conn_to[l - g.nl]] * 2):
			var z: float = s.s_of(i) - (g.lane_len[l] - 4.4)
			if z > 0.0 and z < 1.0 and s.v[i] > 0.5 and s.ped[g.lane_edge[g.conn_to[l - g.nl]] * 2].t0 < s.now - 1.0:
				note("in_front_of_people", _who(s, i))
	if not before.is_empty() and not s.jumped and D.local - _cut_t > 1.0:
		for k in now:
			if not before.has(k) and _seen(now[k], at, h, town, s.visible_range) and not _from_kerb(s, k):
				var w := _slot(s, k)
				note("popped_into_view", [_who(s, w), snappedf(at.distance_to(now[k]), 1.0), _place_of(s, s.pose(w, 1.0).origin), town, _who(s, 0)])
				if at.distance_to(now[k]) < 250.0:
					R.popped_near += 1
		for k in before:
			if not now.has(k) and _seen(before[k], at, h, town, s.visible_range) and not _parked(s, k) and not _portal(g, before[k]):
				note("vanished_in_view", [k, snappedf(at.distance_to(before[k]), 1.0)])
	if s.jumped or before.is_empty():
		_cut_t = D.local
	before = now


var _cut_t := 0.0
func _seen(q: Vector2, at: Vector2, h: Vector2, town: bool, far: float) -> bool:
	var d := q - (at - h * 7.0)
	var f := d.dot(h)
	return f > d.length() * 0.883 and d.length() < far and not (town and absf(d.cross(h)) > 48.0 and f > 50.0)


## What the simulation had agreed for the two (who goes first), for finding causes.
func _side(s, a: int, b: int) -> Array:
	if s.get("side_mem") == null:
		return []
	var m = s.side_mem.get(mini(a, b) * s.CAP + maxi(a, b))
	return [] if m == null else [m.lead == a, m.lead == b, m.swap, snappedf(m.free - s.now, 0.1), m.rel, s.still[a], s.still[b], s.side.get(a, []).size(), s.side.get(b, []).size()]


func _slot(s, k: int) -> int:
	for i in range(1, s.CAP):
		if s.on[i] == 1 and s.seed_of[i] == k:
			return i
	return 0


func _from_kerb(s, k: int) -> bool:
	for i in range(1, s.CAP):
		if s.on[i] == 1 and s.seed_of[i] == k:
			return s.leave[i] > 0.0
	return false


func _parked(s, k: int) -> bool:
	for x in s.kerb.values():
		if x[2] == k and x[0]:
			return true
	return false


func _portal(g, q: Vector2) -> bool:
	for e in g.portals_out:
		var x: Vector3 = g.pos(g.edge_lane0[e], g.edge_len[e])
		if Vector2(x.x, x.z).distance_to(q) < 30.0:
			return true
	return false


func _sky() -> void:
	var w = D.weather
	states[D.place] = states.get(D.place, {})
	var n: String = w.STATES[w.state]
	states[D.place][n] = states[D.place].get(n, 0) + 1
	if (w.rain > 0.3 or w.snowfall > 0.3) and w.cloud < 0.55:
		R.rain_without_cloud += 1
	if w.snowfall > 0.1 and w.temp > 4.0:
		R.snow_when_warm += 1
	if not pw.is_empty():
		if absf(w.cloud - pw.cloud) > 0.02 or absf(w.wet - pw.wet) > 0.02 or absf(w.rain - pw.rain) > 1.0 or absf(w.wind - pw.wind) > 0.6 or absf(log(w.visibility / pw.vis)) > 0.05:
			R.sudden_weather += 1
		if w.state != pw.state and not (w.state in w.NEXT[pw.state]):
			note("bad_weather_steps", [pw.state, w.state])
	pw = {"cloud": w.cloud, "wet": w.wet, "rain": w.rain, "wind": w.wind, "vis": w.visibility, "state": w.state}


func finish(part := false) -> void:
	var c := per.duplicate(true)
	if part:
		for k in D.report:
			if not c.has(k): c[k] = D.report[k]
	var out := {"args": A, "finished": not part, "simulated_hours": R.seconds / 3600.0, "real_minutes": (Time.get_ticks_msec() - t_real) / 60000.0, "checks": R, "simulation": c, "planner_failures": D.planner.failures, "visits": visits, "rest_at_red_m (past the line, to 0.5, to 1.1, to 2.5, more)": rest_at, "seconds_too_close": close_at,
		"routes": {"road_pieces_driven": road_n, "driven_again_within_30min": road_30, "km_stretches": grams_n, "same_km_in_same_visit": gram_visit, "same_km_as_the_day_before": gram_day, "different_km_stretches": grams.size()},
		"events": ev, "event_ids": ids, "weather_seconds": states, "memory_mb": mem, "notes": notes}
	if A.out != "":
		var f := FileAccess.open(A.out, FileAccess.WRITE)
		f.store_string(JSON.stringify(out, " "))
	if not part:
		print(JSON.stringify({"args": A, "h": out.simulated_hours, "min": out.real_minutes, "checks": R, "sim": c, "routes": out.routes, "ev": ev}))
