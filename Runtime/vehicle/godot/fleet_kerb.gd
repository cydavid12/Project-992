class_name FleetKerb extends Node3D
## Service vehicles at the kerb, in bays the world has painted for parking: road works, a police stop, an ambulance or fire engine at an address, recovery truck, bin lorry, sweeper.
## Nothing stands in a lane and the simulation knows nothing of it. The same place and part of the day gives the same scene. The bays are taken from CastParked (`reserved`).
const SHARE := 0.07                     # of the 64 m squares that have bays
## name: [bays in a row, weight, from hour, to hour]
const SCENES := {"works": [4, 5.0, 0, 24], "police_stop": [3, 3.0, 0, 24], "ambulance": [2, 1.5, 0, 24], "fire": [4, 0.7, 0, 24], "tow": [2, 2.0, 7, 24], "bins": [2, 3.0, 5, 14], "sweeper": [2, 2.0, 3, 8], "crew": [2, 1.5, 7, 17]}
const NEEDS := {"works": ["works_site"], "police_stop": ["police"], "ambulance": ["ambulance"], "fire": ["fire_engine", "ambulance"], "tow": ["tow_truck"], "bins": ["bin_lorry"], "sweeper": ["street_sweeper"], "crew": ["works_truck"]}
const APPEAR := 150.0; const LEAVE := 190.0
var parked: Node3D
var on := {}                            # square -> {name, nodes, bays}
var _nothing := {}                      # square -> part of the day in which it has no scene
var _wait := 0.0

func clear() -> void:
	for c: Vector2i in on.keys(): _end(c)
	_nothing.clear()

static func pick(cell: Vector2i, part: int, hour: float) -> String:
	var h := absi(hash([cell, part, 119]))
	if float(h % 10000) * 0.0001 >= SHARE: return ""
	var sum := 0.0; for n: String in SCENES: if hour >= SCENES[n][2] and hour < SCENES[n][3]: sum += SCENES[n][1]
	var u := float((h / 10000) % 10000) * 0.0001 * sum
	for n: String in SCENES:
		if hour < SCENES[n][2] or hour >= SCENES[n][3]: continue
		u -= SCENES[n][1]; if u < 0.0: return n
	return "works"

## A row of n bays one behind the other that starts in this square, first the hindmost; empty when there is none. p: places, yaw: headings, cells: square -> bays.
static func row(cell: Vector2i, n: int, p: PackedVector3Array, yaw: PackedFloat32Array, cells: Dictionary) -> PackedInt32Array:
	for first: int in cells.get(cell, []):
		var out := PackedInt32Array([first]); var f := Vector3(-sin(yaw[first]), 0, -cos(yaw[first]))
		while out.size() < n:
			var a := p[out[-1]]; var hit := -1; var c := Vector2i(floori(a.x / 64.0), floori(a.z / 64.0))
			for x in range(-1, 2):
				for y in range(-1, 2):
					for j: int in cells.get(c + Vector2i(x, y), []):
						var v := p[j] - a; var along := v.dot(f); if along > 4.5 and along < 8.5 and absf(v.x * -f.z + v.z * f.x) < 0.5 and absf(v.y) < 0.5 and absf(angle_difference(yaw[j], yaw[first])) < 0.12: hit = j
			if hit < 0: break
			out.append(hit)
		if out.size() == n: return out
	return PackedInt32Array()

func step(delta: float, ctx: Dictionary) -> void:
	if parked == null or parked._p.is_empty(): return
	_wait -= delta; var here := Vector2(ctx.x, ctx.z)
	if _wait <= 0.0:
		_wait = 0.5; var part := int(float(ctx.hour) / 4.0); var c := Vector2i(floori(here.x / 64.0), floori(here.y / 64.0))
		for k: Vector2i in on.keys(): if (on[k].at as Vector2).distance_to(here) > LEAVE: _end(k)
		if _nothing.size() > 400: _nothing.clear()
		for x in range(-2, 3):
			for y in range(-2, 3):
				var k := c + Vector2i(x, y)
				if on.has(k) or _nothing.get(k, -1) == part or not parked._cells.has(k): continue
				if on.size() >= 3 or not _begin(k, part, ctx, here): break
	var o := Vector3(ctx.origin[0], ctx.origin[1], ctx.origin[2])
	for s: Dictionary in on.values():
		for q: Dictionary in s.nodes:
			var n: Node3D = q.n; n.position = (q.p as Vector3) - o; n.drive(q.s.merged({"speed": 0.0, "night": ctx.night, "wetness": ctx.wetness}), delta)

## False: this square must be asked again (something is still being read from disk).
func _begin(k: Vector2i, part: int, ctx: Dictionary, here: Vector2) -> bool:
	var name_ := pick(k, part, ctx.hour)
	if name_ == "": _nothing[k] = part; return true
	for n: String in NEEDS[name_]: if not FleetCar.ready_for(n): return ResourceLoader.exists("res://vehicle/assets/traffic/%s_marks.glb" % n) == false
	var r := row(k, SCENES[name_][0], parked._p, parked._yaw, parked._cells)
	if r.is_empty(): _nothing[k] = part; return true
	var a: Vector3 = parked._p[r[0]]; var b: Vector3 = parked._p[r[-1]]; var mid := (a + b) * 0.5; var d := Vector2(mid.x, mid.z) - here
	if not ctx.get("cut", false) and d.length() < 70.0 and d.dot(ctx.fwd) > -8.0: _nothing[k] = part; return true          # never in front of our eyes
	if d.length() > APPEAR: return true
	var s := {"name": name_, "nodes": [], "bays": r, "at": Vector2(mid.x, mid.z)}; on[k] = s; var h := absi(hash([k, part])); var f := (b - a).normalized()
	for i in r: parked.reserve(i)
	match name_:
		"works": _stand(s, "works_site", mid, f, h, {})
		"police_stop":
			_stand(s, "police" if h % 2 else "police_car", a, f, h, {"call": 2 if h % 5 == 0 else 3}); _stand(s, "sedan" if h % 3 else "suv", a + f * 8.6, f, h + 7, {"occupied": true, "brake": 0.0, "indicator": 1})
		"ambulance": _stand(s, "ambulance", mid, f, h, {"call": 3, "indicator": 2})
		"fire": _stand(s, "fire_engine", b - f * 3.6, f, h, {"call": 3, "indicator": 2}); _stand(s, "ambulance", a + f * 1.0, f, h + 1, {"call": 3})
		"tow": _stand(s, "tow_truck", mid, f, h, {"call": 1, "indicator": 2})
		"bins": _stand(s, "bin_lorry", mid, f, h, {"call": 1, "indicator": 2, "brake": 1.0})
		"sweeper": _stand(s, "street_sweeper", mid, f, h, {"call": 1})
		"crew": _stand(s, "works_truck", mid, f, h, {"call": 1})
	return true

func _stand(s: Dictionary, kind: String, p: Vector3, f: Vector3, id: int, state: Dictionary) -> void:
	var n: TrafficCar = FleetCar.make(kind) if FleetCar.has(kind) else TrafficCar.new()
	if not FleetCar.has(kind): n.kinds = PackedStringArray([kind])
	add_child(n); n.rotation = Vector3(asin(clampf(f.y, -0.15, 0.15)), atan2(-f.x, -f.z), 0.0); s.nodes.append({"n": n, "p": p, "s": state.merged({"id": id & 0x7fffffff, "seed": id})})

func _end(k: Vector2i) -> void:
	for q: Dictionary in on[k].nodes: (q.n as Node).queue_free()
	for i: int in on[k].bays: parked.release(i)
	on.erase(k)
