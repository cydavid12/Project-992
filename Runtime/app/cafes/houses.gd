extends RefCounted
## One terrace: what stands where when it is open, half cleared or shut. Plain data, no scene, so that the tests can read it.
## A row of terraces.json: [kind, x, y, z, yaw, width scale, height scale, colour, second colour, stripes]; metres from the house's own point, y up, yaw about +Y, a chair looks along +Z.
enum { OPEN, HALF, SHUT }
const CELL := 9.0                    # metres; a cell chooses its level of detail as one
const STACK := {"chair_bistro": [0.075, 0.055, 5], "chair_tub": [0.19, 0.03, 3], "chair_slat": [0.07, 0.045, 6]}      # one on the next: up, back, how many
const PALE := 0xF3F0E8

## The rows of a state as [kind, Transform3D, custom: Color, shade: [half width, half depth, depth, square, light]]
static func rows(h: Dictionary, state: int, rain := false) -> Array:
	var out := []; var sets := []; var chairs := []; var tables := []; var roofs: Array[Vector3] = []; var hash0 := absi(hash(h.id))
	for r: Array in h.items:
		if String(r[0]).begins_with("parasol"): roofs.append(Vector3(r[1], r[2], r[3]))
	var k := 0
	for r: Array in h.items:
		k += 1; var kind: String = r[0]; var p := Vector3(r[1], r[2], r[3]); var yaw := float(r[4]); var u := fposmod(sin(float(hash0 % 9973) + k * 12.9898) * 43758.5453, 1.0); var b := Basis(Vector3.UP, yaw).scaled_local(Vector3(r[5], r[6], r[5]))
		var c1 := float(r[7]); var c2 := float(r[8]); var group := kind.get_slice("_", 0)
		match group:
			"parasol":
				if state == SHUT or state == HALF and u < 0.6: out.append(["parasol_shut", Transform3D(Basis(Vector3.UP, u * TAU), p), Color(c1, c2, 0, 0), [0.6, 0.6, 0.5, 0, 0]])
				else: out.append([kind, Transform3D(b, p), Color(c1, c2, 1.0, r[9]), [1.7 * r[5], 1.7 * r[5], 0.3, 1.0, 0.8 if state == OPEN else 0.25]])
			"table": tables.append([kind, p, yaw, r, u])
			"chair": chairs.append([kind, p, yaw, r, u])
			"stand", "board":
				if state == OPEN: out.append([kind, Transform3D(b, p), Color(c1, c2, 1.0, 9.0), [0.42, 0.42, 0.6, 0, 0]])
			"heater": if h.get("cold", false) and state != SHUT: out.append([kind, Transform3D(b, p), Color(c1, c2, -1.0 if state == OPEN else 0.0, 9.0), [0.42, 0.42, 0.6, 0, 0.7 if state == OPEN else 0.0]])      # fetched on cold evenings only
			"box": out.append([kind, Transform3D(b, p), Color(c1, c2, 0.55 if state == OPEN else 0.12, 9.0), [0.68, 0.38, 0.7, 1.0, 0]])
			_: out.append([kind, Transform3D(b, p), Color(c1, c2, 0.55 if state == OPEN else 0.12, 9.0), [0.5, 0.5, 0.65, 0, 0]])
	if state == SHUT: _put_away(out, tables, chairs); return out
	for t: Array in tables:
		var lit := 1.0 if state == OPEN else 0.2; var r: Array = t[3]; var p: Vector3 = t[1]; var b := Basis(Vector3.UP, t[2]); var dry := not rain or float(r[9]) > 0.0 or roofs.any(func(q: Vector3) -> bool: return Vector2(q.x - p.x, q.z - p.z).length() < 1.35)
		var kind: String = t[0] if state == OPEN and dry else ("table_wood" if t[0] == "table_cloth" else t[0]); var laid := state == OPEN and dry
		out.append([kind, Transform3D(b, p), Color(float(r[7]), 0, lit if laid else lit * 0.4, 0.0 if laid else 9.0), [0.8, 0.8, 0.5, 0, 0]])
		if not laid: continue
		var what := "set_laid" if t[4] < 0.42 else "set_meal" if t[4] < 0.72 else "set_drinks"; var hue := [0xE8452E, 0x35A7C9, 0xF0B92E, 0xE85C8E, 0x6FB53A][int(t[4] * 997.0) % 5] as int
		out.append([what, Transform3D(b, p), Color(hue if what == "set_drinks" else int(r[8]), 0, 1.0, 0.0), []])
		out.append(["glass_bowl" if what == "set_drinks" else "glass_table", Transform3D(b, p), Color(0, 0, 1.0, 0.0), []])
	for c: Array in chairs:
		var r: Array = c[3]; var to := 1e9
		for t: Array in tables: to = minf(to, (t[1] as Vector3).distance_to(c[1]))
		if state == HALF and c[4] < 0.45:      # half cleared: turned over onto the table
			var host: Array = []; for t: Array in tables: if (t[1] as Vector3).distance_to(c[1]) < to + 0.01: host = t
			if not host.is_empty() and to < 1.0:
				var d: Vector3 = (c[1] - host[1]).normalized() * 0.16; out.append([c[0], Transform3D(Basis(Vector3.UP, c[2]) * Basis(Vector3.RIGHT, PI), host[1] + d + Vector3(0, 0.745 + 0.47, 0)), Color(float(r[7]), 0, 0.05, 9.0), []]); continue
		out.append([c[0], Transform3D(Basis(Vector3.UP, c[2]), c[1]), Color(float(r[7]), 0, 1.0 if state == OPEN else 0.2, clampf(to, 0.4, 1.0) if to < 1.2 else 9.0), [0.42, 0.42, 0.5, 0, 0]])
	return out

## After closing: tables in pairs, the upper one head down on the lower; the chairs in stacks where a chair stood before, so nothing new stands in the way.
static func _put_away(out: Array, tables: Array, chairs: Array) -> void:
	var bare := func(k: String) -> String: return "table_wood" if k == "table_cloth" else k
	var left := range(tables.size()); 
	while not left.is_empty():
		var a: Array = tables[left.pop_front()]; var best := -1; var near := 2.6
		for q: int in left:
			var d := (tables[q][1] as Vector3).distance_to(a[1])
			if d < near and absf(tables[q][1].y - a[1].y) < 0.05: near = d; best = q
		var turn := Basis(Vector3.UP, a[2]); out.append([bare.call(a[0]), Transform3D(turn, a[1]), Color(PALE, 0, 0.05, 9.0), [0.7, 0.7, 0.55, 0, 0]])
		if best >= 0: left.erase(best); out.append([bare.call(tables[best][0]), Transform3D(turn * Basis(Vector3.UP, 0.12) * Basis(Vector3.RIGHT, PI), a[1] + Vector3(0, 0.739 * 2.0, 0)), Color(PALE, 0, 0.05, 9.0), []])
	left = range(chairs.size())
	while not left.is_empty():
		var a: Array = chairs[left.pop_front()]; var s: Array = STACK[a[0]]; var pile := [a]; var by := left.duplicate(); by.sort_custom(func(x: int, y: int) -> bool: return chairs[x][1].distance_squared_to(a[1]) < chairs[y][1].distance_squared_to(a[1]))
		for q: int in by:
			if pile.size() >= int(s[2]) or chairs[q][1].distance_to(a[1]) > 5.0: break
			if chairs[q][0] == a[0] and absf(chairs[q][1].y - a[1].y) < 0.05: pile.append(chairs[q]); left.erase(q)
		var b := Basis(Vector3.UP, a[2])
		for i in pile.size(): out.append([a[0], Transform3D(b * Basis(Vector3.UP, sin(i * 7.0 + a[4] * 9.0) * 0.03), a[1] + b * Vector3(0, s[0] * i, -float(s[1]) * i)), Color(float(pile[i][3][7]), 0, 0.05, 9.0), [0.44, 0.44, 0.7, 0, 0] if i == 0 else []])

## When this house opens and closes, hours of the civil day (closing past midnight counts on, 25.5 = half past one).
static func hours(id: String, weekday: int) -> Vector2:
	var u := (absi(hash(id)) % 1000) / 1000.0; return Vector2(7.5 + 2.5 * u, 23.0 + 1.5 * fposmod(u * 7.0, 1.0) + (1.5 if weekday == 5 or weekday == 6 else 0.0))

## hour 0..24, weekday 0 = Sunday, wind in m/s, rain 0..1. Before noon the night belongs to the day before.
static func state(id: String, hour: float, weekday: int, wind := 0.0, rain := 0.0) -> int:
	if wind > 14.0 or rain > 0.75: return SHUT
	var h := hour; var day := weekday
	if hour < 6.0: h += 24.0; day = (weekday + 6) % 7
	var t := hours(id, day)
	if h < t.x - 0.6 or h > t.y + 0.75: return SHUT
	if h < t.x or h > t.y or wind > 10.5: return HALF
	return OPEN

## Rows gathered into cells: [{at: Vector3, by: {kind: PackedFloat32Array(16 a row)}, shade: PackedFloat32Array}]
static func cells(rows_: Array) -> Array:
	var by := {}
	for r: Array in rows_:
		var t: Transform3D = r[1]; var k := Vector2i(floori(t.origin.x / CELL), floori(t.origin.z / CELL))
		if not by.has(k): by[k] = {"at": Vector3.ZERO, "n": 0, "by": {}, "shade": PackedFloat32Array()}
		var c: Dictionary = by[k]; c.at += t.origin; c.n += 1
		if not c.by.has(r[0]): c.by[r[0]] = PackedFloat32Array()
		var f: PackedFloat32Array = c.by[r[0]]; _row(f, t, r[2]); c.by[r[0]] = f
		if not (r[3] as Array).is_empty(): var s: Array = r[3]; var q: PackedFloat32Array = c.shade; _row(q, Transform3D(Basis(Vector3.UP, t.basis.get_euler().y).scaled_local(Vector3(s[0] * 2.0, 1, s[1] * 2.0)), t.origin + Vector3(0, 0.018, 0)), Color(s[2], s[3], s[4], 0)); c.shade = q
	for c: Dictionary in by.values(): c.at /= float(c.n)
	return by.values()

static func _row(f: PackedFloat32Array, t: Transform3D, c: Color) -> void:
	var b := t.basis; var o := t.origin; f.append_array([b.x.x, b.y.x, b.z.x, o.x, b.x.y, b.y.y, b.z.y, o.y, b.x.z, b.y.z, b.z.z, o.z, c.r, c.g, c.b, c.a])
