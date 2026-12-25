extends Node
## Between the app (API.md) and Runtime/director's director.gd. The director puts a vehicle's zero on the road under the rear axle; the app and the
## car models use the point between the axles. The app decides which place is shown, the director drives in it.
const DATA := ["user://director", "res://director_data"]
const LENGTHS := preload("res://director/traffic_sim.gd").KINDS
const STEP := 0.1
var d := preload("res://director/director.gd").new()
var now := {}
var ready_ := false
var _w := {}

static func data_dir(slug: String) -> String:
	for p: String in DATA:
		if FileAccess.file_exists(p.path_join(slug + ".p9g")): return p
	return ""

func setup(ctx: Dictionary) -> void:
	d.fixed_place = ctx.slug
	var state: String = "user://director-%s.json" % ctx.slug if ctx.get("keep", true) else "user://director-test-%d.json" % OS.get_process_id()
	if not ctx.get("keep", true) and FileAccess.file_exists(state): DirAccess.remove_absolute(state)
	ready_ = d.begin(data_dir(ctx.slug), state, float(ctx.civil_unix), int(ctx.seed) if not ctx.get("keep", true) else 0)
	if not ready_: push_error("director: no road graph for " + str(ctx.slug))

## The clock belongs to the app. A jump is handed on; small differences are left to the director's own ticks.
func step(delta: float, clock: Dictionary) -> void:
	if not ready_: return
	if absf(float(clock.civil_unix) - d.local) > 5.0: d.resync(float(clock.civil_unix))
	now = d.frame(delta, false)

static func _middle(t: Transform3D, wheelbase: float) -> Dictionary:
	var p := t.origin - t.basis.z * wheelbase * 0.5; var e := t.basis.get_euler()
	return {"x": p.x, "y": p.y, "z": p.z, "pitch": e.x, "yaw": e.y, "roll": e.z}

func ego() -> Dictionary:
	var c: Dictionary = now.car; var r := _middle(c.pose, 2.457)
	r.merge({"speed": c.speed, "accel": c.accel, "steer": c.steer, "brake": 1.0 if c.brake else 0.0, "indicator": c.indicator, "wipers": c.wipers, "lamps": {"running": 1.0}}); return r

func traffic() -> Array:
	return now.traffic.map(func(t: Dictionary) -> Dictionary:
		var r := _middle(t.pose, float(LENGTHS[t.kind][0]) * 0.58)
		r.merge({"id": "%d:%d" % [t.id, int(t.born * 10.0)], "kind": t.kind, "seed": t.seed, "speed": t.speed, "steer": 0.0, "brake": 1.0 if t.brake else 0.0, "indicator": t.indicator, "length": LENGTHS[t.kind][0], "width": LENGTHS[t.kind][1]}); return r)

func people() -> Array: return now.people

## Points along the edges the car will take, for loading tiles.
func route_ahead(metres: float, step_m: float) -> PackedFloat64Array:
	var out := PackedFloat64Array(); var g: Object = d.graph; var s: Object = d.sim; var at := 0.0; var skip: float = s.s_of(0)
	for i in range(s.ridx, s.route.size()):
		var e: int = s.route[i]; var lane: int = g.edge_lane0[e]; var length: float = g.edge_len[e]; var x := skip + step_m
		while x < length and at < metres:
			var p: Vector3 = g.pos(lane, x); out.append_array([p.x, p.y, p.z]); x += step_m; at += step_m
		skip = x - length - step_m
		if at >= metres: break
	return out

func weather() -> Dictionary:
	var w: Dictionary = now.weather; var a := deg_to_rad(float(w.wind_from) + 180.0)
	return {"state": w.state, "cloud": w.cloud, "rain": clampf(sqrt(w.rain / 14.0), 0.0, 1.0), "snowfall": clampf(w.snowfall / 3.0, 0.0, 1.0), "wetness": w.wet, "snow": w.snow_road, "visibility": w.visibility,
		"fog": clampf(1.0 - w.visibility / 9000.0, 0.0, 1.0), "humidity": 0.6, "wind_x": sin(a) * w.wind, "wind_z": -cos(a) * w.wind, "city_glow": 0.6}

func save_state() -> Dictionary:
	if ready_: d.save()
	return {}
func load_state(_s: Dictionary) -> void: pass      # begin() already read it
