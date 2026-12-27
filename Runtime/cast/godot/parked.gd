class_name CastParked extends Node3D
## Cars at the kerb, in the bays the world has painted (cast.p9ca: the true height of the drawn road in the middle of every bay), with rt/vehicle's traffic scenes.
## Where the director knows a bay it decides who stands there, so a car that pulls out or in is the same car; height and lean always come from the ground of the bay itself,
## never from the lane beside it. A bay changes only out of sight or when a driver changes it.
const Busy = preload("res://director/busy.gd")
const REACH := 230.0                   # beyond it a car is 20 points wide on the Mac's screen, and hazy
const SIGHT := 200.0                   # nearer than this and inside the lens nothing appears by itself
const KINDS := ["sedan", "sedan", "sedan", "suv", "suv", "suv", "hatch", "hatch", "estate", "compact", "suv_large", "van"]
const EXTRA := ["exotic_gt", "exotic_mid", "exotic_open", "classic", "offroad", "scooter", "motorcycle", "delivery_van"]
const BOX := {"compact": Vector2(1.8, 4.1), "hatch": Vector2(1.8, 4.3), "sedan": Vector2(1.85, 4.8), "estate": Vector2(1.85, 4.8), "suv": Vector2(1.9, 4.7), "suv_large": Vector2(2.0, 5.4), "van": Vector2(2.05, 6.0), "exotic_gt": Vector2(2.15, 4.8), "exotic_mid": Vector2(2.2, 4.6), "exotic_open": Vector2(2.25, 5.45), "classic": Vector2(2.1, 5.65), "offroad": Vector2(2.15, 5.4), "delivery_van": Vector2(2.2, 6.6)}
const TWO := ["scooter", "motorcycle"]; const LEAN := 0.16          # nobody sits on a parked bike: it leans on its side stand (vehicles.py LEAN is the same angle), the bar turned to the left
var fill := 0.78                       # bays the director does not know: car parks, courts
var most := 84                         # bays in use at once, the nearest win; far cars are one coarse mesh each
var _p := PackedVector3Array(); var _yaw := PackedFloat32Array(); var _tilt := PackedVector2Array(); var _cells := {}
var _on := {}; var _spare := {}; var _wait := 0.0
var _scenes := {}
var _key := {}                         # bay -> [road, space] in the director's list, or [-1, -1]
var _look := {}                        # bay -> [kind, seed] now standing there
var _more := {}                        # bay -> the other scooters of a rank, or nothing
var _placed := Vector3(1e9, 0, 0)      # origin the nodes were set for
var _skip := {}                        # a bay that stands in the driven lane: not drawn, and not tried again
var _nudge := {}                       # world shift so the mesh matches a solid that was moved off the lane

func _ready() -> void:
	for k: String in KINDS + EXTRA: if not _scenes.has(k) and ResourceLoader.exists("res://vehicle/traffic/%s.tscn" % k): _scenes[k] = load("res://vehicle/traffic/%s.tscn" % k)

func open(dir: String) -> void:
	for i: int in _on.keys(): _drop(i)
	_skip = {}; _nudge = {}; _key = {}; _look = {}; _owner = {}; _room = {}
	var d := CastStore.read(dir.path_join("cast.p9ca")); _cells = {}; _p = []; _wait = 0.0
	if not d.is_empty(): bays(CastStore.vec3(d.bay_p), d.bay_yaw, d.get("bay_tilt", PackedFloat32Array()))

func bays(p: PackedVector3Array, yaw: PackedFloat32Array, tilt := PackedFloat32Array()) -> void:
	_p = p; _yaw = yaw; _cells = {}; _tilt.resize(p.size())
	for i in _p.size(): _cells.get_or_add(Vector2i(floori(_p[i].x / 64.0), floori(_p[i].z / 64.0)), []).append(i)
	for i in _p.size(): _tilt[i] = Vector2(tilt[i * 2], tilt[i * 2 + 1]) if tilt.size() == p.size() * 2 else lean(i)

## (pitch, roll) of the ground under bay i for a world whose cast.p9ca has no measured lean: pitch from the next bays of the row, across the road level.
func lean(i: int) -> Vector2:
	var f := Vector3(-sin(_yaw[i]), 0.0, -cos(_yaw[i])); var c := Vector2i(floori(_p[i].x / 64.0), floori(_p[i].z / 64.0)); var a := 1e9; var b := 1e9; var ya := 0.0; var yb := 0.0
	for x in range(-1, 2):
		for y in range(-1, 2):
			for k: int in _cells.get(c + Vector2i(x, y), []):
				var v := _p[k] - _p[i]; var s := v.dot(f)
				if k == i or absf(v.x * f.z - v.z * f.x) > 0.6 or absf(s) > 14.5: continue
				if s > 0.0 and s < a: a = s; ya = v.y
				elif s < 0.0 and -s < b: b = -s; yb = v.y
	if a > 1e8 and b > 1e8: return Vector2.ZERO
	if a > 1e8: a = 0.0; ya = 0.0
	if b > 1e8: b = 0.0; yb = 0.0
	return Vector2(atan(clampf((ya - yb) / (a + b), -0.12, 0.12)), 0.0)

## Where a car stands in bay i: in the world, not from the origin. h: its number, for the small faults drivers make.
func stand(i: int, h: int, half := 0.95, left := false) -> Transform3D:
	var side := -1.0 if left else 1.0; var yaw := _yaw[i]; var f := Vector3(-sin(yaw), 0.0, -cos(yaw)); var r := Vector3(cos(yaw), 0.0, -sin(yaw)) * side; var t := _tilt[i]
	var along := ((h >> 3) % 11 - 5) * 0.09; var out := clampf(((h >> 7) % 9 - 3) * 0.03, -0.12, maxf(0.0, 1.05 - half)); var turn := ((h >> 11) % 7 - 3) * 0.006 * side
	var at := _p[i] + f * along + r * out; at.y += along * tan(t.x) + out * side * tan(t.y)
	return Transform3D(Basis.from_euler(Vector3(t.x, yaw - turn, t.y)), at)

func _drop(i: int) -> void:
	for n: Node3D in [_on[i]] + _more.get(i, []): n.hide(); _spare.get_or_add(n.get_meta("kind"), []).append(n)
	_on.erase(i); _more.erase(i); _look.erase(i)
	var sw = _hash()
	if sw: sw.remove("park%d" % i)          # a kerb car is a static solid; a sim car with park > 0 is swept on its own and is not one of these

## No parked cars within r metres of p on the given side of the way (a scene needs the room), until the car has gone.
var _out: Array = []
func keep_out(p: Vector3, r: float, d: Vector3, _side: float) -> void:
	_out = [p, r, d]
	for i: int in _on.keys(): if _blocked(i): _drop(i)
var held := {}                          # bays an event uses (street.gd): bay -> true
func hold(i: int) -> void:
	held[i] = true; if _on.has(i): _drop(i)
func _blocked(i: int) -> bool:
	if held.has(i): return true
	if _out.is_empty(): return false
	var v := _p[i] - (_out[0] as Vector3); var d: Vector3 = _out[2]
	return absf(v.x * d.x + v.z * d.z) < _out[1] and absf(v.x * -d.z + v.z * d.x) < 4.5

## The director's space that is this painted bay, found once: [road, space], [-1, -1] for a bay beside no driven road.
func _space(i: int, sim) -> Array:
	if _key.has(i): return _key[i]
	var best := 3.4; var out := [-1, -1]; var g = sim.g; var room := 9.0; var here := Vector2(_p[i].x, _p[i].z)
	for e: int in g.edges_near(_p[i].x, _p[i].z, 14.0):
		var l: int = g.edge_lane0[e]
		for k in range(l, l + g.edge_lanes[e]):                 # how near the traffic passes
			for u in g.lane_pn[k] - 1:
				var a: int = g.lane_p0[k] + u
				if absf(g.py[a] - _p[i].y) < 2.5: room = minf(room, here.distance_to(Geometry2D.get_closest_point_to_segment(here, Vector2(g.px[a], g.pz[a]), Vector2(g.px[a + 1], g.pz[a + 1]))))
		for n: int in sim.spaces(e):
			var s: float = clampf(sim.space_s(e, n) - 2.4, 0.0, g.lane_len[l]); var q: Vector3 = g.pos(l, s); var t: Vector2 = g.dir(l, s); q += Vector3(-t.y, 0.0, t.x) * sim.kerb_off(e, n) * (-1.0 if g.left else 1.0)
			var far := Vector2(q.x - _p[i].x, q.z - _p[i].z).length()
			if far < best and absf(q.y - _p[i].y) < 2.5: best = far; out = [e, n]
	for e: int in g.edges_near(_p[i].x, _p[i].z, 120.0):       # and in the turns, some of them a hundred metres long; the tail of a bus swings out there by half a metre
		for k in range(g.edge_lane0[e], g.edge_lane0[e] + g.edge_lanes[e]):
			for c in range(g.lane_conn0[k], g.lane_conn0[k + 1]):
				var a: int = g.lane_p0[g.nl + c]; var z: int = a + g.lane_pn[g.nl + c] - 1
				if here.distance_to(Vector2(g.px[a], g.pz[a])) + here.distance_to(Vector2(g.px[z], g.pz[z])) > g.lane_len[g.nl + c] + 8.0: continue
				for u in range(a, z):
					if absf(g.py[u] - _p[i].y) < 2.5: room = minf(room, here.distance_to(Geometry2D.get_closest_point_to_segment(here, Vector2(g.px[u], g.pz[u]), Vector2(g.px[u + 1], g.pz[u + 1]))) - 0.4)
	_room[i] = room
	if out[0] >= 0:                                            # one space of the director, one bay: two bays beside it both showed its car, the same one twice and half in each other
		var k := int(out[0]) * 256 + int(out[1])
		if _owner.has(k) and _owner[k][0] != i:
			if _owner[k][1] <= best: out = [-2, -2]
			else: _key[_owner[k][0]] = [-2, -2]; _owner[k] = [i, best]
		else: _owner[k] = [i, best]
	_key[i] = out; return out
var _owner := {}                       # the director's space -> [bay, metres between the two]
var _room := {}                        # bay -> metres from its middle to the nearest lane
const PASS := 1.35                     # half a bus and a hand's breadth

## Is there room for this car in bay i beside the traffic and the cars that stand already? Bays of two streets overlap at corners.
func _fits(i: int, kind: String, seed_: int, left: bool) -> bool:
	var box: Vector2 = Vector2(2.2, 1.6) if kind == "scooter" else Vector2(0.9, 2.2) if kind in TWO else BOX.get(kind, Vector2(1.85, 4.8))
	if _room.get(i, 9.0) < box.x * 0.5 + PASS: return false
	var t := stand(i, seed_, box.x * 0.5, left); var a := Vector2(t.origin.x, t.origin.z); var h := Vector2(-t.basis.z.x, -t.basis.z.z).normalized(); var c := Vector2i(floori(_p[i].x / 64.0), floori(_p[i].z / 64.0))
	for x in range(-1, 2):
		for y in range(-1, 2):
			for k: int in _cells.get(c + Vector2i(x, y), []):
				if k == i or not _on.has(k) or _p[k].distance_squared_to(_p[i]) > 60.0: continue
				var o: Transform3D = (_on[k] as Node3D).transform; var kk := String(_on[k].get_meta("kind")); var b: Vector2 = Vector2(2.2, 1.6 * (1 + _more.get(k, []).size())) if kk == "scooter" else Vector2(0.9, 2.2) if kk in TWO else BOX.get(kk, Vector2(1.85, 4.8))
				if CastEvents.apart(a, h, box.y, box.x, Vector2(o.origin.x + _placed.x, o.origin.z + _placed.z), Vector2(-o.basis.z.x, -o.basis.z.z).normalized(), b.y, b.x) < -0.05: return false
	return true

## Who should stand in bay i: [kind, seed, a driver did it just now], or [] when it is free.
func _want(i: int, ctx: Dictionary, sim) -> Array:
	var k: Array = _space(i, sim) if sim else [-1, -1]; var slot := int(ctx.hour / 3.0)
	if k[0] == -2: return []
	if k[0] < 0:
		var h := hash([i, slot, 992]) & 0x7fffffff
		if (h % 1000) * 0.001 <= fill: return [Busy.pick_kind(((h >> 10) % 1000) * 0.001) if Busy.life else KINDS[(h >> 10) % KINDS.size()], h, false]
		return ["scooter", h, false] if Busy.life and (h >> 21) % 3 == 0 and _town(ctx) else []
	var set_ = sim.kerb.get(int(k[0]) * 256 + int(k[1])); var fresh: bool = set_ != null and sim.now - float(set_[3]) < 7200.0
	if sim.taken(k[0], k[1]):
		var q: Array = sim.parked_look(k[0], k[1]); return [q[0], q[1], fresh]
	if fresh or not Busy.life or not _town(ctx): return [] if not fresh else ["", 0, true]
	# A single gap between two standing cars is never used by the traffic (it needs two free spaces), so it holds what really fills such gaps.
	var n: int = k[1]
	if n < 1 or n >= sim.spaces(k[0]) - 1 or not sim.taken(k[0], n - 1) or not sim.taken(k[0], n + 1): return []
	var h := hash([k[0], n, slot, 77]) & 0x7fffffff; var kind: String = Busy.gap(h, ctx.hour)
	if kind == "" or sim.kerb.size() > 1300: return []
	sim.kerb[int(k[0]) * 256 + n] = [true, kind, h, sim.now, -1]       # the neighbours must know, or one pulls out through it
	return [kind, h, false]

## Does a car whose middle goes over p drive through the bays?
func on_bay(p: Vector3, r := 2.0) -> bool:
	for x in range(floori((p.x - r) / 64.0), floori((p.x + r) / 64.0) + 1):
		for y in range(floori((p.z - r) / 64.0), floori((p.z + r) / 64.0) + 1):
			for i: int in _cells.get(Vector2i(x, y), []): if absf(_p[i].x - p.x) < r and absf(_p[i].z - p.z) < r and absf(_p[i].y - p.y) < 2.5: return true
	return false

func _town(ctx: Dictionary) -> bool: return ctx.get("slug", "miami") == "miami"

func _take(kind: String, made: Array, cut: bool) -> Node3D:
	var free: Array = _spare.get_or_add(kind, [])
	if not free.is_empty(): return free.pop_back()
	if made[0] >= 3 and not cut: return null
	var n: Node3D = (_scenes[kind] as PackedScene).instantiate(); n.set_meta("kind", kind); add_child(n); made[0] += 1; return n

func step(_delta: float, ctx: Dictionary) -> void:
	if _scenes.is_empty() or _p.is_empty(): return
	_wait -= _delta; var car := Vector3(ctx.x, 0.0, ctx.z); var o := Vector3(ctx.origin[0], ctx.origin[1], ctx.origin[2]); var cut: bool = ctx.get("cut", false)
	if not _out.is_empty() and Vector2(_out[0].x - car.x, _out[0].z - car.z).length() > 260.0: _out = []
	if o != _placed:
		_placed = o
		for i: int in _on: _pose(i, ctx)
	var sim_ = ctx.core.sim if ctx.get("core") != null else null
	if sim_ != null and int(sim_.stat.left_parking) + int(sim_.stat.parked) != _went: _went = int(sim_.stat.left_parking) + int(sim_.stat.parked); _wait = 0.0      # one pulled out or in: at once, not up to 0.4 s later, or it stands there and drives off at the same time
	if _wait <= 0.0 or cut: _wait = 0.4; _renew(car, ctx, cut)

func _renew(car: Vector3, ctx: Dictionary, cut: bool) -> void:
	var core = ctx.get("core"); var sim = core.sim if core != null else null; var made := [0]; var near := []; var fwd: Vector2 = ctx.fwd; var c := Vector2i(floori(car.x / 64.0), floori(car.z / 64.0)); var span := ceili(REACH / 64.0)
	for x in range(-span, span + 1):
		for y in range(-span, span + 1):
			for i: int in _cells.get(c + Vector2i(x, y), []):
				var v := Vector2(_p[i].x - car.x, _p[i].z - car.z); var f := v.dot(fwd); var r := v.length()
				if r > REACH or f < -45.0 or _skip.has(i) or _blocked(i): continue
				near.append([r + (60.0 if f < -12.0 else 0.0) + maxf(absf(v.dot(fwd.orthogonal())) - 14.0, 0.0) * 1.5, i, r < SIGHT and f > r * 0.80])      # last: inside the lens
	near.sort_custom(func(p: Array, q: Array) -> bool: return p[0] < q[0]); var keep := {}; var used := 0
	for q: Array in near:
		var i: int = q[1]
		if used >= most and not _on.has(i): continue
		var who := _want(i, ctx, sim); var driver: bool = not who.is_empty() and who[2]
		if _on.has(i):
			used += 1; keep[i] = true; var is_: Array = _look[i]
			if not who.is_empty() and who[0] == is_[0] and who[1] == is_[1]: continue
			if q[2] and not driver and not cut: continue                          # one that is in view stays until a driver takes it
			_drop(i)
		if who.is_empty() or who[0] == "": continue
		if q[2] and not driver and not cut and not _new: continue                    # and none appears in view
		var kind: String = who[0] if _scenes.has(who[0]) else "sedan"
		if not _scenes.has(kind) or not _fits(i, kind, int(who[1]), ctx.get("left_hand", false)): continue
		var n := _take(kind, made, cut)
		if n == null: _wait = 0.05; continue
		keep[i] = true; used += 1; _on[i] = n; _look[i] = [who[0], who[1]]
		var solid := _body(i, kind, ctx.get("left_hand", false))
		if solid.get("dropped", false): _drop(i); _skip[i] = true; continue
		_nudge[i] = Vector3(float(solid.get("x", _p[i].x)) - _p[i].x, 0.0, float(solid.get("z", _p[i].z)) - _p[i].z) if solid.get("moved", false) else Vector3.ZERO
		if kind == "scooter" and Busy.life:
			var rank := []
			for k in 1 + (int(who[1]) >> 5) % 3: var m := _take("scooter", made, true); rank.append(m)
			_more[i] = rank
		var all: Array = [n] + _more.get(i, [])
		for k in all.size():
			var s: int = int(who[1]) + k * 7919; all[k].set_meta("id", s); all[k].show()
			all[k].drive({"id": s, "seed": s, "speed": 0.0, "steer": ((s >> 4) % 9 - 4) * 0.05 if not kind in TWO else 0.30 + ((s >> 4) % 9) * 0.03, "wetness": ctx.wetness, "occupied": false}, 0.0)
		_pose(i, ctx)
	for i: int in _on.keys(): if not keep.has(i): _drop(i)
	_new = false
var _went := 0
var _new := true                       # the first look after a start: the street is already full

func _pose(i: int, ctx: Dictionary) -> void:
	var left: bool = ctx.get("left_hand", false); var h: int = _look[i][1]; var kind := String(_on[i].get_meta("kind")); var t := stand(i, h, (BOX[kind] as Vector2).x * 0.5 if BOX.has(kind) else 0.95, left)
	t.origin += _nudge.get(i, Vector3.ZERO) - _placed; var all: Array = [_on[i]] + _more.get(i, [])
	if _more.has(i):                       # a rank of scooters, noses to the kerb
		var f := -t.basis.z
		for k in all.size(): var b := t.basis.rotated(Vector3.UP, (1.0 if left else -1.0) * (1.15 + ((h >> (3 + k)) % 5 - 2) * 0.05)); all[k].transform = Transform3D(b, t.origin + f * ((k - (all.size() - 1) * 0.5) * 1.05))
	else: _on[i].transform = t
	if kind in TWO: for n: Node3D in all: n.basis = n.basis * Basis(Vector3.BACK, LEAN)

func _hash():
	if not ResourceLoader.exists("res://director/solids.gd"): return null
	return load("res://director/solids.gd").get("world")

## World metres. Length runs along local Z; the box is centred, so which way the nose points does not move the solid.
func _body(i: int, k: String, left: bool) -> Dictionary:
	var sw = _hash()
	if sw == null or not sw.has_method("later"): return {}
	var box: Vector2 = Vector2(1.6, 2.4) if k in TWO else BOX.get(k, Vector2(1.85, 4.8)); var v = sw.later("parked", stand(i, _look[i][1], box.x * 0.5, left), Vector3(box.x, 1.45, box.y), "park%d" % i)      # where it is drawn
	return v if v is Dictionary else {}
