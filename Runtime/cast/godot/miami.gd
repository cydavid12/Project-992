extends Node3D
## Constant Miami life the chase camera can actually see. Procedural meshes, no textures.
## The causeway wall is about 2.6 m and the eye about 1.5 m, so a hull at the water is hidden at any distance; sea craft are drawn only when their top clears that wall.
## Switch off: set ON false (scheduler, neon and the dolphin leap in events.gd stay).
const ON := false
const EYE := 1.5
const WALL_X := 5.2
const WALL_H := 2.6
## Metres along the drive; below zero: before its end (LOOP, set from the line of the drive), so that they stay in place when it grows in the middle.
const SEA := [[2560.0, 2600.0], [3400.0, 7900.0], [7620.0, 18780.0], [-9900.0, -4020.0]]
const BEACH := [[0.0, 1400.0], [-3140.0, 0.0]]
const TOWN := [[0.0, 2200.0], [8900.0, 14000.0], [-3140.0, 0.0]]
static var loop := 29640.0
const LEAP := [1.5008, 3.6508, 5.8008] ## phases so one dolphin is at the top of the arc near t = 0.05

static func band(km: float, rows: Array) -> bool:
	for b in rows:
		var o := loop if float(b[0]) < 0.0 else 0.0
		if km >= float(b[0]) + o and km <= float(b[1]) + o:
			return true
	return false

static func in_view(ahead: float, side: float, y: float) -> bool:
	if ahead <= 14.0:
		return false
	if atan2(absf(side), ahead) >= 0.42: ## about 24 deg: inside the 27 deg chase slot, with a margin for the body
		return false
	var elev := atan2(y - EYE, sqrt(ahead * ahead + side * side))
	return elev > -0.12 and elev < 0.20 ## about 13 deg up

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

## rain is the cast value, 0 dry .. 1 a downpour (not mm/h). state is the weather name.
static func plan(km: float, hour: float, rain: float, state: String, t: float, _seed: int, amount := 1.0) -> Array:
	if not ON or km < 0.0:
		return []
	var sea := band(km, SEA)
	var beach := band(km, BEACH) and not sea
	var town := band(km, TOWN) and not sea
	var day := hour >= 6.0 and hour < 19.5
	var rows: Array = []
	var gulls := 2 if amount < 0.5 else 4
	if (sea or beach) and day:
		var g := [[36.0, 6.2, 7.4], [58.0, 14.0, 9.2], [80.0, -11.0, 8.4], [104.0, 18.0, 8.0]]
		for i in gulls:
			rows.append(_row("gull_%d" % i, "gull", g[i][0], g[i][1], g[i][2] + sin(t * 5.0 + float(i)) * 0.25, g[i][2] + 0.2, 12, sin(t * 6.0 + float(i)) * 0.45, 0.0, false))
	if sea and day:
		rows.append(_row("pelican_0", "pelican", 40.0, 8.2, 6.2, 6.7, 36, 0.08, -0.2, true))
		rows.append(_row("pelican_1", "pelican", 62.0, 11.5, 7.0, 7.5, 36, -0.04, 0.15, true))
		var boats := 1 if amount < 0.5 else 2
		## Close to the rail: a hull at the water stays hidden, the spray above ~3.3 m does not.
		rows.append(_row("speedboat_0", "speedboat", 50.0, 7.4, 0.0, 5.1, 72, 0.0, 0.15, true))
		if boats > 1:
			rows.append(_row("speedboat_1", "speedboat", 82.0, 8.8, 0.0, 4.8, 72, 0.0, -0.1, true))
		rows.append(_row("skiff", "skiff", 112.0, 8.2, 0.0, 4.6, 24, 0.0, 0.05, true))
		var up := 0
		for i in LEAP.size():
			var s := sin(t * 1.4 + float(LEAP[i]))
			var y := 0.7 + s * s * 5.3
			var top := y + 0.28
			if not clears(10.4, top):
				continue
			rows.append(_row("dolphin_%d" % i, "dolphin", 34.0 + float(i) * 14.0, 10.4, y, top, 24, cos(t * 1.4 + float(LEAP[i])) * 0.65, 0.2, true))
			up += 1
			if up == 2: ## two arcs are enough; a third would only add triangles
				break
	if sea and (state == "storm" or state == "heavy-rain") and fposmod(t, 7.5) < 0.22:
		rows.append(_row("bolt", "bolt", 1600.0, 340.0, 170.0, 230.0, 12, 0.0, 0.0, false))
	var u := fposmod(t, 160.0)
	if u >= 40.0 and u < 68.0: ## one approach every few minutes, low enough to stay in the slot
		var k := (u - 40.0) / 28.0
		rows.append(_row("plane", "plane", 1050.0, lerpf(-260.0, 260.0, k), 88.0, 100.0, 36, 0.0, 0.15, false))
	if (town or beach) and hour >= 8.0 and hour < 21.0 and rain < 0.45:
		rows.append(_row("scooter", "scooter", 44.0, -5.8, 0.85, 1.55, 48, 0.0, 0.0, false))
	if (town or beach) and rain < 0.3 and ((hour >= 6.0 and hour < 10.0) or (hour >= 16.0 and hour < 19.5)):
		rows.append(_row("jog_0", "jogger", 24.0, -4.9, 0.9, 1.7, 24, 0.0, 0.0, false))
		rows.append(_row("jog_1", "jogger", 33.0, -6.0, 0.9, 1.7, 24, 0.0, 0.2, false))
	var stop := fposmod(t, 220.0)
	if (town or beach) and stop >= 10.0 and stop < 32.0:
		rows.append(_row("police", "police", 36.0, -6.4, 0.75, 1.7, 48, 0.0, 0.0, false))
	if beach and hour >= 11.0 and hour < 23.0 and rain < 0.5:
		rows.append(_row("show", "performer", 30.0, 7.4, 0.9, 1.8, 24, 0.0, 0.4, false))
	if beach and day and rain < 0.4:
		rows.append(_row("flamingo_0", "flamingo", 48.0, 8.2, 1.05, 1.7, 24, 0.0, 0.3, false))
		rows.append(_row("flamingo_1", "flamingo", 56.0, 10.0, 1.1, 1.75, 24, 0.0, -0.2, false))
	if beach and hour >= 8.0 and hour < 18.5 and rain < 0.2:
		var n := 2 if amount < 0.5 else 3
		for i in n:
			rows.append(_row("shade_%d" % i, "umbrella", 42.0 + float(i) * 12.0, 9.5 + float(i) * 2.0, 1.15, 2.15, 24, 0.0, 0.3, false))
	var out: Array = []
	for r in rows:
		if blocks(r.side, r.ahead, r.y) or not in_view(r.ahead, r.side, r.top if r.sea else r.y):
			continue
		if r.sea and not clears(r.side, r.top):
			continue
		out.append(r)
	return out

static func _row(id: String, kind: String, ahead: float, side: float, y: float, top: float, tris: int, pitch: float, yaw: float, sea: bool) -> Dictionary:
	return {"id": id, "kind": kind, "ahead": ahead, "side": side, "y": y, "top": top, "tris": tris, "pitch": pitch, "yaw": yaw, "sea": sea}

func clear() -> void:
	for c in get_children():
		c.free()

func step(delta: float, c: Dictionary, ev, amount: float) -> void:
	if not ON:
		clear()
		return
	_t += delta
	var km := float(c.get("km", -1.0))
	if ev != null and ev.get("at_m") != null and float(ev.get("at_m")) >= 0.0:
		km = float(ev.get("at_m"))
	var rows: Array = plan(km, float(c.get("hour", 12.0)), float(c.get("rain", 0.0)), String(c.get("state", "clear")), _t, int(c.get("seed", 1)), amount)
	var want := {}
	for r in rows:
		want[r.id] = r
	var kill: Array = []
	for ch in get_children():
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
	for r in rows:
		var n := get_node_or_null(NodePath(r.id)) as Node3D
		if n == null:
			n = _make(r.kind)
			n.name = r.id
			add_child(n)
		n.position = fwd * r.ahead + right * r.side + Vector3(0, r.y, 0)
		n.rotation = Vector3(r.pitch, r.yaw, 0)

func _make(kind: String) -> Node3D:
	var n := Node3D.new()
	match kind:
		"gull":
			_box(n, Vector3(2.4, 0.08, 0.55), Vector3.ZERO, Color(0.93, 0.92, 0.88), 0.7, false, false)
		"pelican":
			_box(n, Vector3(0.7, 0.32, 1.3), Vector3(0, 0.15, 0), Color(0.55, 0.53, 0.48), 0.8, false, false)
			_box(n, Vector3(2.6, 0.08, 0.55), Vector3(0, 0.28, 0.05), Color(0.62, 0.60, 0.55), 0.75, false, false)
			_box(n, Vector3(0.14, 0.1, 0.7), Vector3(0, 0.12, -0.85), Color(0.78, 0.58, 0.32), 0.7, false, false)
		"dolphin":
			_box(n, Vector3(0.62, 0.48, 2.6), Vector3.ZERO, Color(0.78, 0.84, 0.88), 0.35, false, false)
			_box(n, Vector3(0.22, 0.16, 0.7), Vector3(0, 0.02, -1.5), Color(0.88, 0.90, 0.92), 0.3, false, false)
		"speedboat":
			_box(n, Vector3(1.8, 0.5, 6.8), Vector3(0, 0.5, 0), Color(0.84, 0.82, 0.76), 0.4, false, false)
			_box(n, Vector3(1.7, 0.12, 5.4), Vector3(0, 0.78, 0.2), Color(0.14, 0.26, 0.30), 0.5, false, false)
			_box(n, Vector3(1.15, 0.7, 1.5), Vector3(0, 1.25, 0.6), Color(0.09, 0.10, 0.11), 0.28, false, false)
			_box(n, Vector3(1.3, 0.45, 0.1), Vector3(0, 1.75, 1.2), Color(0.72, 0.80, 0.84), 0.12, false, false)
			_box(n, Vector3(2.2, 0.9, 5.2), Vector3(0.1, 3.85, -1.6), Color(0.95, 0.96, 0.97), 0.92, false, false) ## long spray just over the rail
			_box(n, Vector3(1.2, 0.55, 1.6), Vector3(0.0, 4.55, -3.6), Color(0.98, 0.98, 0.99), 1.0, false, false)
		"skiff":
			_box(n, Vector3(1.5, 0.45, 4.4), Vector3(0, 0.5, 0), Color(0.42, 0.36, 0.28), 0.72, false, false)
			_box(n, Vector3(0.9, 2.8, 1.1), Vector3(0, 3.2, 0.1), Color(0.22, 0.24, 0.26), 0.6, false, false)
		"bolt":
			_box(n, Vector3(16.0, 120.0, 10.0), Vector3.ZERO, Color(0.92, 0.95, 1.0), 1.0, true, false)
		"plane":
			_box(n, Vector3(4.5, 4.5, 42.0), Vector3.ZERO, Color(0.78, 0.79, 0.80), 0.55, false, false)
			_box(n, Vector3(52.0, 0.7, 8.0), Vector3(0, 0.4, 2.0), Color(0.70, 0.72, 0.74), 0.5, false, false)
			_box(n, Vector3(14.0, 0.5, 5.0), Vector3(0, 1.2, 18.0), Color(0.66, 0.68, 0.70), 0.5, false, false)
		"scooter":
			_box(n, Vector3(0.45, 0.35, 1.5), Vector3(0, 0.4, 0), Color(0.20, 0.38, 0.40), 0.62, false, true)
			_box(n, Vector3(0.12, 0.7, 0.12), Vector3(0, 0.85, -0.35), Color(0.15, 0.15, 0.16), 0.5, false, true)
			_box(n, Vector3(0.4, 0.7, 0.35), Vector3(0, 1.15, -0.05), Color(0.45, 0.28, 0.22), 0.8, false, true)
			_box(n, Vector3(0.35, 0.35, 0.12), Vector3(0, 0.22, 0.55), Color(0.12, 0.12, 0.12), 0.7, false, true)
		"jogger":
			_box(n, Vector3(0.4, 0.7, 0.28), Vector3(0, 1.05, 0), Color(0.55, 0.32, 0.28), 0.82, false, true)
			_box(n, Vector3(0.28, 0.7, 0.22), Vector3(0, 0.4, 0), Color(0.22, 0.24, 0.32), 0.85, false, true)
		"police":
			_box(n, Vector3(1.7, 0.7, 4.2), Vector3(0, 0.7, 0), Color(0.82, 0.82, 0.80), 0.55, false, true)
			_box(n, Vector3(1.5, 0.45, 1.6), Vector3(0, 1.2, 0.2), Color(0.08, 0.10, 0.12), 0.3, false, true)
			_box(n, Vector3(0.18, 0.12, 0.28), Vector3(-0.35, 1.55, 0.2), Color(0.75, 0.12, 0.10), 0.6, true, true) ## steady lamps, not a strobe
			_box(n, Vector3(0.18, 0.12, 0.28), Vector3(0.35, 1.55, 0.2), Color(0.15, 0.25, 0.85), 0.6, true, true)
		"performer":
			_box(n, Vector3(0.45, 1.5, 0.35), Vector3(0, 0.9, 0), Color(0.62, 0.28, 0.32), 0.8, false, true)
			_box(n, Vector3(0.7, 0.25, 0.35), Vector3(0.5, 0.7, 0.1), Color(0.35, 0.22, 0.14), 0.75, false, true)
		"flamingo":
			_box(n, Vector3(0.35, 0.7, 0.9), Vector3(0, 0.7, 0), Color(0.78, 0.45, 0.48), 0.78, false, true)
			_box(n, Vector3(0.1, 0.7, 0.1), Vector3(0, 1.15, -0.35), Color(0.82, 0.55, 0.58), 0.75, false, true)
		"umbrella":
			_box(n, Vector3(1.8, 0.12, 1.8), Vector3(0, 0.95, 0), Color(0.55, 0.22, 0.28), 0.9, false, true)
			_box(n, Vector3(0.08, 1.3, 0.08), Vector3(0, 0.35, 0), Color(0.72, 0.70, 0.66), 0.6, false, true)
	return n

func _box(n: Node3D, size: Vector3, at: Vector3, color: Color, rough: float, unshaded: bool, shadow: bool) -> void:
	var m := MeshInstance3D.new()
	var b := BoxMesh.new()
	b.size = size
	m.mesh = b
	var mat := StandardMaterial3D.new()
	if unshaded:
		mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	mat.albedo_color = color
	mat.roughness = rough
	mat.metallic = 0.0
	m.material_override = mat
	m.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON if shadow else GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	m.position = at
	n.add_child(m)

var _t := 0.0
