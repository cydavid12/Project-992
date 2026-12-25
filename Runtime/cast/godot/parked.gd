class_name CastParked extends Node3D
## Cars at the kerb, in the bays the world has painted (cast.p9ca), or the director's parked() list when it has one.
## Scooters and a delivery van fill gaps on the kerb side of that row. Nothing here is moved into a lane.
const Busy = preload("res://director/busy.gd")
const REACH := 120.0
const KINDS := ["sedan", "sedan", "sedan", "suv", "suv", "suv", "hatch", "hatch", "estate", "compact", "suv_large", "van", "exotic_gt"]
var fill := 0.78
var most := 46                         # cars at once: the nearest bays win, car parks behind the houses wait
var _p := PackedVector3Array(); var _yaw := PackedFloat32Array(); var _cells := {}
var _on := {}; var _spare := {}; var _wait := 0.0
var _scenes := {}
var _live := {}                        # director spots, keyed by the stable bay id
var _gap := {}                         # scooters and the van we add; negative ids, kerb side of a gap

func _ready() -> void:
	for k: String in KINDS: if not _scenes.has(k) and ResourceLoader.exists("res://vehicle/traffic/%s.tscn" % k): _scenes[k] = load("res://vehicle/traffic/%s.tscn" % k)
	for k in ["scooter", "motorcycle", "delivery_van"]:
		if not _scenes.has(k) and ResourceLoader.exists("res://vehicle/traffic/%s.tscn" % k): _scenes[k] = load("res://vehicle/traffic/%s.tscn" % k)

func open(dir: String) -> void:
	_clear_all()
	var d := CastStore.read(dir.path_join("cast.p9ca")); _cells = {}; _p = []; _wait = 0.0
	if d.is_empty(): return
	_p = CastStore.vec3(d.bay_p); _yaw = d.bay_yaw
	for i in _p.size(): _cells.get_or_add(Vector2i(floori(_p[i].x / 64.0), floori(_p[i].z / 64.0)), []).append(i)

func _clear_all() -> void:
	for i in _on.keys(): _drop(int(i))
	_live = {}; _gap = {}

func _drop(i: int) -> void:
	var n: Node3D = _on[i]; n.hide(); _spare.get_or_add(n.get_meta("kind"), []).append(n); _on.erase(i); _live.erase(i); _gap.erase(i)

## No parked cars within r metres of p on the given side of the way (a scene needs the room), until the car has gone.
var _out: Array = []
func keep_out(p: Vector3, r: float, d: Vector3, _side: float) -> void:
	_out = [p, r, d]
	for i: int in _on.keys(): if _blocked(i): _drop(i)

func _at(i: int) -> Vector3:
	if _live.has(i): return _live[i].p
	if _gap.has(i): return _gap[i].p
	return _p[i]

func _blocked(i: int) -> bool:
	if _out.is_empty(): return false
	var v := _at(i) - (_out[0] as Vector3); var d: Vector3 = _out[2]
	return absf(v.x * d.x + v.z * d.z) < _out[1] and absf(v.x * -d.z + v.z * d.x) < 4.5

func step(delta: float, ctx: Dictionary) -> void:
	if _scenes.is_empty(): return
	_wait -= delta; var car := Vector3(ctx.x, 0.0, ctx.z)
	if not _out.is_empty() and Vector2(_out[0].x - car.x, _out[0].z - car.z).length() > 220.0: _out = []
	var o := Vector3(ctx.origin[0], ctx.origin[1], ctx.origin[2])
	var director = ctx.get("director")
	if Busy.life and director != null and director.has_method("parked"):
		if _wait <= 0.0:
			_wait = 1.0                                    # the director builds this list for about one ask a second
			var list: Array = director.parked(REACH)
			if not list.is_empty():
				_apply_live(list, ctx, o)
				return
			_clear_all()
			_wait = 0.0
		elif not _live.is_empty():
			_pose_live(o)
			return
	_bays(ctx, car, o)

func _take(kind: String, made: Array, ctx: Dictionary):
	if not _scenes.has(kind): return null
	var free: Array = _spare.get_or_add(kind, [])
	if not free.is_empty(): return free.pop_back()
	if made[0] >= 3 and not ctx.get("cut", false): return null
	var n: Node3D = (_scenes[kind] as PackedScene).instantiate(); n.set_meta("kind", kind); add_child(n); made[0] += 1; return n

func _drive(n: Node3D, h: int, ctx: Dictionary) -> void:
	var st := {"id": h & 0x7fffffff, "seed": h, "speed": 0.0, "steer": ((h >> 4) % 7 - 3) * 0.03, "wetness": ctx.wetness}
	if Busy.life:
		st.dirt = lerpf(0.02, 0.16, float((h >> 8) % 100) / 99.0)   # age is the film the body shader already reads
		st.steer = ((h >> 4) % 7 - 3) * 0.04
	n.drive(st, 0.0)

func _apply_live(list: Array, ctx: Dictionary, o: Vector3) -> void:
	_clear_all()
	var made := [0]
	var rows := []
	for r in list:
		if _on.size() >= most: break
		var h := int(r.seed)
		var kind := String(r.kind)
		if not _scenes.has(kind): kind = "sedan"
		if not _scenes.has(kind): continue
		var n = _take(kind, made, ctx)
		if n == null: _wait = 0.05; break
		var id := int(String(r.id).trim_prefix("p")) if String(r.id).begins_with("p") else h
		n.set_meta("id", h & 0x7fffffff); n.show(); _on[id] = n
		var p := Vector3(float(r.x), float(r.y), float(r.z)); var yaw := float(r.yaw)
		_live[id] = {"p": p, "yaw": yaw, "h": h}
		_drive(n, h, ctx)
		rows.append({"p": p, "yaw": yaw, "kind": kind})
	if Busy.life: _extras(rows, ctx, made)
	_pose_live(o)

## Gaps only. A scooter steps toward the kerb; the van stays on the same line as the cars.
func _extras(rows: Array, ctx: Dictionary, made: Array) -> void:
	if rows.size() < 4: return
	var fwd := Vector3(-sin(rows[0].yaw), 0.0, -cos(rows[0].yaw))
	rows.sort_custom(func(a, b): return a.p.dot(fwd) < b.p.dot(fwd))
	var ego := Vector2(ctx.x, ctx.z)
	var kerb := -1.0 if ctx.get("left_hand", false) else 1.0
	var scooters := 0; var have_van := false
	for r in rows: if String(r.kind) == "delivery_van": have_van = true
	var gid := -1
	for i in rows.size() - 1:
		var a: Dictionary = rows[i]; var b: Dictionary = rows[i + 1]
		var gap: float = b.p.dot(fwd) - a.p.dot(fwd)
		if gap < 6.8: continue
		var mid: Vector3 = (a.p + b.p) * 0.5
		if Vector2(mid.x, mid.z).distance_to(ego) < 6.0: continue
		var yaw := float(a.yaw)
		var right := Vector3(cos(yaw), 0.0, -sin(yaw)) * kerb
		var kind := ""
		var shift := 0.0
		if not have_van and rows.size() >= 8 and gap > 11.0 and _scenes.has("delivery_van"):
			kind = "delivery_van"; have_van = true
		elif scooters < 8 and _scenes.has("scooter"):
			kind = "scooter"; shift = 0.55; scooters += 1
		if kind == "": continue
		var n = _take(kind, made, ctx)
		if n == null: break
		var h := hash([gid, kind]) & 0x7fffffff
		n.set_meta("id", h); n.show(); _on[gid] = n
		_gap[gid] = {"p": mid + right * shift, "yaw": yaw - 0.02}
		_drive(n, h, ctx)
		gid -= 1
		if scooters >= 8 and have_van: break

func _pose_live(o: Vector3) -> void:
	for i: int in _on:
		var n: Node3D = _on[i]
		if _gap.has(i):
			n.position = _gap[i].p - o; n.rotation.y = _gap[i].yaw
		elif _live.has(i):
			var q: Dictionary = _live[i]; var h: int = q.h; var yaw := float(q.yaw)
			var fwd := Vector3(-sin(yaw), 0.0, -cos(yaw))
			n.position = q.p - o + fwd * float((h >> 3) % 11 - 5) * 0.06   # along the bay, not sideways into the lane
			n.rotation.y = yaw - lerpf(0.012, 0.028, float((h >> 6) % 10) / 9.0)

func _bays(ctx: Dictionary, car: Vector3, o: Vector3) -> void:
	if _p.is_empty(): return
	if _wait > 0.0 and not ctx.get("cut", false):
		_pose_bays(o); return
	_wait = 0.4; var made := [0]
	for i: int in _on.keys():
		if i >= 0 and i < _p.size() and Vector2(_p[i].x - car.x, _p[i].z - car.z).length() > REACH + 15.0: _drop(i)
	var c := Vector2i(floori(car.x / 64.0), floori(car.z / 64.0)); var near := []
	for x in range(-2, 3):
		for y in range(-2, 3):
			for i: int in _cells.get(c + Vector2i(x, y), []):
				var v := Vector2(_p[i].x - car.x, _p[i].z - car.z); var f := v.dot(ctx.fwd); var far := v.length() + (60.0 if f < -12.0 else 0.0) + maxf(absf(v.dot(ctx.fwd.orthogonal())) - 14.0, 0.0) * 1.5
				if far > REACH or _blocked(i) or (hash([i, int(ctx.hour / 5.0), 992]) % 1000) * 0.001 > fill: continue
				near.append([far, i])
	near.sort_custom(func(p, q): return p[0] < q[0]); near.resize(mini(near.size(), most)); var want := {}
	for q: Array in near: want[q[1]] = true
	for i: int in _on.keys():
		if i < 0: continue
		if not want.has(i) and (_on.size() > most + 14 or (i < _p.size() and Vector2(_p[i].x - car.x, _p[i].z - car.z).dot(ctx.fwd) < -14.0)): _drop(i)
	for q: Array in near:
		var i: int = q[1]
		if _on.has(i) or _on.size() >= most + 14: continue
		var h := hash([i, int(ctx.hour / 5.0), 992])
		var k: String = Busy.pick_kind(float((h >> 10) % 1000) / 1000.0) if Busy.life else KINDS[(h >> 10) % KINDS.size()]
		if not _scenes.has(k): k = KINDS[(h >> 10) % KINDS.size()]
		if not _scenes.has(k): continue
		var n = _take(k, made, ctx)
		if n == null: _wait = 0.05; continue
		n.set_meta("id", h & 0x7fffffff); n.show(); _on[i] = n; _drive(n, h, ctx)
	if Busy.life:
		for i in _gap.keys():
			if _on.has(i): _drop(int(i))
		var rows := []
		for i: int in _on:
			if i < 0 or i >= _p.size(): continue
			rows.append({"p": _p[i], "yaw": _yaw[i], "kind": String((_on[i] as Node3D).get_meta("kind"))})
		_extras(rows, ctx, made)
	_pose_bays(o)

func _pose_bays(o: Vector3) -> void:
	for i: int in _on:
		var n: Node3D = _on[i]; var h: int = int(n.get_meta("id"))
		if _gap.has(i):
			n.position = _gap[i].p - o; n.rotation.y = _gap[i].yaw; continue
		if i < 0 or i >= _p.size(): continue
		var yaw := _yaw[i]
		if Busy.life:
			var fwd := Vector3(-sin(yaw), 0.0, -cos(yaw))
			n.position = _p[i] - o + fwd * float((h >> 3) % 11 - 5) * 0.06
			n.rotation.y = yaw - lerpf(0.012, 0.028, float((h >> 6) % 10) / 9.0)
		else:
			n.position = _p[i] - o + Vector3(cos(yaw), 0.0, -sin(yaw)) * float((h >> 3) % 9 - 4) * 0.03
			n.rotation.y = yaw + float((h >> 6) % 5 - 2) * 0.008
