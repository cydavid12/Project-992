extends SceneTree
## No two laps alike.   godot --headless --path Runtime/app -s <repo>/Runtime/director/tests/vary.gd -- [laps=200] [full=0] [part=all|logic|year|row|full]
## logic: memory, sleep, clock, slow Mac, weather over years. year: `laps` laps spread over one year, asleep between them. row: 40 laps one after the other.
## In those the car runs along the drive without other vehicles (Runner below), all else is the real director. full: `full` laps with the real traffic simulation.
## The road is tests/ring.gd: the real line of the drive, but no side streets. How traffic behaves is not tested here.
const World := preload("res://director/world_director.gd")
const Weather := preload("res://director/weather.gd")
const Plan := preload("res://director/lap_plan.gd")
const Clock := preload("res://director/sky_clock.gd")
var A := {"laps": "200", "full": "0", "part": "all", "seed": "31"}
var dir := OS.get_user_data_dir().path_join("ringtest-%d" % OS.get_process_id())
var n := 0
var bad := 0


## Stands in for traffic_sim.gd: only the Porsche, on the planned road, at the speed the director asks for.
class Runner extends "res://director/traffic_sim.gd":
	func step() -> void:
		now += DT
		tick += 1
		_extend(0, 60.0)
		var l := lane_of(0)
		var e := g.edge_of(l)
		var want := minf(minf(g.lane_speed[l] * show_speed(e) * pace, 36.0), g.comfort(l, s_of(0)))
		a[0] = clampf((want - v[0]) * 0.8, -3.0, lerpf(2.0, 5.0, push))
		v0[0] = v[0]
		odo0[0] = odo[0]
		v[0] = maxf(v[0] + a[0] * DT, 0.0)
		odo[0] += v[0] * DT
		var k := pi[0]
		while k + 1 < path[0].size() and odo[0] >= start[0][k + 1]:
			k += 1
		pi[0] = k
		if k > 40:
			path[0] = path[0].slice(k - 4)
			start[0] = start[0].slice(k - 4)
			pi[0] = 4
		if tick % 10 == 0:
			var at := g.edge_of(lane_of(0))
			while ridx < route.size() - 1 and route[ridx] != at:
				ridx += 1


func ok(c: bool, what: String) -> void:
	n += 1
	if not c:
		bad += 1
		print("FAIL ", what)


func _init() -> void:
	for a in OS.get_cmdline_user_args():
		if "=" in a: A[a.get_slice("=", 0)] = a.get_slice("=", 1)
	var here: String = (get_script() as Script).resource_path.get_base_dir()
	load(here.path_join("ring.gd")).make(here.path_join("../paths").simplify_path(), dir)
	var part: String = A.part
	if part in ["all", "logic"]:
		_plans(); _memory(); _sleep(); _slow(); _summer(); _weather()
	elif part.begins_with("_"): call(part)
	if part in ["all", "year"]: _year(int(A.laps))
	if part in ["all", "row"]: _row(40)
	if part == "full" or int(A.full) > 0: _full(maxi(int(A.full), 1))
	for f in DirAccess.get_files_at(dir): DirAccess.remove_absolute(dir.path_join(f))
	DirAccess.remove_absolute(dir)
	print("vary tests: %d checks, %d failed" % [n, bad])
	quit(1 if bad else 0)


func _t(s: String) -> float: return float(Time.get_unix_time_from_datetime_string(s))


func _world(at: float, seed_: int, state := "", runner := true) -> World:
	var D := World.new()
	D.travel = false
	D.fixed_place = "miami"
	D.alone = true
	D.solid_world = false
	D.next_traffic = A.get("traffic", "") == "next" and not runner
	ok(D.begin(dir, state, at, seed_), "the ring is accepted " + D.refused)
	if runner: _runner(D)
	else: D.density_scale = 0.35                                # one ring instead of a city: the usual number would stand nose to tail
	return D


## The same car at the same place, without the others.
func _runner(D: World) -> void:
	var s := Runner.new(D.graph, D.seeds.of("traffic"), D.seeds.of("people"))
	for k in ["now", "strict", "plan", "bays", "show", "room", "brisk", "route", "ridx", "mu", "pace", "hour", "target", "ped_rate"]: s.set(k, D.sim.get(k))
	s.place(0, "porsche", D.sim.lane_of(0), D.sim.s_of(0), D.sim.v[0])
	D.sim = s
	D.car = World.Porsche.new(s)


func _plans() -> void:
	var r := RandomNumberGenerator.new(); r.seed = 3
	var p := Plan.new(r)
	var least := 9.0
	for i in 400:
		p.next()
		for k in p.past.size() - 1: least = minf(least, Plan.apart(p.plan, p.past[k]))
	ok(least > 0.3, "a lap differs from each of the ten before it (least %.2f)" % least)
	var was: float = p.now("pace"); p.next(); p.step(1.0)
	ok(absf(p.now("pace") - was) < 0.0021, "a new plan comes slowly")
	var q := Plan.new(r); q.restore(JSON.parse_string(JSON.stringify(p.save())))
	ok(is_equal_approx(q.stretch(4), p.stretch(4)) and is_equal_approx(q.likes("dolphins"), p.likes("dolphins")), "the plan survives saving")


func _look(D: World) -> Dictionary:
	var w: Dictionary = D.weather.out()
	return {"edge": D.path.find(D.graph.edge_of(D.sim.lane_of(0))), "s": D.sim.s_of(0), "lap": D.lap, "state": w.state, "cloud": w.cloud, "wet": w.wet, "rain": w.rain, "visibility": w.visibility, "wind_from": w.wind_from, "temperature": w.temperature, "pace": D.story.now("pace"), "taste": int(D.story.plan.taste)}


func _same(a: Dictionary, b: Dictionary, what: String) -> void:
	ok(a.edge == b.edge and absf(a.s - b.s) < 12.0, what + ": the car is where it was (%s %.0f, %s %.0f)" % [a.edge, a.s, b.edge, b.s])
	ok(a.lap == b.lap and a.taste == b.taste and is_equal_approx(a.pace, b.pace), what + ": the same lap goes on")
	ok(a.state == b.state and absf(a.cloud - b.cloud) < 0.02 and absf(a.wet - b.wet) < 0.02 and absf(a.temperature - b.temperature) < 0.2 and absf(wrapf(a.wind_from - b.wind_from, -180.0, 180.0)) < 3.0 and absf(a.rain - b.rain) < 0.2, what + ": the same sky %s %s" % [a, b])


## Closed and opened again, by its own file and by the app's way (setup first, then load_state from the settings file).
func _memory() -> void:
	var file := dir.path_join("state.json")
	var D := _world(_t("2026-08-10T15:00:00"), 11, file)
	for i in 30000: D.tick()
	var a := _look(D)
	ok(D.lap >= 1, "the first lap was driven (%d)" % D.lap)
	D.save()
	var E := _world(D.local + 1.0, 999, file)
	_same(a, _look(E), "restart from its file")
	var c := ConfigFile.new(); c.set_value("drive", "state", {"miami": D.state()}); c.save(dir.path_join("s.cfg"))
	c = ConfigFile.new(); c.load(dir.path_join("s.cfg"))
	var F: Node = load("res://director/director.gd").new()
	DirAccess.copy_absolute(dir.path_join("miami.p9g"), dir.path_join("director.p9g")); DirAccess.copy_absolute(dir.path_join("miami.ambient.json"), dir.path_join("director.ambient.json"))
	ok(F.setup({"slug": "miami", "world_dir": dir, "civil_unix": D.local + 1.0, "seed": 0, "alone": true}), "setup " + F.failed)
	F.load_state(c.get_value("drive", "state").miami)
	_same(a, _look(F.core), "restart in the app")
	ok(F.core.places.miami.planner.roads.size() >= 1, "roads driven are remembered")
	var next := _world(D.local + 1.0, 999, file); next.seeds.of("weather"); ok(next.seeds.seed0 == 11, "the installation keeps its own chance")
	F.free()
	var one := _world(_t("2026-08-10T15:00:00"), 0); var two := _world(_t("2026-08-10T15:00:00"), 0)
	ok(one.seeds.seed0 != two.seeds.seed0, "a fresh installation begins with its own chance")
	var g := FileAccess.open(file, FileAccess.WRITE); g.store_string("{\"schema\": \"p992.dir"); g.close()
	ok(_world(D.local, 5, file).refused == "", "half a state file starts afresh")
	var old: Dictionary = D.state(); old.places.miami.weather = {"t": D.local, "state": 1, "wet": 0.0, "snow_road": 0.0, "snow_land": 0.0, "anomaly": 0.0}; old.places.miami.erase("story")
	D.resume(old); ok(D.weather.cloud >= 0.0, "a state file of the older version is read")


func _sleep() -> void:
	var D := _world(_t("2026-07-20T22:00:00"), 21)
	for i in 9000: D.tick()
	var a := _look(D); var t := D.local
	D.follow(t, 0.033); D.follow(t + 8.0 * 3600.0, 0.033)
	var b := _look(D)
	ok(a.edge == b.edge and absf(a.s - b.s) < 12.0 and a.lap == b.lap, "eight hours asleep: on where it was")
	ok(a.taste != b.taste and absf(D.local - t - 28800.0) < 0.1 and absf(D.sky.hour - fposmod(t + 28800.0, 86400.0) / 3600.0) < 0.01, "awake at the hour of the clock")
	ok(D.events.active.is_empty() and D.events.next_t > D.local, "nothing is made up for that fell into the sleep")
	_runner(D)
	var changed := 0; var cold := 0
	for k in 60:                                                # one night in each of many summers: the weather went on
		var W := _world(_t("2026-07-20T22:00:00") + k * 86400.0, 100 + k); var s0: String = W.weather.out().state
		W.follow(W.local, 0.0); W.follow(W.local + 8.0 * 3600.0, 0.033)
		changed += 1 if W.weather.out().state != s0 else 0; cold += 1 if W.weather.bad_steps > 0 else 0
	ok(changed > 20 and changed < 57, "over night the weather moved on or not (%d of 60)" % changed); ok(cold == 0, "no impossible step of weather")
	var sky := _look(D); t = D.local
	D.follow(t, 0.0); D.follow(t - 3600.0, 0.033)
	var c := _look(D)
	ok(absf(D.local - t + 3600.0) < 0.2, "the clock set back an hour"); ok(c.state == sky.state and absf(c.cloud - sky.cloud) < 0.02 and c.edge == sky.edge, "and the sky and the car do not jump")
	_runner(D); t = D.local; var where := _look(D)
	D.follow(t, 0.0); D.follow(t + 600.0, 0.033); c = _look(D); ok(absf(D.local - t - 600.0) < 0.1 and c.edge == where.edge and c.lap == where.lap and c.taste == where.taste, "a nap of ten minutes: same place, same lap")
	D.follow(t, 0.0); D.follow(t + 600.0, 0.033); ok(absf(D.local - t - 600.0) < 0.1 and D.sim.on.count(1) <= target, "a nap of ten minutes (%.2f, %d cars, %d)" % [D.local - t, D.sim.on.count(1), target])


## A Mac that draws 7 pictures a second while the app hands over at most 0.1 s: once every few seconds the road was wiped clean. Never again.
func _slow() -> void:
	var D := _world(_t("2026-07-20T17:00:00"), 22)
	var t := D.local; var cuts := 0; var steps := 0; var worst := 0.0
	D.follow(t, 0.0); D.news = []
	for i in 7 * 900:
		t += 1.0 / 7.0; D.follow(t, 0.1)
		D._acc = 0.1; D._acc -= 0.1; D.tick(); steps += 1
		cuts += D.news.filter(func(x): return x.what == "wake").size(); D.news = []
		worst = maxf(worst, absf(t - D.local))
	ok(cuts == 0, "a slow Mac: the road is never cleared (%d times in 15 minutes)" % cuts)
	ok(worst < 181.0, "its sky stays near the clock (%.0f s)" % worst)
	var before: float = D.sim.now; D.tick(); ok(absf(D.sim.now - before - 0.1) < 1e-6, "lamps and cars run in their own time")
	t = D.local
	for i in 30 * 600:                                          # 30 a second with a hitch of 0.4 s now and then
		var real := 0.4 if i % 300 == 0 else 1.0 / 30.0
		t += real; D.follow(t, minf(real, 0.1)); D._acc += minf(real, 0.1)
		while D._acc >= 0.1: D._acc -= 0.1; D.tick()
	ok(absf(t - D.local) < 4.0, "small losses are caught up (%.2f s left)" % (t - D.local))


func _summer() -> void:
	ok(Clock.summer_time("us", _t("2026-07-01T12:00:00")) and not Clock.summer_time("us", _t("2026-12-25T12:00:00")), "summer time")
	var set_ := func(day: String) -> float:
		var h := 12.0
		while rad_to_deg(Clock.sun("miami", _t(day + "T00:00:00") + h * 3600.0).elevation) > -0.83: h += 1.0 / 60.0
		return h
	ok(absf(set_.call("2026-06-21") - 20.25) < 0.06, "midsummer sunset 20:15 (%.2f)" % set_.call("2026-06-21")); ok(absf(set_.call("2026-12-25") - 17.6) < 0.06, "Christmas sunset 17:36 (%.2f)" % set_.call("2026-12-25"))


## Twelve years minute by minute: the months keep the shares of the records, the afternoon has the storms, nothing jumps.
func _weather() -> void:
	var r := RandomNumberGenerator.new(); r.seed = 7
	var w: RefCounted = Weather.new(r); var t := _t("2026-01-01T00:00:00"); w.arrive("miami", t)
	var got := []; var want := PackedFloat64Array(); want.resize(9); var sum := PackedFloat64Array(); sum.resize(9)
	for k in 12: got.append(PackedInt32Array([0, 0, 0, 0, 0, 0, 0, 0, 0, 0]))
	var hour := []; for k in 24: hour.append(PackedInt32Array([0, 0, 0, 0]))
	var years := 12; var jump := {"cloud": 0.0, "wet": 0.0, "wind": 0.0, "temp": 0.0, "wind_from": 0.0, "rain": 0.0}; var mm := 0.0
	var month := 0
	for i in years * 365 * 1440:
		t += 60.0
		if i % 1440 == 0: month = int(Time.get_date_dict_from_unix_time(int(t)).month) - 1
		if i % 7 == 0:
			var was := [w.cloud, w.wet, w.wind, w.temp, w.wind_from, w.rain]; w.step(60.0, t); var k := 0
			for q in jump: jump[q] = maxf(jump[q], absf(wrapf(w.get(q) - was[k], -180.0, 180.0))); k += 1
		else: w.step(60.0, t)
		got[month][w.state] += 1; got[month][9] += 1; mm += w.rain / 60.0 / years
		if month >= 5 and month <= 8:
			var h := int(fposmod(t, 86400.0) / 3600.0); hour[h][0] += 1
			if w.state in [4, 5, 6]: hour[h][1] += 1
			if w.state == 6: hour[h][2] += 1
		if w.state == 3: hour[int(fposmod(t, 86400.0) / 3600.0)][3] += 1
	print("month  got/records: ", " ".join(Weather.STATES.slice(0, 7)))
	for m in 12:
		var line := "%5d" % (m + 1); var share: Array = w.climate.miami.months[m].share
		for k in 7:
			line += "  %.3f/%.3f" % [float(got[m][k]) / got[m][9], share[k]]; want[k] += share[k] / 12.0; sum[k] += float(got[m][k]) / got[m][9] / 12.0
			ok(absf(float(got[m][k]) / got[m][9] - share[k]) < 0.05, "month %d %s %.3f, records %.3f" % [m + 1, Weather.STATES[k], float(got[m][k]) / got[m][9], share[k]])
		print(line)
	for k in 7: ok(absf(sum[k] - want[k]) < maxf(0.012, want[k] * 0.05) and sum[k] > want[k] * 0.6 and sum[k] < want[k] * 1.5, "year %s %.4f, records %.4f" % [Weather.STATES[k], sum[k], want[k]])
	var part := func(a: int, b: int, q: int) -> float:
		var x := 0.0
		for h in range(a, b): x += float(hour[h][q])
		return x / (b - a)
	print("summer rain, share of time: 3-7 h %.3f, 14-18 h %.3f; storms %.4f, %.4f; mist 4-8 h against 12-18 h %.1f; %d mm a year; largest change in a minute %s" % [part.call(3, 7, 1) / hour[4][0], part.call(14, 18, 1) / hour[4][0], part.call(3, 7, 2) / hour[4][0], part.call(14, 18, 2) / hour[4][0], part.call(4, 8, 3) / maxf(part.call(12, 18, 3), 1.0), mm, jump])
	ok(part.call(14, 18, 1) > 1.4 * part.call(3, 7, 1) and part.call(14, 18, 2) > 2.0 * part.call(3, 7, 2), "summer rain and storms belong to the afternoon")
	ok(part.call(4, 8, 3) > 4.0 * part.call(12, 18, 3), "mist belongs to the morning")
	ok(w.bad_steps == 0 and w.get("state") < 7, "only steps that can happen, no snow in Miami")
	ok(jump.cloud < 0.13 and jump.wet < 0.7 and jump.wind < 2.5 and jump.temp < 0.5 and jump.wind_from < 6.0 and jump.rain < 14.0, "nothing jumps %s" % jump)


## One lap from seam to seam: what it was like.
func _lap(D: World, story := {}) -> Dictionary:
	var first := D.lap; var t0 := D.local; var ticks := 0; var speed := PackedFloat64Array(); var secs := PackedFloat64Array(); speed.resize(36); secs.resize(36)
	var L := {"t": t0, "hour": D.sky.hour, "sky": {}, "events": [], "target": 0.0, "people": 0.0, "lanes": [0, 0], "seam": 0.0, "minutes": 0.0, "big": 0, "sun": 0.0, "wet": 0.0, "wind": 0.0, "temp": 0.0, "cloud": 0.0, "dt": 0.0, "dcloud": 0.0}
	var last := D.path.find(D._edge); var was: Vector3 = D.sim.pose(0, 1.0).origin; var target: int = D.sim.target; var cloud: float = D.weather.cloud; var k := 0
	while ticks < 80000:
		D.tick(); ticks += 1
		var here: int = D._edge if D._edge >= 0 else 0
		var no: int = D._stretch_no[here] if not D._stretch_no.is_empty() else 0
		speed[no] += D.sim.v[0]; secs[no] += 1.0
		if ticks % 10 == 0:
			k += 1; var st: String = Weather.STATES[D.weather.state]; L.sky[st] = L.sky.get(st, 0) + 1
			L.target += D.sim.target; L.people += D.sim.ped_rate; L.wet += D.weather.wet; L.wind += D.weather.wind; L.temp += D.weather.temp; L.cloud += D.weather.cloud; L.sun += rad_to_deg(D.sky.sun.elevation)
			L.dt = maxf(L.dt, absf(D.sim.target - target)); target = D.sim.target; L.dcloud = maxf(L.dcloud, absf(D.weather.cloud - cloud)); cloud = D.weather.cloud
			var l: int = D.sim.lane_of(0)
			if l < D.graph.nl and D.graph.edge_lanes[D.graph.lane_edge[l]] > 1: L.lanes[0] += D.graph.lane_idx[l] - D.graph.edge_lanes[D.graph.lane_edge[l]] / 2; L.lanes[1] += 1
			for x in D.news:
				if x.what == "event": L.events.append(x.event.id); L.big += 1 if x.event.big else 0
			D.news = []
		if here != last:
			if last == D.path.size() - 1 and here == 0:
				break
			last = here
		var at: Vector3 = D.sim.pose(0, 1.0).origin
		if here == 0 or here == D.path.size() - 1: L.seam = maxf(L.seam, at.distance_to(was) - D.sim.v[0] * 0.1)
		was = at
	for q in ["target", "people", "wet", "wind", "temp", "cloud", "sun"]: L[q] /= maxf(k, 1.0)
	L.minutes = ticks / 600.0; L.done = ticks < 80000; L.speed = []; L.plan = D.story.plan.duplicate()
	for i in 36: L.speed.append(speed[i] / secs[i] if secs[i] > 0.0 else 0.0)
	L.lane = float(L.lanes[0]) / maxf(L.lanes[1], 1.0)
	return L


## In how many of nine ways a person would call two laps different.
func _ways(a: Dictionary, b: Dictionary) -> int:
	var s := 0
	s += 1 if absf(a.sun - b.sun) > 6.0 else 0
	s += 1 if absf(a.cloud - b.cloud) > 0.12 or absf(a.wet - b.wet) > 0.2 else 0
	s += 1 if absf(a.temp - b.temp) > 2.0 or absf(a.wind - b.wind) > 1.0 else 0
	s += 1 if absf(a.target - b.target) > 4.0 else 0
	s += 1 if absf(a.people - b.people) > 0.08 else 0
	s += 1 if absf(a.lane - b.lane) > 0.1 else 0
	s += 1 if absf(a.minutes - b.minutes) > 1.0 else 0
	var d := 0.0
	for i in a.speed.size(): d += absf(a.speed[i] - b.speed[i]) / a.speed.size()
	s += 1 if d > 0.5 else 0
	var same := 0
	for i in mini(a.events.size(), b.events.size()): same += 1 if a.events[i] == b.events[i] else 0
	s += 1 if same < 0.5 * maxi(a.events.size(), b.events.size()) else 0
	return s


func _judge(laps: Array, what: String) -> void:
	var least := 9; var sum := 0; var pairs := 0; var near := 9; var orders := {}; var states := {}; var ids := {}; var big := 0; var none := 0; var all := 0; var lo := 1e9; var hi := 0.0; var secs := 0; var crash := 0
	for i in laps.size():
		var a: Dictionary = laps[i]; orders[" ".join(a.events)] = true; big += a.big; none += 1 if a.big == 0 else 0; lo = minf(lo, a.minutes); hi = maxf(hi, a.minutes); all += a.events.size()
		for q in a.sky: states[q] = states.get(q, 0) + a.sky[q]; secs += a.sky[q]
		for q in a.events: ids[q] = ids.get(q, 0) + 1
		for q in ["junction_bump", "load_shed", "supercar_spin", "boat_aground"]: crash += a.events.count(q)
		for j in i:
			var s := _ways(a, laps[j]); least = mini(least, s); sum += s; pairs += 1
			if i - j == 1: near = mini(near, s)
	print("%s: %d laps, %.0f to %.0f minutes; two laps differ in %.1f of 9 ways on average, at least %d; neighbours at least %d; %.1f moments a lap, %.2f big ones, %d laps without; %d crashes of others" % [what, laps.size(), lo, hi, float(sum) / maxi(pairs, 1), least, near, float(all) / laps.size(), float(big) / laps.size(), none, crash])
	var line := "  sky:"; for q in states: line += " %s %.1f%%" % [q, 100.0 * states[q] / secs]
	print(line); line = "  moments:"
	var names := ids.keys(); names.sort(); for q in names: line += " %s %d" % [q, ids[q]]
	print(line)
	ok(laps.all(func(a): return a.done), what + ": every lap comes round")
	ok(least >= 2, what + ": no two laps alike (at least %d ways)" % least); ok(float(sum) / maxi(pairs, 1) > 5.0, what + ": on average clearly different")
	ok(orders.size() == laps.size(), what + ": no two laps with the same moments in the same order (%d of %d)" % [orders.size(), laps.size()])
	ok(laps.all(func(a): return a.seam < 0.35), what + ": the seam is no jump (%.2f m)" % laps.map(func(a): return a.seam).max())
	ok(laps.all(func(a): return a.dt <= 3.0 and a.dcloud < 0.02), what + ": traffic and cloud never change at once")
	ok(big > 0 and crash < laps.size(), what + ": big moments keep coming and crashes stay rare")
	ok(hi - lo > 4.0, what + ": laps take differently long")


func _year(many: int) -> void:
	var D := _world(_t("2026-01-01T06:00:00"), int(A.seed)); var laps := []; var gap := 365.0 * 86400.0 / many
	for i in many:
		laps.append(_lap(D))
		var t := _t("2026-01-01T06:00:00") + gap * (i + 1)
		D.follow(D.local, 0.0); D.follow(t, 0.033); _runner(D); D.news = []
		D.tick()
	_judge(laps, "a year")
	var want := PackedFloat64Array(); want.resize(9); var got := {}; var all := 0
	for m in 12:
		for k in 9: want[k] += D.weather.climate.miami.months[m].share[k] / 12.0
	for a in laps:
		for q in a.sky: got[q] = got.get(q, 0) + a.sky[q]; all += a.sky[q]
	if many >= 150:                                            # 200 laps are a sample of about 200 hours: five standard errors
		for k in 7:
			var share := float(got.get(Weather.STATES[k], 0)) / all
			ok(absf(share - want[k]) < 5.0 * sqrt(want[k] * (1.0 - want[k]) / many), "a year: %s %.3f, records %.3f" % [Weather.STATES[k], share, want[k]])
	var day := laps.filter(func(a): return a.sun > 6.0).size(); var night := laps.filter(func(a): return a.sun < -6.0).size()
	print("  by day %d, low sun or dusk %d, night %d" % [day, laps.size() - day - night, night])
	if many >= 50: ok(day > many * 0.25 and night > many * 0.25 and laps.size() - day - night > many * 0.04, "day, dusk and night are all driven")


func _row(many: int) -> void:
	var D := _world(_t("2026-07-03T09:00:00"), int(A.seed) + 1); var laps := []
	for i in many: laps.append(_lap(D))
	ok(D.lap == many or D.lap == many + 1, "laps are counted (%d)" % D.lap)
	_judge(laps, "in a row")


func _full(many: int) -> void:
	var D := _world(_t("2026-07-03T15:00:00"), int(A.seed) + 2, "", false); var laps := []; var t0 := Time.get_ticks_msec()
	for i in many:
		laps.append(_lap(D)); var a: Dictionary = laps[i]
		print("  lap %d: %.1f minutes, lane %.2f, wish %d, seam %.2f m, on red %d, %s, %d s of computing" % [i + 1, a.minutes, a.lane, a.plan.lane, a.seam, D.sim.stat.red_ego, " ".join(a.events), (Time.get_ticks_msec() - t0) / 1000])
	ok(laps.all(func(a): return a.done and a.seam < 0.35), "with traffic: laps come round without a jump"); ok(D.sim.stat.red_ego == 0, "with traffic: no red light")
