extends Node
## The Infinite World Director as the app's `Director` part (Runtime/app/API.md). The work is done in world_director.gd; its full output is `now`.
const World := preload("world_director.gd")
signal place_due(slug: String)       ## the car is in the dark of a tunnel and the clock names another place
var core: World
var now := {}
var _slug := ""
var failed := ""                     ## why setup() gave up; "" = all is well
var _u := 0.0


## Graph file, first found: <world_dir>/director.p9g, user://director/<slug>.p9g, res://director/graphs/<slug>.p9g, and this repository's cache/director.
static func graph_file(slug: String, world_dir: String) -> String:
	var repo := ProjectSettings.globalize_path("res://").path_join("../../cache/director").simplify_path()
	for p in [world_dir.path_join("director.p9g"), "user://director/" + slug + ".p9g", "res://director/graphs/" + slug + ".p9g", repo.path_join(slug + ".p9g")]:
		if FileAccess.file_exists(p):
			return p
	return ""


## False: the files do not belong together or are missing (`failed` says it in one line, also in the log). Nothing drives then; the app must stop or say so.
func setup(ctx: Dictionary) -> bool:
	failed = ""
	now = {}
	_slug = ctx.slug
	core = World.new()
	core.travel = false
	core.fixed_place = _slug
	var f: String = graph_file(_slug, ctx.get("world_dir", ""))
	if f == "":
		failed = "director: no road graph for " + _slug + "; run Runtime/director/build_all.sh " + _slug
		push_error(failed)
		core = null
		return false
	core.files[_slug] = f
	core.worlds[_slug] = ctx.get("world_dir", "")
	var t: float = Time.get_unix_time_from_system() + Time.get_time_zone_from_system().bias * 60.0
	if not core.begin("", "", float(ctx.get("civil_unix", t)), int(ctx.get("seed", 992))):
		failed = core.refused if core.refused != "" else "director: no road graph for " + _slug
		core = null
		return false
	now = core.frame(0.0, false)
	return true


func step(delta: float, clock: Dictionary) -> void:
	if core == null:
		return
	var t: float = clock.get("civil_unix", core.local)
	core.follow(t, delta)
	now = core.frame(delta, false)
	if core.wants != "":
		place_due.emit(core.wants)
		core.wants = ""


const SHARE := 0.56
## Poses are given for the point on the road half way between the axles, as the app expects. SHARE of the length, not 0.58: then a body is drawn exactly where
## the traffic counts with it (_box in traffic_sim.gd); a bus stood 12 cm too far forward, against whoever it queued behind.
static func _mid(pose: Transform3D, wheelbase: float) -> Dictionary:
	var e := pose.basis.get_euler()
	var p := pose.origin - pose.basis.z * wheelbase * 0.5
	return {"x": p.x, "y": p.y, "z": p.z, "yaw": e.y, "pitch": e.x, "roll": e.z}


func ego() -> Dictionary:
	if core == null:                                           # setup() failed: a standing car, so that an app that has not looked does not crash
		return {"x": 0.0, "y": 0.0, "z": 0.0, "yaw": 0.0, "pitch": 0.0, "roll": 0.0, "speed": 0.0, "accel": 0.0, "steer": 0.0, "brake": 1.0, "lamps": 0.0, "indicator": 0, "indicator_l": 0.0, "indicator_r": 0.0, "heave": 0.0, "body_pitch": 0.0, "body_roll": 0.0, "gear": 1, "rpm": 0.0, "wipers": 0.0, "lateral": 0.0, "throttle": 0.0, "stretch": "", "pull": 0.0}
	var c: Dictionary = now.car
	var r := _mid(c.pose, 2.457)
	r.merge({"speed": c.speed, "accel": c.accel, "steer": c.steer, "brake": 1.0 if c.brake else 0.0, "lamps": c.lights, "indicator": c.indicator, "indicator_l": 1.0 if c.indicator < 0 and c.indicator_lit else 0.0, "indicator_r": 1.0 if c.indicator > 0 and c.indicator_lit else 0.0,
		"heave": c.heave, "body_pitch": c.pitch, "body_roll": c.roll, "gear": c.gear, "rpm": c.rpm, "wipers": c.wipers, "lateral": c.lateral, "throttle": clampf(c.accel / 5.0 + c.speed * 0.006, 0.0, 1.0) if c.accel > -0.15 else 0.0, "stretch": core.stretch_style(), "pull": core.sim.push})
	return r


func traffic() -> Array:
	var out := []
	for t in now.get("traffic", []):
		var r := _mid(t.pose, World.Sim.KINDS[t.kind][0] * SHARE)
		r.merge({"id": t.seed, "kind": t.kind, "seed": t.seed, "speed": t.speed, "steer": 0.0, "brake": 1.0 if t.brake else 0.0, "indicator": t.indicator, "lamps": t.lights, "crumple": t.get("crumple", 0.0)})
		out.append(r)
	return out


## Cars standing at the kerb: same fields as traffic(), ids that stay with the spot. Ask about once a second.
func parked(radius: float) -> Array:
	if core == null:
		return []
	var p: Vector3 = now.car.pose.origin
	var out := []
	for q in core.sim.parked_near(Vector2(p.x, p.z), radius):
		var r := _mid(q[3], World.Sim.KINDS[q[1]][0] * SHARE)
		r.merge({"id": "p%d" % q[0], "kind": q[1], "seed": q[2], "speed": 0.0, "steer": 0.0, "brake": 0.0})
		out.append(r)
	return out


## Vehicles and obstacles the cast draws itself, once per frame before step(): {id, x, z, yaw, speed, length, width, hazard, optional y}.
func guests(list: Array) -> void:
	if core != null:
		core.sim.guests = list


## The cast takes a car of the traffic over (an accident): it leaves the simulation this moment. False if it is not there any more.
var handed: Array = []      ## cars taken over in this picture: the app hides its own at once (cast.gd)
func take(id: int) -> bool:
	if core == null:
		return false
	for i in range(1, World.Sim.CAP):
		if core.sim.on[i] == 1 and core.sim.seed_of[i] == id:
			core.sim.remove(i)
			handed.append(id)
			return true
	return false


## And gives one back that only drove by: {id, kind, x, y, z, yaw, speed} as in traffic(). It goes on in the lane it is in. False when it stands in no lane, or no place is free.
func give(q: Dictionary) -> bool:
	if core == null:
		return false
	var g: RefCounted = core.graph
	var at := Vector2(q.x, q.z)
	var way := Vector2(-sin(q.yaw), -cos(q.yaw))
	var lane := -1
	var s := 0.0
	var best := 0.45
	for e: int in g.edges_near(q.x, q.z, 14.0):
		for l in range(g.edge_lane0[e], g.edge_lane0[e] + g.edge_lanes[e]):
			var u: float = g.lane_len[l] * 0.5
			for n in 12:
				var p: Vector3 = g.pos(l, u)
				var d: float = (at - Vector2(p.x, p.z)).dot(g.dir(l, u))
				u = clampf(u + d, 0.0, g.lane_len[l])
				if absf(d) < 0.05:
					break
			var p: Vector3 = g.pos(l, u)
			var off := at.distance_to(Vector2(p.x, p.z))
			if off < best and absf(p.y - float(q.y)) < 2.5 and way.dot(g.dir(l, u)) > 0.99 and u > 6.0 and u < g.lane_len[l] - 6.0:
				best = off
				lane = l
				s = u
	if lane < 0:
		return false
	for i in range(1, World.Sim.CAP):
		if core.sim.on[i] == 0:
			core.sim.place(i, q.kind, lane, s + World.Sim.KINDS[q.kind][0] * 0.5, q.speed)
			core.sim.seed_of[i] = q.id
			var r := _mid(core.sim.pose(i, 1.0), World.Sim.KINDS[q.kind][0] * SHARE)
			var more: float = (at - Vector2(r.x, r.z)).dot(way)
			core.sim.odo[i] += more
			core.sim.odo0[i] += more
			return true
	return false


func signals(radius: float) -> Array:
	if core == null:
		return []
	var p: Vector3 = now.car.pose.origin
	return core.signals_near(Vector2(p.x, p.z), radius)


func people() -> Array: return now.get("people", [])
func movers() -> Array: return now.get("ambient", [])
func events() -> Array: return now.get("events", [])
func guidance() -> Dictionary: return core.guidance() if core != null else {}
func route_ahead(metres: float, step_m: float) -> PackedFloat64Array: return core.way_ahead(metres, step_m) if core != null else PackedFloat64Array()


func weather() -> Dictionary:
	if core == null:
		return {}
	var w: Dictionary = now.weather
	var a := deg_to_rad(w.wind_from + 180.0)
	return {"cloud": w.cloud, "rain": clampf(sqrt(w.rain / 14.0), 0.0, 1.0), "snowfall": clampf(sqrt(w.snowfall / 3.0), 0.0, 1.0), "wetness": w.wet, "snow": w.snow_land, "snow_road": w.snow_road, "fog": clampf((log(30000.0) - log(w.visibility)) / (log(30000.0) - log(150.0)), 0.0, 1.0),
		"humidity": clampf(0.35 + 0.3 * w.cloud + (0.3 if w.rain > 0.1 or w.visibility < 3000.0 else 0.0), 0.0, 1.0), "wind_x": sin(a) * w.wind, "wind_z": -cos(a) * w.wind, "gust": w.gust, "city_glow": {"new-york": 1.0, "tokyo": 1.0, "dubai": 0.9, "miami": 0.7, "nocturne": 0.6, "amalfi": 0.2}.get(_slug, 0.05),
		"visibility_m": w.visibility, "temperature": w.temperature, "state": w.state, "lightning": w.lightning, "rain_mm_h": w.rain}


func save_state() -> Dictionary:
	return core.state() if core != null else {}


func load_state(d: Dictionary) -> void:
	if core != null and d.get("schema") == "p992.director-state/1":
		core.resume(d)
		now = core.frame(0.0, false)
