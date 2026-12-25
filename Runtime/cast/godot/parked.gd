class_name CastParked extends Node3D
## Cars at the kerb, in the bays the world has painted (cast.p9ca), with rt/vehicle's traffic scenes. The same bay holds the same car for hours.
const REACH := 120.0
const KINDS := ["sedan", "sedan", "sedan", "suv", "suv", "suv", "hatch", "hatch", "estate", "compact", "suv_large", "van", "exotic_gt"]
var fill := 0.78
var _p := PackedVector3Array(); var _yaw := PackedFloat32Array(); var _cells := {}
var _on := {}; var _spare := {}; var _wait := 0.0
var _scenes := {}

func _ready() -> void:
	for k: String in KINDS: if not _scenes.has(k) and ResourceLoader.exists("res://vehicle/traffic/%s.tscn" % k): _scenes[k] = load("res://vehicle/traffic/%s.tscn" % k)

func open(dir: String) -> void:
	for i: int in _on.keys(): _drop(i)
	var d := CastStore.read(dir.path_join("cast.p9ca")); _cells = {}; _p = []; _wait = 0.0
	if d.is_empty(): return
	_p = CastStore.vec3(d.bay_p); _yaw = d.bay_yaw
	for i in _p.size(): _cells.get_or_add(Vector2i(floori(_p[i].x / 64.0), floori(_p[i].z / 64.0)), []).append(i)

func _drop(i: int) -> void:
	var n: Node3D = _on[i]; n.hide(); _spare.get_or_add(n.get_meta("kind"), []).append(n); _on.erase(i)

## No parked cars within r metres of p on the given side of the way (a scene needs the room), until the car has gone.
var _out: Array = []
func keep_out(p: Vector3, r: float, d: Vector3, _side: float) -> void:
	_out = [p, r, d]
	for i: int in _on.keys(): if _blocked(i): _drop(i)
func _blocked(i: int) -> bool:
	if _out.is_empty(): return false
	var v := _p[i] - (_out[0] as Vector3); var d: Vector3 = _out[2]
	return absf(v.x * d.x + v.z * d.z) < _out[1] and absf(v.x * -d.z + v.z * d.x) < 4.5

func step(delta: float, ctx: Dictionary) -> void:
	if _scenes.is_empty(): return
	_wait -= delta; var car := Vector3(ctx.x, 0.0, ctx.z)
	if not _out.is_empty() and Vector2(_out[0].x - car.x, _out[0].z - car.z).length() > 220.0: _out = []
	var o := Vector3(ctx.origin[0], ctx.origin[1], ctx.origin[2])
	if _wait <= 0.0:
		_wait = 0.4; var c := Vector2i(floori(car.x / 64.0), floori(car.z / 64.0)); var made := 0
		for i: int in _on.keys(): if Vector2(_p[i].x - car.x, _p[i].z - car.z).length() > REACH + 15.0: _drop(i)
		for x in range(-2, 3):
			for y in range(-2, 3):
				for i: int in _cells.get(c + Vector2i(x, y), []):
					if _on.has(i) or _blocked(i) or Vector2(_p[i].x - car.x, _p[i].z - car.z).length() > REACH: continue
					var h := hash([i, int(ctx.hour / 5.0), 992])
					if (h % 1000) * 0.001 > fill: continue
					var k: String = KINDS[(h >> 10) % KINDS.size()]
					if not _scenes.has(k): continue
					var free: Array = _spare.get_or_add(k, []); var n: Node3D
					if not free.is_empty(): n = free.pop_back()
					elif made < 3 or ctx.cut: n = (_scenes[k] as PackedScene).instantiate(); n.set_meta("kind", k); add_child(n); made += 1
					else: _wait = 0.0; continue
					n.set_meta("bay", i); n.set_meta("id", h & 0x7fffffff); n.show(); _on[i] = n
					n.drive({"id": h & 0x7fffffff, "seed": h, "speed": 0.0, "steer": ((h >> 4) % 7 - 3) * 0.03, "wetness": ctx.wetness}, 0.0)
	for i: int in _on:
		var n: Node3D = _on[i]; var h: int = n.get_meta("id"); n.position = _p[i] - o + Vector3(cos(_yaw[i]), 0.0, -sin(_yaw[i])) * (((h >> 3) % 9) - 4) * 0.03; n.rotation.y = _yaw[i] + ((h >> 6) % 5 - 2) * 0.008
