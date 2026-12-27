extends "res://tests/events_play.gd"
## Accidents of other cars on the roads of the real city, with its real traffic, bays and houses, without drawing. Needs what events_play.gd needs.
##   godot --headless --path Runtime/app -s tests/crash_city.gd -- [--n=24] [--part=1/4] [--k=4,16] [--only=junction_bump,..] [--trace] [--fast] [--brake]
## For each: the Porsche's smallest distance to every body on the road, no wreck in a house, a parked car, the traffic or another wreck once it stands, the energy only falls,
## everything is taken away afterwards, and what it costs the processor in a picture.
const IDS := ["junction_bump", "supercar_spin", "junction_bump", "load_shed", "recovery_truck", "junction_bump"]
var all := {"near": 1e9, "played": 0, "none": 0, "police": 0, "calls": 0, "stories": {}, "look": [], "ready": [], "begin": [], "play": []}

func run() -> void:
	var a := {}; for q in OS.get_cmdline_user_args(): a[q.trim_prefix("--").get_slice("=", 0)] = q.get_slice("=", 1)
	trace = a.has("trace"); fast = a.has("fast"); var n := int(a.get("n", "24")); var list := range(n); var ids: Array = Array(String(a.only).split(",")) if a.has("only") else IDS
	if a.has("part"): var i := int(a.part.get_slice("/", 0)) - 1; var of := int(a.part.get_slice("/", 1)); list = list.filter(func(k: int) -> bool: return k % of == i)
	if a.has("k"): list = Array(String(a.k).split(",")).map(func(q: String) -> int: return int(q)); k_only = true
	for f in ResourceLoader.list_directory("res://vehicle/assets/traffic"): if f.ends_with(".glb"): TrafficCar.prepare(f.get_basename())
	m = Stage.new(); root.add_child(m); m.add_child(m.cam); m.add_child(m.car); m.cam.current = true
	var world := ProjectSettings.globalize_path("res://").path_join("../../cache/worlds/miami"); var src := WorldSource.new(); src.dir = world; m.tiles.source = src
	cast = Cast.new(); cast.main = m; cast.quiet = true; m.add_child(cast); cast.set_process(false); start("x", 4.0); for i in 10: frame()
	print("crash_city: ", list.size(), " accidents, houses ", cast.events._ledges.size(), ", people ", "yes" if not cast.people.crowd.info.is_empty() else "MISSING")
	if a.has("brake"):
		list = []; for far_: float in [420.0, 360.0]: brake(far_)
	room = JSON.parse_string(FileAccess.get_file_as_string("res://cast/spots/miami.json")).stretches.wreck.map(func(q: Array) -> Array: return [q[0], q[1] - 400.0])      # events.gd can(): the stretch goes on for 400 m
	for k: int in list: await crash(ids[k % ids.size()], k)
	print("crash_city: %d of %d played %s; the Porsche never nearer than %.2f m; police came after %d of %d" % [all.played, list.size(), all.stories, all.near, all.police, all.calls])
	if all.none * 5 > list.size(): bad += 1; print("FAIL %d found no place" % all.none)
	for k: String in ["look", "ready", "begin", "play"]: print("  milliseconds of one picture, %-5s: %s" % [k, share(all[k])])
	print("  a course is worked out in milliseconds (this machine, shared): ", share(Array(thought)))
	print("crash_city: ", "all passed" if bad == 0 else "%d FAILED" % bad); m.free(); await process_frame; quit(1 if bad else 0)

## This machine is shared: the middle and the 95th of a hundred say more than the worst.
func share(l: Array) -> String:
	if l.is_empty(): return "-"
	l.sort(); return "middle %.2f, 95 of 100 under %.2f, worst %.2f, of %d" % [l[l.size() / 2], l[int(l.size() * 0.95)], l[-1], l.size()]

func roll(dt: float) -> void:
	plans()
	if fast and "_act" in m.director.core: var c: Object = m.director.core; c._act = "dash"; c._act_t = 99.0; c._dash = 41.5; c._hard = 1.0      # one long burst, as fast as the road allows
	m.elapsed += dt; m.civil += dt; m.director.step(dt, m._clock()); var e: Dictionary = m.director.ego(); m.rig.sun_dir = m.director.core.sky.sun.dir
	m.car.transform = Transform3D(Basis.from_euler(Vector3(e.pitch, e.yaw, e.roll)), Vector3(e.x - m.origin[0], e.y - m.origin[1], e.z - m.origin[2])); m.cam.follow(m.car.transform, e.speed, e.accel, dt); cast._process(dt); cast.parked.step(dt, cast.ctx)
var room: Array = []; var k_only := false; var ticks := 0; var fast := false

func scene() -> CastCrash:
	for s: Dictionary in cast.events._on.values(): if s.do == "wreck" and is_instance_valid(s.scene): return s.scene
	return null

## From 150 km/h with a wreck beside our lane: how fast it is when it gets there, and the hardest braking on the way.
func brake(far_: float) -> void:
	start("x", 22.0); for i in 30: frame()
	var sim: Object = m.director.core.sim; for i in range(1, sim.CAP): if sim.on[i] == 1: sim.remove(i)      # an empty road
	sim.v[0] = 41.5; sim.v0[0] = 41.5; var hard := 0.0; var passed := 99.0; var gone := 0.0
	for i in 30 * 60:
		var e: Dictionary = m.director.ego(); gone += e.speed * STEP; var d := far_ - gone
		if d < 4.0: passed = e.speed; break
		cast.events.also = [{"id": "test", "x": e.x, "y": e.y + 30.0, "z": e.z, "yaw": 0.0, "speed": 0.0, "length": 4.7, "width": 1.9, "hazard": true, "look": true, "ahead_m": d}]      # only its distance counts here
		frame(); hard = minf(hard, m.director.ego().accel)
	var good := passed < 9.5 and hard > -5.0; if not good: bad += 1
	print("%s from 41.5 m/s, wreck %.0f m ahead: %.1f m/s when it gets there, never braked harder than %.1f m/s2" % ["PASS" if good else "FAIL", far_, passed, -hard])

## A place on the Julia Tuttle Causeway, wherever on the drive it lies.
func _tuttle(r: RandomNumberGenerator) -> float:
	for q: Dictionary in SetPath.of(m.director.core).streets: if String(q.street).contains("Julia Tuttle"): return r.randf_range(float(q.from_m) + 90.0, float(q.from_m) + 4190.0) / 1000.0
	return 5.5

func crash(id: String, k: int) -> void:
	var r := RandomNumberGenerator.new(); r.seed = 4000 + k; var why := {}
	for go in 4:
		var where: float = r.randf() * room.reduce(func(s_: float, q: Array) -> float: return s_ + q[1] - q[0], 0.0); var km := 0.0
		for q: Array in room:
			if km == 0.0: where -= q[1] - q[0]; if where <= 0.0: km = (q[1] + where) / 1000.0      # where the app announces them: spots/miami.json, "wreck"
		start(id, km); if k % 3 == 2: m.weather_fixed.rain = 0.6; m.weather_fixed.wetness = 0.9
		for i in 60: roll(0.1)
		var core: Object = m.director.core; var ev: CastEvents = cast.events; ev.missed.clear(); await process_frame; var before := count(); var objects := Performance.get_monitor(Performance.OBJECT_COUNT); var orphans := Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT)
		var x: Dictionary = core.events.play(id, core.local); x.seed = 77 + k * 13 + go
		var t := 0.0; var sc: CastCrash = null; var on := false; var near := 1e9; var inside_ := 0.0; var what := ""; var slow := 99.0; var stood := 0.0; var bodies := 0; var gone := PackedStringArray(); var plan: CrashPlan; var given := 0; var at := 0.0; var look_ms := 0.0; var over := false; var first_gap := 1e9; var folk := 0; var who := ""; var top_v := 0.0; var quickest := 0.0; var times := {}; var blow := 0.0; var lens := 0.0; var big := 0.0
		while t < (600.0 if on else 150.0):
			ticks += 1; if ticks % 15 == 0: await process_frame
			var dt := STEP if on or sc != null and sc.state != "look" else 0.1      # quicker while nothing is on
			roll(dt); t += dt; sc = scene()
			if sc == null:
				if on or t > 2.0: over = true; break
				continue
			if sc.state != "play":
				why[sc.why] = int(why.get(sc.why, 0)) + 1
				if trace and ticks % 200 == 0: print("   looking for %3.0f s at metre %d: %s" % [t, ev.at_m, why])
				continue
			quickest = maxf(quickest, m.director.ego().speed)
			if not on: on = true; at = t; top_v = m.director.ego().speed; plan = sc.plan; times = sc.times
			var e: Dictionary = m.director.ego(); var l := INF
			for g: Dictionary in ev.guests:
				var d := gap_to([g]); if d < near: near = d; who = "%s, %.1f m ahead, %.2f m beside" % [g.id, g.ahead_m, Vector2(g.x - e.x, g.z - e.z).dot(Vector2(cos(e.yaw), -sin(e.yaw)))]
			for q: Dictionary in ev.guests: if absf(q.ahead_m) < l: l = absf(q.ahead_m)
			if l < 60.0: slow = minf(slow, e.speed)
			if e.speed < 0.3 and l < 60.0: stood += STEP
			bodies = maxi(bodies, ev.guests.size()); folk = maxi(folk, cast.people.still.filter(func(q: Dictionary) -> bool: return String(q.key).begins_with("crash")).size())
			var px: float = look({"nodes": [sc], "do": "wreck"})[0]; big = maxf(big, px)
			if px >= READABLE: lens += STEP; blow += STEP if absf(sc.t - plan.first - 0.75) < 1.25 else 0.0
			if sc.t > plan.seconds() + 1.0 and ticks % 15 == 0: var b := standing(sc); if b[0] > inside_: inside_ = b[0]; what = b[1]
			if trace and int(t / STEP) % 30 == 0: print("   %5.1f s  t %5.1f  v %4.1f  nearest %5.1f m  gap %.2f  in %.2f %s" % [t - at, sc.t, e.speed, l, near, inside_, what])
			given = Array(sc._gone).filter(func(q: int) -> bool: return q > 0).size()
		if not on: continue
		var sc_after := id == "recovery_truck"
		for i in 60: frame(); if i % 10 == 0: await process_frame
		var left := count() - before; var more := int(Performance.get_monitor(Performance.OBJECT_COUNT) - objects); var faults := PackedStringArray(); var gain := 0.0; var low := 1e18
		for e in plan.energy: low = minf(low, e); gain = maxf(gain, e - low)
		gain /= maxf(plan.energy[0], 1.0)
		if not over: faults.append("never ended")
		if left > 0 or cast.people.still.any(func(q: Dictionary) -> bool: return String(q.key).begins_with("crash")) or not ev.guests.is_empty(): faults.append("%d nodes left" % left)
		if near < 0.5: faults.append("TOO NEAR %.2f m" % near)
		if inside_ > 0.05: faults.append("%.2f m2 inside %s" % [inside_, what])
		if gain > 0.004: faults.append("energy grew %.2f %%" % (gain * 100.0))
		if stood > 60.0: faults.append("stood %.0f s" % stood)
		if not sc_after and blow < 1.5: faults.append("the blow itself in the picture for %.1f of 2.5 s" % blow)
		if lens < 2.5: faults.append("seen only %.1f s" % lens)
		if not faults.is_empty(): bad += 1
		for q: String in times: all[q].append_array(Array(times[q]))
		all.played += 1; all.near = minf(all.near, near); all.stories[plan.story] = int(all.stories.get(plan.story, 0)) + 1
		var police := "-"
		if k < 9 and id != "recovery_truck":                       # the call: a police car comes towards us within four minutes, if the road has room
			police = "none"; ev._call_seen = 0; ev.played.erase("police_oncoming"); core.events.next_t = 1e18
			for i in 2500:
				roll(0.1)
				if i % 15 == 0: await process_frame
				if ev.played.has("police_oncoming"): police = "after %.0f s" % (i * 0.1); all.police += 1; break
			all.calls += 1
		var top := 0.0; for h: Dictionary in plan.hits: top = maxf(top, h.dv)
		print("%s %2d %-14s %-5s km %5.2f after %3.0f s, in the picture %4.1f s, the blow %.1f of 2.5 s, up to %3.0f px, %d cars, %d impacts up to %.1f m/s, gap %5.2f m (%s), from %4.1f (at most %4.1f) slowest past it %4.1f m/s, given back %d, people %d, %3.0f s, ms %s, objects %+d, police %s%s" % ["FAIL" if not faults.is_empty() else "PASS", k, id, plan.story, km, at, lens, blow, big, plan.cars.size(), plan.hits.size(), top, near, who, top_v, quickest, slow, given, folk, t - at, share(Array(times.play)), more, police, "  <- " + ", ".join(faults) if not faults.is_empty() else ""]); return
	all.none += 1; print("none %2d %-14s found no fitting traffic in ten minutes and hands its turn back: %s" % [k, id, why])

## Square metres of a standing wreck inside something else, and what that is: another wreck, the traffic, a parked car, a house.
func standing(sc: CastCrash) -> Array:
	var worst_ := 0.0; var what := ""; var own := {}; var boxes := []; var e: Dictionary = m.director.ego()
	for g: Dictionary in cast.events.guests: boxes.append([box(g.x, g.z, g.yaw, g.length, g.width), g])
	for i in boxes.size():
		var g: Dictionary = boxes[i][1]; if g.speed > 0.3 or String(g.id).begins_with("load"): continue
		var a: PackedVector2Array = boxes[i][0]; var deep := box(g.x, g.z, g.yaw, g.length - 0.5, g.width - 0.3)      # the crushed metal is not there any more
		for j in boxes.size():
			if j == i or String(boxes[j][1].id).begins_with("load") or sc.after and [String(g.id), String(boxes[j][1].id)].all(func(s: String) -> bool: return s in ["wreck1", "lorry"]): continue      # on the lorry's deck it belongs
			var v := area(deep, boxes[j][0]); if v > worst_: worst_ = v; what = "%s in %s" % [g.id, boxes[j][1].id]
		for q: Dictionary in m.director.traffic():
			if Vector2(q.x - g.x, q.z - g.z).length() > 16.0 or absf(q.y - g.y) > 3.0: continue
			var kd: Array = load("res://director/traffic_sim.gd").KINDS[q.kind]; var v := area(a, box(q.x, q.z, q.yaw, kd[0], kd[1])); if v > worst_: worst_ = v; what = "%s in the traffic (%s, %.1f m/s, scene %.0f s)" % [g.id, q.kind, q.speed, sc.t]
		for q: Array in m.director.core.sim.parked_near(Vector2(g.x, g.z), 14.0):
			var kd: Array = load("res://director/traffic_sim.gd").KINDS[q[1]]; var p: Dictionary = m.director._mid(q[3], kd[0] * 0.56); var v := area(a, box(p.x, p.z, p.yaw, kd[0], kd[1])); if v > worst_: worst_ = v; what = "%s in a parked car" % g.id
		for j: int in cast.parked._on: var n: Node3D = cast.parked._on[j]; var v := area(a, box(n.position.x + m.origin[0], n.position.z + m.origin[2], n.rotation.y, 4.7, 1.85)) if n.position.distance_to(Vector3(g.x - m.origin[0], n.position.y, g.z - m.origin[2])) < 9.0 else 0.0; if v > worst_: worst_ = v; what = "%s in a painted bay's %s" % [g.id, n.get_meta("kind")]
		for q: Array in cast.street.stands(): var v := area(a, box(q[0].x, q[0].z, q[1], q[2] * 2.0 - 0.8, q[3] * 2.0 - 0.3)) if absf(q[0].y - g.y) < 3.0 else 0.0; if v > worst_: worst_ = v; what = "%s in a car or somebody of a street show" % g.id
		for h: int in cast.events.roofs(g.x, g.z, 12.0): var q: Vector3 = cast.events._ledges[h]; if Geometry2D.is_point_in_polygon(Vector2(q.x, q.z), a): worst_ = 9.0; what = "%s in a house" % g.id
	return [worst_, what]
func area(a: PackedVector2Array, b: PackedVector2Array) -> float:
	var out := 0.0
	for p: PackedVector2Array in Geometry2D.intersect_polygons(a, b):
		var s := 0.0
		for i in p.size(): s += p[i].cross(p[(i + 1) % p.size()]) * 0.5
		out += absf(s)
	return out
