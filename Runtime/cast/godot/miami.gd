extends Node3D
## Miami life the chase camera can see. Meshes are life_mesh.gd; wings move in life_body.gdshader.
## No textures. Three meshes (street, air, soft) plus the street shadow: four draws, zero texture reads.
## The causeway wall is 2.6 m and the eye is 1.5 m, so a hull at the water stays hidden. Sea craft are kept only when their top clears that line.
## Switch off: set ON false. The scheduler, the neon and the dolphin leap in events.gd stay.
## Riders, joggers and the performer are sculpted in life_mesh.gd. This project ships no person mesh.
const ON := true
const EYE := 1.5
const WALL_X := 5.2
const WALL_H := 2.6
const SEA := [[2560.0, 2600.0], [3400.0, 7900.0], [7620.0, 18780.0], [18980.0, 25620.0]]
const BEACH := [[0.0, 1400.0], [26500.0, 29815.0]]
const TOWN := [[0.0, 2200.0], [8900.0, 14000.0], [26500.0, 29815.0]]
## Ballistic phases. The part of the arc that clears the wall never stacks two animals. t = 0.05 is near the top.
const LEAP := [0.36, 0.08, 0.63]
const LifeMesh = preload("res://cast/life_mesh.gd")

static var _tris := {}
static var _proto := {}

static func band(km: float, rows: Array) -> bool:
	for b in rows:
		if km >= float(b[0]) and km <= float(b[1]):
			return true
	return false

static func in_view(ahead: float, side: float, y: float) -> bool:
	if ahead <= 14.0:
		return false
	if atan2(absf(side), ahead) >= 0.42:
		return false
	var elev := atan2(y - EYE, sqrt(ahead * ahead + side * side))
	return elev > -0.12 and elev < 0.20

static func clears(side: float, y: float) -> bool:
	var s := absf(side)
	if s <= WALL_X:
		return true
	return EYE + (WALL_X / s) * (y - EYE) > WALL_H + 0.25

static func blocks(side: float, ahead: float, y: float) -> bool:
	return absf(side) < 2.2 and ahead > -2.0 and ahead < 42.0 and y < 3.0

static func cost(rows: Array) -> int:
	var n := 0
	for r in rows:
		n += int(r.tris)
	return n

static func counts() -> Dictionary:
	_ensure()
	return _tris.duplicate()

static func proto(kind: String) -> Dictionary:
	_ensure()
	return _proto[kind]

static func _ensure() -> void:
	if not _tris.is_empty():
		return
	var lib = LifeMesh.new()
	for k in LifeMesh.KINDS:
		var d: Dictionary = lib.build(k)
		_proto[k] = d
		_tris[k] = int(d.tris)

static func _h(km: float, salt: float, seed: int) -> float:
	return fposmod(absf(sin((km + float(seed) * 17.0) * 0.0127 + salt * 9.17)) * 43758.5453, 1.0)

static func _fit_y(ahead: float, side: float, y: float) -> float:
	var dist := sqrt(ahead * ahead + side * side)
	return clampf(y, EYE - dist * 0.09, EYE + dist * 0.185 - 0.45)

## rain is 0 dry .. 1 a downpour, not mm/h. Triangles are the real index count. opt rows are dropped from the end past 500.
static func plan(km: float, hour: float, rain: float, state: String, t: float, seed: int, amount := 1.0) -> Array:
	if not ON or km < 0.0:
		return []
	_ensure()
	var sea := band(km, SEA)
	var beach := band(km, BEACH) and not sea
	var town := band(km, TOWN) and not sea
	var day := hour >= 6.0 and hour < 19.5
	var storm := state == "storm" or state == "heavy-rain"
	var rich := amount >= 0.5
	var rows: Array = []
	var approach := fposmod(t, 160.0) >= 40.0 and fposmod(t, 160.0) < 68.0
	if (sea or beach) and day:
		var need := 2 if sea else 1
		var spot := [
			[38.0 + _h(km, 1.1, seed) * 12.0, 4.6 + _h(km, 1.2, seed) * 3.4, 7.5],
			[64.0 + _h(km, 1.3, seed) * 16.0, -5.5 - _h(km, 1.4, seed) * 4.0, 8.0],
			[96.0 + _h(km, 1.5, seed) * 14.0, 7.0 + _h(km, 1.6, seed) * 4.0, 8.6]]
		for i in need:
			var s: Array = spot[i]
			_add(rows, "gull_%d" % i, "gull", float(s[0]), float(s[1]), float(s[2]) + sin(t * 1.3 + float(i)) * 0.18, float(s[2]) + 0.4, sin(t * 0.6 + float(i)) * 0.1, 0.45 - float(i) * 0.55, false, false, _h(km, 1.7 + float(i), seed))
	if sea and day:
		var py := 5.5 + _h(km, 2.1, seed) * 0.7
		_add(rows, "pelican_0", "pelican", 48.0 + _h(km, 2.2, seed) * 16.0, 6.6 + _h(km, 2.3, seed) * 2.6, py, py + 0.7, 0.06, 0.35, true, false, _h(km, 2.4, seed))
		_add(rows, "speedboat_0", "speedboat", 56.0 + _h(km, 2.5, seed) * 12.0 + sin(t * 0.31) * 5.0, 6.35 + _h(km, 2.6, seed) * 0.7, 0.12, 4.2, 0.05, (_h(km, 2.7, seed) - 0.5) * 0.45, true, false, 0.2)
		var up := 0
		for i in LEAP.size():
			var u := fposmod(t * 0.22 + float(LEAP[i]), 1.0)
			if u < 0.16 or u > 0.58:
				continue
			var p := (u - 0.16) / 0.42
			var y := 0.2 + 4.0 * 4.65 * p * (1.0 - p)
			var ahead := 30.0 + float(i) * 15.0 + (p - 0.5) * 7.0
			var side := 9.6 + float(i) * 0.55
			var pitch := atan2((1.0 - 2.0 * p) * 4.65 * 1.2, 7.0)
			_add(rows, "dolphin_%d" % i, "dolphin", ahead, side, y, y + 0.42, pitch, 0.28, true, false, float(i) * 0.3)
			up += 1
			if up == 2:
				break
	if sea and storm and fposmod(t, 7.5) < 0.22:
		_add(rows, "bolt", "bolt", 1600.0, 340.0, 170.0, 230.0, 0.0, 0.0, false, false, 0.0)
	if approach:
		var k := (fposmod(t, 160.0) - 40.0) / 28.0
		## Nose toward the camera so the landing lights face the chase, not the tail.
		_add(rows, "plane", "plane", lerpf(1500.0, 780.0, k), lerpf(-220.0, 220.0, k), lerpf(104.0, 76.0, k), lerpf(120.0, 90.0, k), 0.08, PI, false, false, 0.1)
	if (town or beach) and hour >= 8.0 and hour < 21.0 and rain < 0.45:
		_add(rows, "scooter", "scooter", 36.0 + _h(km, 3.1, seed) * 10.0, -5.4 - _h(km, 3.2, seed) * 1.1, 0.0, 1.7, 0.0, 0.04, false, false, 0.2)
	if (town or beach) and rain < 0.3 and ((hour >= 6.0 and hour < 10.0) or (hour >= 16.0 and hour < 19.5)):
		_add(rows, "jog_0", "jogger", 26.0 + _h(km, 3.3, seed) * 8.0, -4.8 - _h(km, 3.4, seed) * 0.8, 0.0, 1.75, 0.08, 0.0, false, false, 0.4)
	if (town or beach) and fposmod(t, 220.0) >= 10.0 and fposmod(t, 220.0) < 32.0:
		_add(rows, "police", "police", 34.0 + _h(km, 3.7, seed) * 6.0, -6.2 - _h(km, 3.8, seed) * 0.6, 0.0, 1.6, 0.0, 0.02, false, false, 0.0)
	if beach and hour >= 11.0 and hour < 23.0 and rain < 0.5:
		_add(rows, "show", "performer", 30.0 + _h(km, 4.1, seed) * 8.0, 7.2 + _h(km, 4.2, seed) * 1.2, 0.0, 1.8, 0.0, 0.6, false, false, 0.3)
	if beach and day and rain < 0.4:
		_add(rows, "flamingo_0", "flamingo", 50.0 + _h(km, 4.3, seed) * 12.0, 8.0 + _h(km, 4.4, seed) * 2.0, 0.0, 1.5, 0.0, 0.4, false, false, 0.2)
	if beach and hour >= 8.0 and hour < 18.5 and rain < 0.2:
		_add(rows, "shade_0", "umbrella", 42.0 + _h(km, 4.7, seed) * 8.0, 8.6 + _h(km, 4.8, seed) * 1.5, 0.0, 1.3, 0.0, 0.2, false, false, 0.1)
	if rich:
		_far(rows, km, hour, rain, state, seed, sea, day)
		if sea and day and not storm and not approach:
			_add(rows, "frigate", "frigate", 200.0 + _h(km, 6.1, seed) * 36.0, -8.0 + _h(km, 6.2, seed) * 16.0, 28.0 + _h(km, 6.3, seed) * 4.0, 32.0, 0.02, 0.2, false, true, _h(km, 6.4, seed))
		if beach and day and not storm and not approach:
			_add(rows, "banner", "banner", 210.0 + _h(km, 6.5, seed) * 28.0, -12.0 + _h(km, 6.6, seed) * 24.0, 30.0 + _h(km, 6.7, seed) * 4.0, 34.0, 0.04, 0.9, false, true, 0.4)
		elif (town or beach) and day and not storm and not approach:
			_add(rows, "heli", "heli", 160.0 + _h(km, 6.8, seed) * 30.0, 8.0 + _h(km, 6.9, seed) * 8.0, 24.0 + _h(km, 7.0, seed) * 3.0, 28.0, -0.06, 0.7, false, true, 0.2)
		if beach and day and not storm and rain < 0.25:
			_add(rows, "kite", "kite", 40.0 + _h(km, 7.1, seed) * 8.0, 6.4 + _h(km, 7.2, seed) * 2.4, 6.6 + _h(km, 7.3, seed) * 0.8, 8.2, 0.0, 0.3, false, true, _h(km, 7.4, seed))
		if (sea or beach) and day:
			var spot2 := [
				[38.0 + _h(km, 1.1, seed) * 12.0, 4.6 + _h(km, 1.2, seed) * 3.4, 7.5],
				[64.0 + _h(km, 1.3, seed) * 16.0, -5.5 - _h(km, 1.4, seed) * 4.0, 8.0],
				[96.0 + _h(km, 1.5, seed) * 14.0, 7.0 + _h(km, 1.6, seed) * 4.0, 8.6]]
			for i in range(2 if sea else 1, 3):
				var s2: Array = spot2[i]
				_add(rows, "gull_%d" % i, "gull", float(s2[0]), float(s2[1]), float(s2[2]) + sin(t * 1.3 + float(i)) * 0.18, float(s2[2]) + 0.4, sin(t * 0.6 + float(i)) * 0.1, 0.45 - float(i) * 0.55, false, true, _h(km, 1.7 + float(i), seed))
		if (town or beach) and rain < 0.3 and ((hour >= 6.0 and hour < 10.0) or (hour >= 16.0 and hour < 19.5)):
			_add(rows, "jog_1", "jogger", 34.0 + _h(km, 3.5, seed) * 6.0, -6.0 - _h(km, 3.6, seed) * 0.5, 0.0, 1.75, -0.06, 0.15, false, true, 1.1)
		if beach and day and rain < 0.4:
			_add(rows, "flamingo_1", "flamingo", 66.0 + _h(km, 4.5, seed) * 8.0, 10.0 + _h(km, 4.6, seed) * 1.2, 0.0, 1.5, 0.0, -0.3, false, true, 0.8)
		if beach and hour >= 8.0 and hour < 18.5 and rain < 0.2:
			_add(rows, "shade_1", "umbrella", 58.0 + _h(km, 4.9, seed) * 8.0, 11.0 + _h(km, 5.0, seed) * 1.0, 0.0, 1.3, 0.0, 0.5, false, true, 0.6)
		if (town or beach) and hour >= 7.0 and hour < 20.0 and rain < 0.4:
			_add(rows, "bike", "bike", 44.0 + _h(km, 7.5, seed) * 8.0, -5.2 - _h(km, 7.6, seed) * 0.8, 0.0, 1.6, 0.0, 0.05, false, true, 0.5)
		if (town or beach) and hour >= 7.0 and hour < 20.0 and not storm:
			for i in 2:
				var cyc := fposmod(t + _h(km, 7.7 + float(i), seed) * 3.0, 7.0)
				var fly := cyc > 4.6
				var py := 0.32
				var flap := 4.6
				if fly:
					py = 0.32 + sin((cyc - 4.6) / 2.4 * PI) * 3.5
					flap = -1.0
				_add(rows, "pigeon_%d" % i, "pigeon", 30.0 + float(i) * 13.0 + _h(km, 8.0 + float(i), seed) * 4.0, -5.3 - float(i) * 0.7, py, py + 0.4, 0.1 if fly else 0.0, 0.2, false, true, _h(km, 8.2, seed) + float(i), flap)
		if not storm and (sea or town or beach):
			_add(rows, "leaf_0", "leaf", 58.0 + _h(km, 9.1, seed) * 10.0, 0.7 + _h(km, 9.2, seed) * 0.6, 1.05, 1.4, 0.0, 0.4, false, true, _h(km, 9.3, seed))
			_add(rows, "leaf_1", "leaf", 76.0 + _h(km, 9.4, seed) * 8.0, -3.6 - _h(km, 9.5, seed) * 0.4, 0.7, 1.2, 0.2, 1.1, false, true, _h(km, 9.6, seed))
			_add(rows, "paper_0", "paper", 49.0 + _h(km, 9.7, seed) * 6.0, -2.8, 0.85, 1.1, 0.4, 0.6, false, true, 0.3)
			_add(rows, "paper_1", "paper", 67.0 + _h(km, 9.8, seed) * 6.0, 1.6, 1.15, 1.4, -0.3, 2.0, false, true, 0.8)
		var night := hour >= 20.0 or hour < 6.0
		if night and (town or beach) and state != "heavy-rain":
			_add(rows, "steam", "steam", 50.0 + _h(km, 10.1, seed) * 6.0, -4.4, 0.15, 2.4, 0.0, 0.0, false, true, _h(km, 10.2, seed))
		if night and (town or beach) and not storm:
			for i in 3:
				_add(rows, "moth_%d" % i, "moth", 33.0 + float(i) * 0.4, -6.1 + float(i) * 0.15, 5.35 + float(i) * 0.08, 5.6, 0.0, 0.0, false, true, float(i) * 2.1)
	return _trim(rows)

static func _far(rows: Array, km: float, hour: float, rain: float, state: String, seed: int, sea: bool, day: bool) -> void:
	if not sea or not day or state == "storm" or state == "heavy-rain":
		return
	var kind := "yacht"
	var ahead := 102.0 + _h(km, 5.2, seed) * 18.0
	var side := 10.8 + _h(km, 5.3, seed) * 1.6
	var top := 5.7
	var yaw := 0.55
	if km >= 3600.0 and km <= 7000.0:
		kind = "cruise"
		ahead = 510.0 + _h(km, 5.4, seed) * 110.0
		side = 154.0 + _h(km, 5.5, seed) * 18.0
		top = 56.0
		yaw = 1.28
	elif rain >= 0.35:
		kind = "taxi"
		ahead = 68.0 + _h(km, 5.6, seed) * 14.0
		side = 6.45 + _h(km, 5.7, seed) * 0.7
		top = 4.25
		yaw = 0.4
	else:
		var pick := _h(km, 5.8, seed)
		if pick < 0.28:
			kind = "sail"
			ahead = 86.0 + _h(km, 5.9, seed) * 18.0
			side = 13.4 + _h(km, 6.0, seed) * 1.8
			top = 11.4
			yaw = 1.18
		elif pick < 0.52:
			pass
		elif pick < 0.76:
			kind = "taxi"
			ahead = 68.0 + _h(km, 5.6, seed) * 14.0
			side = 6.45 + _h(km, 5.7, seed) * 0.7
			top = 4.25
			yaw = 0.4
		elif hour >= 10.0 and hour < 18.0 and rain < 0.2:
			kind = "ski"
			ahead = 40.0 + _h(km, 5.1, seed) * 8.0
			side = 6.25 + _h(km, 5.15, seed) * 0.4
			top = 3.85
			yaw = 0.22
	_add(rows, kind, kind, ahead, side, 0.08, top, 0.04, yaw, true, true, 0.15)

static func _add(rows: Array, id: String, kind: String, ahead: float, side: float, y: float, top: float, pitch: float, yaw: float, sea: bool, opt: bool, phase: float, flap := -1.0) -> void:
	ahead = maxf(ahead, 18.0)
	side = clampf(side, -ahead * 0.36, ahead * 0.36)
	if not sea:
		y = _fit_y(ahead, side, y)
	if blocks(side, ahead, y):
		return
	if not in_view(ahead, side, top if sea else y):
		return
	if sea and not clears(side, top):
		return
	rows.append({"id": id, "kind": kind, "ahead": ahead, "side": side, "y": y, "top": top, "tris": int(_tris[kind]), "pitch": pitch, "yaw": yaw, "sea": sea, "opt": opt, "phase": phase, "flap": flap})

static func _trim(rows: Array) -> Array:
	# Required rows stay. Optional ones sit at the end, so a ship is not dropped to keep a third gull.
	var need: Array = []
	var extra: Array = []
	for r in rows:
		if bool(r.get("opt", false)):
			extra.append(r)
		else:
			need.append(r)
	var out: Array = need + extra
	while cost(out) > 500 and out.size() > 0 and bool(out[out.size() - 1].get("opt", false)):
		out.remove_at(out.size() - 1)
	return out

func clear() -> void:
	for c in get_children():
		c.free()
	_cast = null
	_air = null
	_soft = null

func step(delta: float, c: Dictionary, ev, amount: float) -> void:
	if not ON:
		clear()
		return
	_t += delta
	var km := float(c.get("km", -1.0))
	if ev != null and ev.get("at_m") != null and float(ev.get("at_m")) >= 0.0:
		km = float(ev.get("at_m"))
	var hour := float(c.get("hour", 12.0))
	var rows: Array = plan(km, hour, float(c.get("rain", 0.0)), String(c.get("state", "clear")), _t, int(c.get("seed", 1)), amount)
	var want := {}
	for r in rows:
		want[r.id] = r
	var kill: Array = []
	for ch in get_children():
		if String(ch.name).begins_with("_"):
			continue
		if not want.has(ch.name):
			kill.append(ch)
	for ch in kill:
		ch.free()
	var f2: Vector2 = c.get("fwd", Vector2(0, -1))
	var fwd := Vector3(f2.x, 0.0, f2.y)
	if fwd.length() < 0.01:
		fwd = Vector3(0, 0, -1)
	fwd = fwd.normalized()
	var right := fwd.cross(Vector3.UP).normalized()
	var items: Array = []
	for r in rows:
		var n := get_node_or_null(NodePath(String(r.id))) as Node3D
		if n == null:
			n = Node3D.new()
			n.name = r.id
			add_child(n)
		var origin := fwd * float(r.ahead) + right * float(r.side) + Vector3(0, float(r.y), 0)
		n.position = origin
		n.rotation = Vector3(float(r.pitch), float(r.yaw), 0)
		items.append({"row": r, "xf": Transform3D(Basis.from_euler(Vector3(float(r.pitch), float(r.yaw), 0.0)), origin)})
	var night := 1.0 if hour >= 20.0 or hour < 6.0 else 0.0
	_materials(night)
	var built: Array = LifeMesh.compose(items, _proto)
	_batch("_cast", built[0], true)
	_batch("_air", built[1], false)
	_batch("_soft", built[2], false)

func _materials(night: float) -> void:
	if _body == null:
		_body = ShaderMaterial.new()
		_body.shader = load("res://cast/life_body.gdshader")
		_softm = ShaderMaterial.new()
		_softm.shader = load("res://cast/life_soft.gdshader")
	_body.set_shader_parameter("pose", -1.0)
	_body.set_shader_parameter("night", night)
	_softm.set_shader_parameter("pose", -1.0)
	_softm.set_shader_parameter("night", night)

func _batch(slot: String, mesh, shadow: bool) -> void:
	var mi := get_node_or_null(slot) as MeshInstance3D
	if mesh == null:
		if mi != null:
			mi.mesh = null
			mi.visible = false
		return
	if mi == null:
		mi = MeshInstance3D.new()
		mi.name = slot
		add_child(mi)
		if slot == "_cast":
			_cast = mi
		elif slot == "_air":
			_air = mi
		else:
			_soft = mi
	mi.visible = true
	mi.mesh = mesh
	mi.material_override = _softm if slot == "_soft" else _body
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON if shadow else GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	mi.gi_mode = GeometryInstance3D.GI_MODE_DISABLED
	mi.extra_cull_margin = 8.0

var _t := 0.0
var _body: ShaderMaterial
var _softm: ShaderMaterial
var _cast: MeshInstance3D
var _air: MeshInstance3D
var _soft: MeshInstance3D
