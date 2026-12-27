extends SceneTree
## Is every lap another lap, and does the sky survive a restart?
##   godot --headless --path Runtime/app -s <repo>/Runtime/director/tests/vary.gd -- [laps=0] [seed=5] [hour=15] [day=2026-12-26] [plan=1] [out=<json>] [data=<dir>]
## Always: the plan of a lap (lap_plan.gd) and the memory over a restart, a sleep and a nap (one minute). laps=3: so many laps one after the other with the whole traffic, and how far they differ,
## measured: places of the stands, lanes, cars about, pace, moments, weather (about three minutes of processor each). plan=0: the same without the plan, to compare.
const World := preload("res://director/world_director.gd")
const Plan := preload("res://director/lap_plan.gd")
var A := {"laps": "0", "seed": "5", "hour": "15", "day": "2026-12-26", "plan": "1", "out": "", "data": ProjectSettings.globalize_path("res://").path_join("../../cache/director").simplify_path()}
var bad := 0


func ok(good: bool, what: String) -> void:
	print("ok   " if good else "FAIL ", what)
	bad += 0 if good else 1


func _init() -> void:
	for a in OS.get_cmdline_user_args():
		if "=" in a: A[a.get_slice("=", 0)] = a.get_slice("=", 1)
	_plans()
	_restart()
	if int(A.laps) > 0: _laps(int(A.laps))
	print("P992 vary: %d failed" % bad)
	quit(1 if bad else 0)


func _world(t: float, seed_: int) -> World:
	var D := World.new()
	D.travel = false
	D.fixed_place = "miami"
	D.story_on = A.plan != "0"
	if not D.begin(A.data, "", t, seed_): print("no road graph"); quit(2)
	return D


func _plans() -> void:
	var r := RandomNumberGenerator.new()
	r.seed = 3
	var p := Plan.new(r)
	var least := 9.0
	for i in 400:
		p.next()
		for k in p.past.size() - 1: least = minf(least, Plan.apart(p.plan, p.past[k]))
	ok(least > 0.25, "a lap's plan differs from each of the ten before it (least %.2f)" % least)
	var was: float = p.now("pace")
	p.next()
	p.step(1.0)
	ok(absf(p.now("pace") - was) < 0.0021, "a new plan comes in slowly")
	var q := Plan.new(r)
	q.restore(JSON.parse_string(JSON.stringify(p.save())))
	ok(is_equal_approx(q.stretch(4), p.stretch(4)) and is_equal_approx(q.now("traffic"), p.now("traffic")), "the plan survives saving")


func _look(D: World) -> Dictionary:
	var w: Dictionary = D.weather.out()
	return {"km": D._km() / 1000.0, "lap": D.lap, "taste": int(D.story.plan.taste), "state": w.state, "coming": w.coming, "cloud": w.cloud, "rain": w.rain, "wet": w.wet, "vis": w.visibility, "wind": w.wind, "temp": w.temperature}


## Ten seconds pass between the two: that much rain has fallen meanwhile.
func _alike(a: Dictionary, b: Dictionary, what: String, times := 1.0) -> void:
	ok(a.lap == b.lap and a.taste == b.taste and absf(a.km - b.km) < 0.05, "%s: the same lap goes on at the same place (km %.2f, %.2f)" % [what, a.km, b.km])
	ok(a.state == b.state and absf(a.cloud - b.cloud) < 0.03 * times and absf(a.rain - b.rain) < 0.3 * times + a.rain * 0.05 * times and absf(a.wet - b.wet) < 0.03 * times + 0.0009 * a.rain * 12.0 and absf(a.wind - b.wind) < 0.4 * times and absf(a.temp - b.temp) < 0.3 * times and absf(log(a.vis / b.vis)) < 0.05 * times, "%s: the same sky (%s cloud %.2f rain %.1f wet %.2f, then %s %.2f %.1f %.2f)" % [what, a.state, a.cloud, a.rain, a.wet, b.state, b.cloud, b.rain, b.wet])


## Closed and opened again as the app does it: a fresh start with its own seed first, then the saved state on top (main.gd, director.gd load_state).
func _restart() -> void:
	for st in [1, 5, 6]:
		var D := _world(Time.get_unix_time_from_datetime_string("2026-08-10T15:00:00"), 11 + st)
		D.weather.state = st
		D.weather.aim = st
		D.weather._targets(D.weather._month(D.local))
		for i in 2000: D.tick()
		var a := _look(D)
		var saved: Dictionary = JSON.parse_string(JSON.stringify(D.state(), "", true, true))
		var E := _world(D.local + 10.0, 992)
		E.resume(saved)
		_alike(a, _look(E), "restart in %s" % a.state)
		if st != 5: continue
		a = _look(E)
		E.resync(E.local + 900.0)
		ok(_look(E).lap == a.lap, "a nap of a quarter of an hour: the lap goes on")
		var before: int = E.weather.log_steps.size()
		E.resync(E.local + 30000.0)
		var b := _look(E)
		ok(not is_equal_approx(a.cloud, b.cloud) and b.lap == a.lap, "a night's sleep: another sky (cloud %.2f, then %.2f %s), the lap goes on" % [a.cloud, b.cloud, b.state])


func _laps(n: int) -> void:
	var D := _world(Time.get_unix_time_from_datetime_string(A.day + "T00:00:00") + float(A.hour) * 3600.0, int(A.seed))
	var S = D.sim
	var G = D.graph
	var L := []
	var now := {}
	var was := -1
	var t := 0.0
	while L.size() < n and t < n * 5400.0:
		var f: Dictionary = {}
		D.tick()
		t += 0.1
		var i: int = D.path.find(D._edge)
		if now.is_empty() or (i >= 0 and was > D.path.size() * 0.8 and i < D.path.size() * 0.2):
			if not now.is_empty(): L.append(now)
			now = {"lane": {}, "cars": 0.0, "n": 0, "stands": [], "events": [], "sky": {}, "s": 0.0, "cloud": 0.0, "v": {}, "plan": D.story.plan.duplicate()}
			was = i
		if i >= 0: was = i
		now.s += 0.1
		for x in D.news:
			if x.what == "event": now.events.append(x.event.id)
		D.news = []
		if S.tick % 10 != 0: continue
		var bin := int(D._km() / 100.0)
		if S.lane_of(0) < G.nl: now.lane[bin] = S.lane_of(0) - G.edge_lane0[G.lane_edge[S.lane_of(0)]]
		now.v[bin] = maxf(now.v.get(bin, 0.0), S.v[0])
		now.n += 1
		now.cloud += D.weather.cloud
		now.sky[World.Weather.STATES[D.weather.state]] = true
		var me: Vector2 = S.ego_xy()
		for j in range(1, S.CAP):
			if S.on[j] == 1 and S.far[j] == 0: now.cars += 1.0
		if S.still[0] > 5.0 and (now.stands.is_empty() or absf(now.stands[-1][0] - D._km()) > 30.0): now.stands.append([D._km(), 0.0])
		if S.still[0] > 5.0: now.stands[-1][1] = maxf(now.stands[-1][1], S.still[0])
	for k in L.size():
		var q: Dictionary = L[k]
		print("lap %d: %.0f min, %.1f cars within 140 m, %d stands (%s), %s, cloud %.2f, %d moments: %s; plan %s" % [k + 1, q.s / 60.0, q.cars / maxf(q.n, 1.0), q.stands.size(), ", ".join(q.stands.map(func(x): return "%.1f km %d s" % [x[0] / 1000.0, x[1]])), "/".join(q.sky.keys()), q.cloud / maxf(q.n, 1.0), q.events.size(), ", ".join(q.events), str(q.plan)])
	for a in L.size():
		for b in range(a + 1, L.size()):
			var same := 0
			for x in L[a].stands: same += int(L[b].stands.any(func(y): return absf(x[0] - y[0]) < 120.0))
			var lanes := 0; var both := 0; var pace := 0.0
			for k in L[a].lane:
				if L[b].lane.has(k): both += 1; lanes += int(L[a].lane[k] != L[b].lane[k]); pace += absf(L[a].v[k] - L[b].v[k]) * 3.6
			var ev: int = L[a].events.filter(func(x): return x in L[b].events).size()
			print("laps %d and %d: %d of %d stands at the same place, another lane on %d %% of the way, speed %.1f km/h apart, %d of %d moments the same" % [a + 1, b + 1, same, L[a].stands.size(), 100 * lanes / maxi(both, 1), pace / maxi(both, 1), ev, L[a].events.size()])
			ok(same < maxi(L[a].stands.size(), 2) or L[a].stands.is_empty(), "not all stands at the same places"); ok(ev * 3 <= maxi(L[a].events.size(), 3), "hardly a moment twice")
	if A.out != "": var f := FileAccess.open(A.out, FileAccess.WRITE); f.store_string(JSON.stringify(L)); f.close()
