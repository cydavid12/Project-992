class_name Cast extends Node3D
## Everything alive beside the traffic: people, parked cars, special moments, small life. Add it as a child of the app's main node: it reads main's director, origin, camera,
## clock and weather after main has placed them, once per frame. Nothing here moves the Porsche or the traffic.
var main: Node
var people := CastPeople.new()
var parked := CastParked.new()
var density := {"battery": 0.45, "balanced": 0.8, "high": 1.0, "ultra": 1.15}
var _world := ""
var _slug := ""
var _elapsed := -1.0
var ctx := {}

func _init() -> void:
	name = "Cast"
	for n: Node3D in [people, parked]: add_child(n)

func _ready() -> void:
	if main == null: main = get_parent()

func _process(_d: float) -> void:
	if main == null or main.get("director") == null: return
	var delta: float = 0.0 if _elapsed < 0.0 else clampf(main.elapsed - _elapsed, 0.0, 0.25); _elapsed = main.elapsed
	var src: Object = main.tiles.source; var dir: String = src.dir if src is WorldSource else ""; var cut := false
	if dir != _world or main.slug != _slug: _world = dir; _slug = main.slug; people.open(dir, int(main.opt.num("seed", 992))); parked.open(dir); cut = true
	var e: Dictionary = main.director.ego(); var w: Dictionary = main.weather_fixed if not main.weather_fixed.is_empty() else main.director.weather(); var c: Dictionary = main._clock()
	ctx = {"slug": _slug, "x": e.x, "y": e.y, "z": e.z, "yaw": e.yaw, "speed": e.speed, "fwd": Vector2(-sin(e.yaw), -cos(e.yaw)), "origin": main.origin, "eye": main.cam.global_position, "hour": float(c.second_of_day) / 3600.0, "rain": float(w.get("rain", 0.0)), "wetness": float(w.get("wetness", 0.0)),
		"night": float(c.night), "temperature": float(w.get("temperature", 22.0)), "cut": cut, "crossings": main.director.people() if main.director.has_method("people") else []}
	people.density = density.get(main.preset_name, 0.8); people.dress(ctx.temperature); people.step(delta, ctx); parked.step(delta, ctx)

func stats() -> Dictionary:
	var near := 1e9
	for i: int in parked._on: near = minf(near, (parked._on[i] as Node3D).position.distance_to(main.cam.global_position))
	return {"walkers": people.walkers.size(), "still": people.still.size(), "season": people.season, "parked": parked._on.size(), "nearest_parked": snappedf(near, 0.1), "x": snappedf(ctx.x, 1.0), "z": snappedf(ctx.z, 1.0), "traffic": main._traffic.size()}
