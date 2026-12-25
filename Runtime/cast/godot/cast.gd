class_name Cast extends Node3D
## Everything alive beside the traffic: people, parked cars, special moments, small life. Add it as a child of the app's main node: it reads main's director, origin, camera,
## clock and weather after main has placed them, once per frame. Nothing here moves the Porsche or the traffic.
var main: Node
var people := CastPeople.new()
var parked := CastParked.new()
var events := CastEvents.new()
var movers := CastMovers.new()
var life := CastLife.new()
var forced: Array = []                  # tests: [{id, distance, ...}]
var density := {"battery": 0.45, "balanced": 0.8, "high": 1.0, "ultra": 1.15}
var _world := ""
var _slug := ""
var _elapsed := -1.0
var ctx := {}
var why := false
var quiet := false                      # tests: time runs without the crowd, nothing is drawn
var fx: Node3D                          # solid hits: leaves, sparks, a bent post, glass. Kept untyped so a stand-in project still parses.
var _held := {}                         # street tile -> the node that currently owns its solids

func _init() -> void:
	name = "Cast"
	for n: Node3D in [people, parked, events, movers, life]: add_child(n)
	if ResourceLoader.exists("res://cast/solid_fx.gd"):
		fx = load("res://cast/solid_fx.gd").new(); add_child(fx)

func _ready() -> void:
	if main == null: main = get_parent()

func _process(_d: float) -> void:
	_solids()
	if main == null or main.get("director") == null: return
	var delta: float = 0.0 if _elapsed < 0.0 else clampf(main.elapsed - _elapsed, 0.0, 0.25); _elapsed = main.elapsed
	var src: Object = main.tiles.source; var dir: String = src.dir if src is WorldSource else ""; var cut := false
	if dir != _world or main.slug != _slug: _world = dir; _slug = main.slug; people.open(dir, int(main.opt.num("seed", 992))); parked.open(dir); events.open(dir); movers.clear(); life.clear(); cut = true
	var e: Dictionary = main.director.ego(); var w: Dictionary = main.weather_fixed if not main.weather_fixed.is_empty() else main.director.weather(); var c: Dictionary = main._clock()
	ctx = {"slug": _slug, "x": e.x, "y": e.y, "z": e.z, "yaw": e.yaw, "speed": e.speed, "fwd": Vector2(-sin(e.yaw), -cos(e.yaw)), "origin": main.origin, "eye": main.cam.global_position, "hour": float(c.second_of_day) / 3600.0, "rain": float(w.get("rain", 0.0)), "state": String(w.get("state", "")), "wetness": float(w.get("wetness", 0.0)),
		"night": float(c.night), "temperature": float(w.get("temperature", 22.0)), "cut": cut, "crossings": main.director.people() if main.director.has_method("people") else [],
		"now": float(c.civil_unix), "wind": Vector2(float(w.get("wind_x", 2.0)), float(w.get("wind_z", 1.0))), "sea": float(main.place.get("sea_level", 0.0)), "graph": main.director.core.graph if main.director.get("core") else null, "why": why, "reacts": main.director.has_method("guests"), "ground": _ground}
	ctx.sun = main.rig.sun_dir; ctx.night = maxf(ctx.night, smoothstep(0.0, -0.10, main.rig.sun_dir.y))      # by the sun: the rig counts city light too
	ctx.season = people.season
	ctx.left_hand = ctx.graph.left if ctx.graph != null and "left" in ctx.graph else false
	people.density = density.get(main.preset_name, 0.8); people.dress(ctx.temperature); if not quiet: people.step(delta, ctx); parked.step(delta, ctx)
	ctx.traffic = main.director.traffic(); events.parked = parked; events.people = people; ctx.movers = movers
	events.step(delta, ctx, main.director if forced.is_empty() else self, ctx.traffic)
	if not quiet: life.step(delta, ctx, events, people, people.density)
	if main.director.has_method("movers"): movers.step(delta, ctx, main.director.movers())
	var sw = _hash()
	if sw: sw.pump(240)                     # trunks and posts queued when the tile entered, a few hundred this picture

func _hash():
	if not ResourceLoader.exists("res://director/solids.gd"): return null
	return load("res://director/solids.gd").world

## Tiles enter during main's _process, which runs before this node. The corridor was armed in the same picture.
func _solids() -> void:
	if main == null: return
	var tiles = main.get("tiles")
	if tiles and tiles.has_signal("entered") and not tiles.entered.is_connected(_tile_in):
		tiles.entered.connect(_tile_in)
	var sw = _hash()
	if sw and fx and sw.has_signal("hit") and not sw.hit.is_connected(fx.strike):
		sw.hit.connect(fx.strike)

func _tile_in(node: Node, tile: Vector2i, _lod: int) -> void:
	_held[tile] = node
	node.tree_exiting.connect(_tile_out.bind(node, tile), CONNECT_ONE_SHOT)
	if not ResourceLoader.exists("res://streets/street_tile.gd"): return
	var o := Vector3.ZERO
	if main.get("origin") != null: o = Vector3(main.origin[0], main.origin[1], main.origin[2])
	load("res://streets/street_tile.gd").claim(node, tile, o, _hash())

func _tile_out(node: Node, tile: Vector2i) -> void:
	if _held.get(tile) != node: return   # queue_free of the old lod arrives after the new tile has claimed
	_held.erase(tile)
	var sw = _hash()
	if ResourceLoader.exists("res://streets/street_tile.gd"):
		var st = load("res://streets/street_tile.gd")
		st.release(tile)
		if sw: sw.remove(st.solid_key(tile))
	elif sw:
		sw.remove(tile)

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
