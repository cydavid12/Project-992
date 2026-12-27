class_name Cast extends Node3D
## Everything alive beside the traffic: people, parked cars, special moments, small life. Add it as a child of the app's main node: it reads main's director, origin, camera,
## clock and weather after main has placed them, once per frame. Nothing here moves the Porsche or the traffic.
const Busy = preload("res://director/busy.gd")
var main: Node
var people := CastPeople.new()
var parked := CastParked.new()
var events := CastEvents.new()
var movers := CastMovers.new()
var life := CastLife.new()
var heavens := CastHeavens.new()        # storms, fireworks on their nights, rainbow, aircraft, planets
var street := CastStreet.new()             # what goes on beside the street: police stops, buskers, volleyball ... (street.gd)
var forced: Array = []                  # tests: [{id, distance, ...}]
var density := {"battery": 0.45, "balanced": 0.8, "high": 1.0, "ultra": 1.15}
var _world := ""
var _slug := ""
var _elapsed := -1.0
var _road_t := 0.0
var _road := ""
var _klass := "other"
var ctx := {}
var why := false
var quiet := false                      # tests: time runs without the crowd, nothing is drawn

func _init() -> void:
	name = "Cast"
	for n: Node3D in [people, parked, events, movers, life, street, heavens]: add_child(n)

func _ready() -> void:
	if main == null: main = get_parent()

func _process(_d: float) -> void:
	if main == null or main.get("director") == null: return
	var delta: float = 0.0 if _elapsed < 0.0 else clampf(main.elapsed - _elapsed, 0.0, 0.25); _elapsed = main.elapsed
	var src: Object = main.tiles.source; var dir: String = src.dir if src is WorldSource else ""; var cut := false
	if dir != _world or main.slug != _slug: _world = dir; _slug = main.slug; people.open(dir, int(main.opt.num("seed", 992))); parked.open(dir); events.open(dir); movers.clear(); life.clear(); street.parked = parked; street.people = people; street.events = events; events.street = street; people.extra = street.add_people; street.open(dir, _slug, int(main.opt.num("seed", 992))); heavens.clear(); cut = true
	var e: Dictionary = main.director.ego(); var w: Dictionary = main.weather_fixed if not main.weather_fixed.is_empty() else main.director.weather(); var c: Dictionary = main._clock()
	ctx = {"slug": _slug, "x": e.x, "y": e.y, "z": e.z, "yaw": e.yaw, "speed": e.speed, "fwd": Vector2(-sin(e.yaw), -cos(e.yaw)), "origin": main.origin, "eye": main.cam.global_position, "hour": float(c.second_of_day) / 3600.0, "rain": float(w.get("rain", 0.0)), "umbrellas": main.fall.umbrellas if main.get("fall") is Fall else (1.0 if float(w.get("rain", 0.0)) > 0.12 else 0.0), "state": String(w.get("state", "")), "wetness": float(w.get("wetness", 0.0)),
		"night": float(c.night), "temperature": float(w.get("temperature", 22.0)), "cut": cut, "crossings": main.director.people() if main.director.has_method("people") else [],
		"now": float(c.civil_unix), "wind": Vector2(float(w.get("wind_x", 2.0)), float(w.get("wind_z", 1.0))), "sea": float(main.place.get("sea_level", 0.0)), "graph": main.director.core.graph if main.director.get("core") else null, "why": why, "director": main.director, "reacts": main.director.has_method("guests"), "ground": _ground}
	var view: Vector3 = -main.cam.global_basis.z; ctx.look = Vector2(view.x, view.z).normalized()
	ctx.sun = main.rig.sun_dir; ctx.night = maxf(ctx.night, smoothstep(0.0, -0.10, main.rig.sun_dir.y))      # by the sun: the rig counts city light too
	ctx.season = people.season
	ctx.left_hand = ctx.graph.left if ctx.graph != null and "left" in ctx.graph else false
	_road_t -= delta
	if cut or _road_t <= 0.0:
		_road_t = 0.6
		_road = _street_name(ctx.graph, ctx.x, ctx.z)
		_klass = Busy.street_class(_road) if _road != "" else "other"
	ctx.klass = _klass
	var town := Busy.life and _slug == "miami"; ctx.core = main.director.core if "core" in main.director else null
	parked.fill = Busy.park_fill(_slug, ctx.hour) if town else 0.78
	ctx.pavement = Busy.pavement(_klass, ctx.hour, ctx.rain) if town else {}
	people.density = float(density.get(main.preset_name, 0.8)) * (Holiday.crowd(ctx.now) if _slug == "miami" else 1.0)      # New Year's Eve
	people.dress(ctx.temperature); street.step(delta, ctx, events._ahead); if not quiet: people.step(delta, ctx); parked.step(delta, ctx)
	ctx.traffic = main.director.traffic(); events.parked = parked; events.people = people; ctx.movers = movers
	events.step(delta, ctx, main.director if forced.is_empty() else self, ctx.traffic)
	if "handed" in main.director and not main.director.handed.is_empty():      # or a car that a scene took over is drawn twice for one picture
		for id: Variant in main.director.handed: if main._traffic.has(id): (main._traffic[id] as Node3D).hide()
		main.director.handed.clear()
	if "wink" in main: main.wink = events.wink
	if not quiet: life.step(delta, ctx, events, people, people.density)
	heavens.main = main; heavens.visible = not main.opt.has("no-skyshow"); if heavens.visible: heavens.step(delta, ctx)
	if main.director.has_method("movers"): movers.step(delta, ctx, main.director.movers())

func _street_name(g, x: float, z: float) -> String:
	if g == null: return ""
	var best := 70.0; var name := ""
	for e in g.edges_near(x, z, 36.0):
		var l: int = g.edge_lane0[e]
		var q: Vector3 = g.pos(l, clampf(8.0, 0.0, float(g.lane_len[l])))
		var d := Vector2(q.x - x, q.z - z).length()
		if d < best:
			best = d
			var k := int(g.edge_name[e])
			if k >= 0 and k < g.names.size(): name = String(g.names[k])
	return name

## Height of the nearest road within 150 m: the only ground the app knows. null: nothing known there.
func _ground(p: Vector3) -> Variant:
	if ctx.graph == null: return null
	var best := 150.0; var y: Variant = null
	for e: int in ctx.graph.edges_near(p.x, p.z, 150.0):
		var l: int = ctx.graph.edge_lane0[e]
		for u in range(0, int(ctx.graph.lane_len[l]) + 1, 12): var q: Vector3 = ctx.graph.pos(l, u); var d := Vector2(q.x - p.x, q.z - p.z).length(); if d < best: best = d; y = q.y
	return y

# A stand-in for the director's announcements, for tests only (--event=<id>[:distance]).
func events_() -> Array: return forced
func guests(l: Array) -> void: if main.director.has_method("guests"): main.director.guests(l)
func route_ahead(a: float, b: float) -> PackedFloat64Array: return main.director.route_ahead(a, b)

func stats() -> Dictionary:
	var near := 1e9
	for i: int in parked._on: near = minf(near, (parked._on[i] as Node3D).position.distance_to(main.cam.global_position))
	return {"walkers": people.walkers.size(), "still": people.still.size(), "season": people.season, "parked": parked._on.size(), "nearest_parked": snappedf(near, 0.1), "x": snappedf(ctx.x, 1.0), "z": snappedf(ctx.z, 1.0), "traffic": main._traffic.size()}
