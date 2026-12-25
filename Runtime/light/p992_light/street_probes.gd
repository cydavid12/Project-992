class_name P992StreetProbes
extends Node3D
## Bounce light and reflections of the street: a chain of reflection probes that travels along the route.
## Chosen by test against a path tracer (see API.md, "Global light"). One probe is drawn at a time, far ahead, and cross-faded, so nothing pops.
## Call update() every frame, shift() when the world origin moves, cut() after a jump.

@export var spacing := 30.0          ## metres between probes
@export var ahead := 6               ## stations in front of the car
@export var behind := 1
@export var width := 64.0            ## covers the facades on both sides
@export var height := 4.0            ## of the capture point above the road
@export var hide_layers := 2         ## render layers left out (car and traffic)
@export var refresh_s := 20.0        ## a probe older than this is redrawn when nothing else waits (standing at a red light)

const BLEND := 9.0
const COOK_FRAMES := 10              # six faces, then the blurred copies

var _live := {}                      # station -> {p, age, fade}
var _old: Array = []                 # fading out: {p, fade}
var _free: Array[ReflectionProbe] = []
var _cook := {}                      # {p, station, wait}
var _path := PackedVector3Array()    # one point per station, station index = _first + i
var _first := 0
var _travel := 0.0
var _last := Vector3.INF

func _make() -> ReflectionProbe:
	var r := ReflectionProbe.new()
	r.size = Vector3(width, 110.0, spacing + 2.0 * BLEND + 6.0)
	r.blend_distance = BLEND
	r.max_distance = 220.0
	r.mesh_lod_threshold = 4.0
	r.enable_shadows = true          # without sun shadows the bounce is too strong in canyons
	r.ambient_mode = ReflectionProbe.AMBIENT_ENVIRONMENT
	r.cull_mask = 0xFFFFF & ~hide_layers & ~P992Light.LAYER_EYE
	r.update_mode = ReflectionProbe.UPDATE_ONCE
	r.intensity = 0.001
	add_child(r)
	return r

func cut() -> void:
	for s in _live: _free.append(_live[s].p)
	for o in _old: _free.append(o.p)
	if not _cook.is_empty(): _free.append(_cook.p)
	for r in _free: r.visible = false
	_live.clear(); _old.clear(); _cook = {}
	_last = Vector3.INF

func shift(d: Vector3) -> void:
	for c in get_children(): c.position += d
	if _last != Vector3.INF: _last += d

## car: position now (drawing space). route: points ahead in drawing space, near to far (about every 10 m or finer is best).
func update(car: Vector3, route: PackedVector3Array, dt: float) -> void:
	if _last == Vector3.INF: _travel = 0.0
	else: _travel += minf(car.distance_to(_last), 60.0)
	_last = car
	# Stations are fixed marks on the driven line, so a probe stays where it was drawn.
	var here := int(floor(_travel / spacing))
	for s in _live.keys():
		if s < here - behind:
			_old.append({"p": _live[s].p, "fade": 1.0}); _live.erase(s)
	if _cook.is_empty():
		var want := -999999
		for s in range(here, here + ahead + 1):
			if not _live.has(s): want = s; break
		if want == -999999:
			var oldest := refresh_s
			for s in _live:
				if _live[s].age > oldest and s >= here: oldest = _live[s].age; want = s
		if want != -999999:
			var at := _point(car, route, want * spacing - _travel)
			if at[2]:
				var p: ReflectionProbe = _free.pop_back() if not _free.is_empty() else _make()
				p.visible = true
				p.intensity = 0.001
				p.position = at[0] + Vector3.UP * height
				if absf(at[1].x) + absf(at[1].z) > 0.01: p.basis = Basis.looking_at(Vector3(at[1].x, 0, at[1].z).normalized())
				_cook = {"p": p, "station": want, "wait": COOK_FRAMES}
	else:
		_cook.wait -= 1
		if _cook.wait <= 0:
			if _live.has(_cook.station): _old.append({"p": _live[_cook.station].p, "fade": 1.0, "hold": 0.6})
			_live[_cook.station] = {"p": _cook.p, "age": 0.0, "fade": 0.0}
			_cook = {}
	for s in _live:
		var e: Dictionary = _live[s]
		e.age += dt
		e.fade = minf(1.0, e.fade + dt / 0.6)
		e.p.intensity = maxf(e.fade, 0.001)
	for o in _old.duplicate():
		if o.get("hold", 0.0) > 0.0: o.hold -= dt; continue
		o.fade -= dt / 0.6
		o.p.intensity = maxf(o.fade, 0.001)
		if o.fade <= 0.0:
			o.p.visible = false
			_free.append(o.p); _old.erase(o)

func _point(car: Vector3, route: PackedVector3Array, d: float) -> Array:
	var a := car
	var left := d
	var dir := (route[0] - car) if route.size() > 0 else Vector3.FORWARD
	if d <= 0.0: return [car + dir.normalized() * d, dir, true]
	for q in route:
		var l := a.distance_to(q)
		if l > 0.01:
			dir = q - a
			if left <= l: return [a + dir * (left / l), dir, true]
			left -= l
		a = q
	return [a, dir, false]

## True once every wanted station is lit (for tests and stills).
func settled() -> bool:
	if not _cook.is_empty() or _live.size() < ahead + 1: return false
	for s in _live: if _live[s].fade < 1.0: return false
	return true
