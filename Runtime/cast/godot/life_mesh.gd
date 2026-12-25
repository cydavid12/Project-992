extends RefCounted
## True shapes for the small life of Miami, made by code: birds, dolphin, boats, ships, aircraft, kite, scooter with rider, litter. Model space: metres, -Z ahead, +Y up; boats float with the water at y = 0.
## Every vertex: COLOR = colour, alpha = baked shade; UV2 = (slot, material); CUSTOM0 = (moving part, a, b, c); CUSTOM1 = its hinge. The meaning of the numbers is in shaders/life_slots.gdshaderinc and life.gdshader.
## fleet() joins many models into one mesh, each with its own slot, so that all of them are one draw.
enum {DULL, FEATHER, PAINT, GLASS, METAL, SHIP, CABIN, RUBBER, LAMP, CLOTH, SKIN, TINT, SAIL}

class Shape:
	var p := PackedVector3Array(); var n := PackedVector3Array(); var c := PackedColorArray(); var uv := PackedVector2Array(); var u2 := PackedVector2Array(); var a := PackedFloat32Array(); var h := PackedFloat32Array(); var v := PackedFloat32Array(); var ix := PackedInt32Array()
	var part := Vector4.ZERO; var hinge := Vector3.ZERO; var mat := 0; var row := 0.0                     # pen: what the next faces are
	var at := Transform3D.IDENTITY                                                                      # and where
	func tris() -> int: return ix.size() / 3
	func vert(q: Vector3, m: Vector3, col: Color, t := Vector2.ZERO) -> int:
		p.append(at * q); n.append((at.basis * m).normalized()); c.append(col); uv.append(Vector2(t.x, row) if mat == SHIP or mat == CABIN else t); u2.append(Vector2(0, mat)); a.append_array([part.x, part.y, part.z, part.w]); var g := at * hinge; h.append_array([g.x, g.y, g.z, 0.0]); v.append_array([0.0, 0.0, 0.0, 0.0]); return p.size() - 1
	func face(i: int, j: int, k: int) -> void: ix.append_array([i, j, k])
	## Rows of points joined into a smooth skin. ring: each row is a closed loop. colour: one Color, or a function (point, normal, row, column) -> Color. each: function (row, column, point) that may set the pen for one vertex.
	func skin(rows: Array, ring: bool, colour: Variant, each := Callable(), flip := false) -> void:
		var w: int = rows[0].size(); var m: Array = []; var far := w if ring else w - 1
		for r: PackedVector3Array in rows: var l := PackedVector3Array(); l.resize(w); m.append(l)
		for i in rows.size() - 1:
			for j in far:
				var k := (j + 1) % w; var q: Vector3 = (rows[i + 1][k] - rows[i][j]).cross(rows[i + 1][j] - rows[i][k])
				if flip: q = -q
				m[i][j] += q; m[i][k] += q; m[i + 1][j] += q; m[i + 1][k] += q
		var first := p.size()
		for i in rows.size():
			for j in w:
				var nn: Vector3 = m[i][j].normalized() if m[i][j].length_squared() > 1e-14 else Vector3.UP
				if each.is_valid(): each.call(i, j, rows[i][j])
				vert(rows[i][j], nn, colour.call(rows[i][j], nn, i, j) if colour is Callable else colour, Vector2(float(j) / maxf(w - 1, 1), float(i) / maxf(rows.size() - 1, 1)))
		for i in rows.size() - 1:
			for j in far:
				var k := (j + 1) % w; var x := first + i * w; var y := x + w
				for t: Array in ([[x + j, x + k, y + k], [x + j, y + k, y + j]] if not flip else [[x + j, y + k, x + k], [x + j, y + j, y + k]]):
					if (p[t[1]] - p[t[0]]).cross(p[t[2]] - p[t[0]]).length_squared() > 1e-12: face(t[0], t[1], t[2])
	## A round body along z. s: [z, height of the middle, half width, half height above, half height below (or the same)]
	func body(s: Array, sides: int, colour: Variant, each := Callable()) -> void:
		var rows := []
		for q: Array in s:
			var l := PackedVector3Array()
			for j in sides: var t := TAU * (j + 0.5) / sides; var up: float = q[3] if sin(t) > 0.0 else (q[4] if q.size() > 4 else q[3]); l.append(Vector3(cos(t) * q[2], q[1] + sin(t) * up, q[0]))
			rows.append(l)
		skin(rows, true, colour, each)
	## A round limb through points. s: [[point, radius], ...]
	func limb(s: Array, sides: int, colour: Variant) -> void:
		var rows := []
		for i in s.size():
			var d: Vector3 = (s[mini(i + 1, s.size() - 1)][0] - s[maxi(i - 1, 0)][0]).normalized(); var x := d.cross(Vector3.FORWARD if absf(d.z) < 0.9 else Vector3.UP).normalized(); var y := x.cross(d); var l := PackedVector3Array()
			for j in sides: var t := TAU * j / sides; l.append(s[i][0] + (x * cos(t) + y * sin(t)) * s[i][1])
			rows.append(l)
		skin(rows, true, colour)
	## Hard edged block; top: share of the length and width that the upper face keeps, and how far it slides back.
	func block(centre: Vector3, size: Vector3, colour: Color, top := Vector3(1, 1, 0), base := false) -> void:
		var b := size * 0.5; var q := PackedVector3Array()
		for y in 2:
			for s: Vector2 in [Vector2(-1, -1), Vector2(1, -1), Vector2(1, 1), Vector2(-1, 1)]: q.append(centre + Vector3(s.x * b.x * (top.y if y else 1.0), -b.y if y == 0 else b.y, s.y * b.z * (top.x if y else 1.0) + (top.z if y else 0.0)))
		var f := [[0, 1, 5, 4], [1, 2, 6, 5], [2, 3, 7, 6], [3, 0, 4, 7], [4, 5, 6, 7]]
		if base: f.append([3, 2, 1, 0])
		for l: Array in f:
			var m := (q[l[2]] - q[l[0]]).cross(q[l[1]] - q[l[3]]); if m.dot((q[l[0]] + q[l[2]]) * 0.5 - centre) < 0.0: m = -m
			var i := p.size(); for k: int in l: vert(q[k], m, Color(colour.r, colour.g, colour.b, colour.a * (0.8 if q[k].y < centre.y else 1.0)))
			face(i, i + 2, i + 1); face(i, i + 3, i + 2)
	## Flat quad (four corners in order).
	func quad(a_: Vector3, b_: Vector3, c_: Vector3, d_: Vector3, colour: Color) -> void:
		var m := (c_ - a_).cross(b_ - d_); var i := p.size(); vert(a_, m, colour, Vector2(0, 0)); vert(b_, m, colour, Vector2(1, 0)); vert(c_, m, colour, Vector2(1, 1)); vert(d_, m, colour, Vector2(0, 1)); face(i, i + 2, i + 1); face(i, i + 3, i + 2)
	## A sprite of the soft mesh: always faces the eye. kind 1 puff, 2 lamp, 4 moth.
	func puff(kind: int, q: Vector3, size: float, colour: Color, phase := 0.0, life := 1.0, speed := Vector3.ZERO, fall := 0.0) -> void:
		var i := p.size(); var was := part; var b := hinge; part = Vector4(kind, phase, life, size); hinge = q
		for t: Vector2 in [Vector2(0, 0), Vector2(1, 0), Vector2(1, 1), Vector2(0, 1)]:
			vert(q, Vector3.UP, colour, t); var k := v.size() - 4; v[k] = speed.x; v[k + 1] = speed.y; v[k + 2] = speed.z; v[k + 3] = fall
		face(i, i + 1, i + 2); face(i, i + 2, i + 3); part = was; hinge = b

static func shade(c: Color, k: float) -> Color: return Color(c.r * k, c.g * k, c.b * k, c.a)
static func grey(v: float, warm := 0.0) -> Color: return Color(v * (1.0 + warm), v, v * (1.0 - warm))

# ---------------------------------------------------------------- birds
## wing: [span from the shoulder, front edge z, back edge z, lift] from shoulder to tip; wrist: metres from the shoulder; top, under: functions (span share, chord share) -> Color
static func _wings(b: Shape, shoulder: Vector3, wing: Array, wrist: float, top: Callable) -> void:
	var span: float = wing[-1][0]
	for side: float in [1.0, -1.0]:
		var rows := []
		for w: Array in wing:
			var l := PackedVector3Array(); var chord: float = w[2] - w[1]
			for k in 3: var u: float = [0.0, 0.35, 1.0][k]; l.append(Vector3(side * (shoulder.x + w[0]), shoulder.y + w[3] + chord * [0.0, 0.10, 0.0][k], shoulder.z + w[1] + chord * u))
			rows.append(l)
		b.mat = FEATHER; b.hinge = Vector3(shoulder.x, shoulder.y, shoulder.z)
		b.skin(rows, false, func(_p: Vector3, _n: Vector3, i: int, j: int) -> Color: return top.call(float(wing[i][0]) / span, [0.0, 0.35, 1.0][j]), func(i: int, _j: int, _q: Vector3) -> void: var s: float = wing[i][0]; b.part = Vector4(1, s, smoothstep(wrist * 0.8, wrist * 1.25, s), wrist), side > 0.0)
		b.part = Vector4.ZERO

## Laughing gull: 1.05 m from tip to tip, slate back, black hand, white tail and belly, dark hood
static func gull() -> Shape:
	var b := Shape.new(); b.mat = FEATHER; var white := grey(0.72); var slate := Color(0.17, 0.18, 0.20); var hood := grey(0.035)
	b.body([[-0.205, 0.012, 0.004, 0.004], [-0.165, 0.014, 0.012, 0.012], [-0.125, 0.016, 0.028, 0.030], [-0.075, 0.008, 0.038, 0.034], [0.00, 0.0, 0.050, 0.044, 0.050], [0.09, 0.004, 0.036, 0.030, 0.030], [0.16, 0.008, 0.012, 0.008]], 6, func(q: Vector3, m: Vector3, i: int, _j: int) -> Color:
		if i == 0: return Color(0.20, 0.03, 0.025)
		if i < 3: return hood
		return shade(white, 0.82) if m.y < 0.25 or i >= 5 or i == 3 else slate)
	b.quad(Vector3(-0.012, 0.010, 0.13), Vector3(0.012, 0.010, 0.13), Vector3(0.062, 0.006, 0.245), Vector3(-0.062, 0.006, 0.245), white)
	_wings(b, Vector3(0.036, 0.022, -0.02), [[0.0, -0.075, 0.075, 0.0], [0.10, -0.095, 0.062, 0.012], [0.20, -0.108, 0.040, 0.016], [0.30, -0.080, 0.036, 0.010], [0.40, -0.028, 0.050, 0.002], [0.485, 0.040, 0.062, -0.004]], 0.19, func(s: float, u: float) -> Color:
		if s > 0.72: return grey(0.03)
		return white if u > 0.9 else slate)
	return b

## Brown pelican: 2.0 m across, 1.3 m long, neck drawn back in flight, long bill with the pouch, silver-brown back, pale head
static func pelican() -> Shape:
	var b := Shape.new(); b.mat = FEATHER; var brown := Color(0.115, 0.095, 0.078); var silver := Color(0.24, 0.22, 0.20); var dark := Color(0.045, 0.038, 0.034); var pale := Color(0.62, 0.55, 0.36)
	b.body([[-0.40, 0.055, 0.030, 0.045, 0.060], [-0.30, 0.04, 0.085, 0.085, 0.10], [-0.10, 0.02, 0.125, 0.10, 0.12], [0.12, 0.02, 0.115, 0.085, 0.10], [0.32, 0.03, 0.055, 0.045, 0.045], [0.40, 0.03, 0.02, 0.012]], 7, func(_q: Vector3, m: Vector3, i: int, _j: int) -> Color: return shade(silver, 0.8) if m.y > 0.3 and i > 0 else dark if i > 0 else brown)
	b.body([[-0.60, 0.115, 0.012, 0.016], [-0.555, 0.12, 0.042, 0.045], [-0.47, 0.12, 0.048, 0.050], [-0.38, 0.09, 0.050, 0.060], [-0.28, 0.05, 0.045, 0.060]], 6, func(_q: Vector3, m: Vector3, i: int, _j: int) -> Color: return pale if i < 3 else Color(0.40, 0.36, 0.30) if m.y > 0.0 else brown)
	b.mat = SKIN; b.body([[-0.955, 0.055, 0.006, 0.006], [-0.80, 0.075, 0.017, 0.010, 0.022], [-0.68, 0.095, 0.022, 0.012, 0.040], [-0.575, 0.115, 0.022, 0.014, 0.045]], 5, func(_q: Vector3, m: Vector3, _i: int, _j: int) -> Color: return Color(0.30, 0.25, 0.17) if m.y > 0.0 else Color(0.10, 0.075, 0.05))
	b.mat = FEATHER; b.quad(Vector3(-0.03, 0.03, 0.34), Vector3(0.03, 0.03, 0.34), Vector3(0.085, 0.02, 0.52), Vector3(-0.085, 0.02, 0.52), dark)
	var tone := func(s: float, u: float) -> Color: return dark if s > 0.62 or u > 0.9 else silver if u < 0.3 else brown
	_wings(b, Vector3(0.085, 0.07, -0.05), [[0.0, -0.17, 0.16, 0.0], [0.16, -0.215, 0.15, 0.022], [0.36, -0.255, 0.115, 0.038], [0.52, -0.235, 0.095, 0.036], [0.68, -0.175, 0.10, 0.026], [0.80, -0.11, 0.075, 0.016]], 0.40, tone)
	for side: float in [1.0, -1.0]:                       # open fingers at the end of the hand
		for k in 4:
			var z := -0.11 + k * 0.05; var s := 0.795 - k * 0.022; var e := 0.945 - k * 0.030; var q := Vector3(side * (0.085 + s), 0.086, -0.05 + z); var i := b.p.size(); b.hinge = Vector3(0.085, 0.07, -0.05)
			b.part = Vector4(1, s, 1, 0.40); b.vert(q, Vector3.UP, dark); b.vert(q + Vector3(0, 0, 0.046), Vector3.UP, dark); b.part = Vector4(1, e, 1, 0.40); b.vert(Vector3(side * (0.085 + e), 0.10 - k * 0.006, -0.05 + z + 0.055 + k * 0.018), Vector3.UP, dark); b.face(i, i + 1, i + 2)
	b.part = Vector4.ZERO; return b

## Magnificent frigatebird: 2.3 m across, black, hands bent like a bow, tail like open scissors
static func frigate() -> Shape:
	var b := Shape.new(); b.mat = FEATHER; var black := grey(0.018); b.body([[-0.48, -0.01, 0.006, 0.006], [-0.36, 0.0, 0.013, 0.013], [-0.32, 0.01, 0.030, 0.030], [-0.20, 0.0, 0.055, 0.050], [0.02, 0.0, 0.065, 0.050, 0.060], [0.26, 0.0, 0.026, 0.02], [0.34, 0.0, 0.01, 0.008]], 6, func(_q: Vector3, _m: Vector3, i: int, _j: int) -> Color: return grey(0.30) if i < 2 else black)
	for s: float in [1.0, -1.0]: b.quad(Vector3(0, 0.005, 0.24), Vector3(s * 0.03, 0.005, 0.24), Vector3(s * 0.15, 0.0, 0.66), Vector3(s * 0.045, 0.0, 0.46), black)
	_wings(b, Vector3(0.045, 0.03, -0.10), [[0.0, -0.08, 0.13, 0.0], [0.22, -0.17, 0.05, 0.03], [0.44, -0.245, -0.055, 0.045], [0.66, -0.17, -0.035, 0.03], [0.90, -0.005, 0.085, 0.0], [1.11, 0.165, 0.19, -0.03]], 0.44, func(_s: float, _u: float) -> Color: return black)
	return b

## Pigeon: 0.65 m across, two dark bars, pale rump
static func pigeon() -> Shape:
	var b := Shape.new(); b.mat = FEATHER; var g := Color(0.21, 0.23, 0.27); var neck := Color(0.07, 0.10, 0.11)
	b.body([[-0.165, 0.075, 0.003, 0.004], [-0.145, 0.078, 0.013, 0.014], [-0.115, 0.078, 0.021, 0.022], [-0.08, 0.045, 0.030, 0.036], [-0.01, 0.0, 0.050, 0.044], [0.08, -0.008, 0.026, 0.020], [0.10, -0.01, 0.022, 0.006]], 5, func(_q: Vector3, m: Vector3, i: int, _j: int) -> Color: return grey(0.10) if i < 1 else neck if i < 4 else g if m.y > -0.2 else shade(g, 0.7))
	b.quad(Vector3(-0.022, -0.01, 0.085), Vector3(0.022, -0.01, 0.085), Vector3(0.050, -0.018, 0.185), Vector3(-0.050, -0.018, 0.185), shade(g, 0.55))
	_wings(b, Vector3(0.036, 0.020, -0.03), [[0.0, -0.06, 0.07, 0.0], [0.09, -0.080, 0.050, 0.006], [0.18, -0.055, 0.045, 0.004], [0.285, 0.020, 0.052, 0.0]], 0.095, func(s: float, u: float) -> Color: return shade(g, 0.35) if u > 0.9 or s > 0.9 else shade(g, 1.35))
	b.mat = SKIN
	for s: float in [1.0, -1.0]: b.part = Vector4.ZERO; b.quad(Vector3(s * 0.016, -0.03, 0.0), Vector3(s * 0.022, -0.03, 0.0), Vector3(s * 0.022, -0.105, -0.012), Vector3(s * 0.016, -0.105, -0.012), Color(0.35, 0.08, 0.06))
	return b

## Bottlenose dolphin, 2.6 m: grey back, pale belly, beak, sickle fin, level flukes. Bends in the shader (part 6).
static func dolphin() -> Shape:
	var b := Shape.new(); b.mat = SKIN; var top := Color(0.075, 0.088, 0.10); var low := Color(0.42, 0.42, 0.41)
	var bend := func(_i: int, _j: int, q: Vector3) -> void: var t := maxf(q.z, 0.0) / 1.3; var f := maxf(-q.z, 0.0) / 1.3; b.part = Vector4(6, t * t, f * f, 0)
	b.body([[-1.30, -0.055, 0.012, 0.010], [-1.24, -0.05, 0.040, 0.026, 0.030], [-1.12, -0.045, 0.052, 0.034, 0.038], [-1.06, -0.02, 0.085, 0.10, 0.075], [-0.92, 0.0, 0.140, 0.155, 0.125], [-0.62, 0.0, 0.195, 0.20, 0.195], [-0.20, 0.0, 0.225, 0.215, 0.235], [0.22, 0.01, 0.190, 0.185, 0.200], [0.62, 0.03, 0.105, 0.125, 0.125], [0.95, 0.04, 0.045, 0.070, 0.070], [1.18, 0.045, 0.022, 0.030], [1.30, 0.045, 0.010, 0.010]], 9, func(_q: Vector3, m: Vector3, _i: int, _j: int) -> Color: return top.lerp(low, smoothstep(0.05, -0.75, m.y)), bend)
	var fin := func(rows: Array, c: Color) -> void: b.skin(rows, false, c, bend)
	fin.call([PackedVector3Array([Vector3(0, 0.20, -0.16), Vector3(0.012, 0.20, 0.0), Vector3(0, 0.185, 0.17)]), PackedVector3Array([Vector3(0, 0.33, -0.01), Vector3(0.008, 0.33, 0.07), Vector3(0, 0.31, 0.15)]), PackedVector3Array([Vector3(0, 0.425, 0.15), Vector3(0.003, 0.425, 0.17), Vector3(0, 0.42, 0.185)])], shade(top, 0.9))
	for s: float in [1.0, -1.0]:
		fin.call([PackedVector3Array([Vector3(s * 0.12, -0.13, -0.72), Vector3(s * 0.13, -0.15, -0.52)]), PackedVector3Array([Vector3(s * 0.28, -0.24, -0.58), Vector3(s * 0.27, -0.24, -0.42)]), PackedVector3Array([Vector3(s * 0.38, -0.31, -0.38), Vector3(s * 0.37, -0.31, -0.34)])], shade(top, 0.8))
		fin.call([PackedVector3Array([Vector3(0, 0.05, 1.10), Vector3(0, 0.045, 1.28)]), PackedVector3Array([Vector3(s * 0.17, 0.05, 1.18), Vector3(s * 0.14, 0.045, 1.33)]), PackedVector3Array([Vector3(s * 0.32, 0.045, 1.36), Vector3(s * 0.31, 0.045, 1.40)])], shade(top, 0.8))
	b.part = Vector4.ZERO; return b

# ---------------------------------------------------------------- people on boats and scooters: whole bodies with joints where they belong, seen from 20 m and more
## j: hips, chest (base of the neck), head, then [knee, foot] and [elbow, hand] for left and right
static func person(b: Shape, j: Dictionary, skin_: Color, shirt: Color, short_: Color, hair: Color, detail := 6) -> void:
	var up: Vector3 = (j.chest - j.hips).normalized(); var right: Vector3 = j.get("right", Vector3.RIGHT); var back := right.cross(up); var rows := []
	for s: Array in [[-0.09, 0.115, 0.085], [0.0, 0.165, 0.115], [0.16, 0.140, 0.095], [0.34, 0.175, 0.115], [0.47, 0.190, 0.095], [0.54, 0.095, 0.065], [0.60, 0.052, 0.055]]:
		var l := PackedVector3Array(); var c: Vector3 = j.hips + (j.chest - j.hips) * (s[0] / 0.54)
		for k in detail + 1: var t := TAU * k / (detail + 1); l.append(c + right * cos(t) * s[1] - back * sin(t) * s[2])
		rows.append(l)
	b.mat = DULL; b.skin(rows, true, func(_q: Vector3, _m: Vector3, i: int, _k: int) -> Color: return short_ if i < 2 else shirt if i < 6 else skin_)
	var h: Vector3 = j.head; rows = []
	for s: Array in [[-0.135, 0.045, 0.050, 0.0], [-0.10, 0.058, 0.068, -0.02], [-0.03, 0.074, 0.092, -0.012], [0.04, 0.080, 0.100, 0.0], [0.09, 0.064, 0.080, 0.006], [0.122, 0.012, 0.016, 0.008]]:
		var l := PackedVector3Array()
		for k in detail + 1: var t := TAU * k / (detail + 1) + PI * 0.5; l.append(h + up * s[0] + right * cos(t) * s[1] + back * (-sin(t) * s[2] + s[3]))
		rows.append(l)
	b.skin(rows, true, func(q: Vector3, _m: Vector3, i: int, _k: int) -> Color: return hair if i >= 4 or (q - h).dot(back) > 0.015 and i > 0 else skin_)
	for s in 2:
		var e := 1.0 if s else -1.0; var hip: Vector3 = j.hips + right * e * 0.085 - up * 0.04; var knee: Vector3 = j.knee[s]; var foot: Vector3 = j.foot[s]; var mid := hip.lerp(knee, 0.62)
		b.limb([[hip, 0.088], [mid, 0.082]], detail - 1, short_); b.limb([[hip.lerp(knee, 0.55), 0.062], [knee, 0.050], [knee.lerp(foot, 0.35), 0.052], [foot, 0.034]], detail - 1, skin_)
		var toe := foot - back * 0.13 - up * 0.04; b.limb([[foot + back * 0.07 - up * 0.03, 0.030], [foot - up * 0.02, 0.044], [toe, 0.030]], detail - 2, grey(0.42) if s else grey(0.44))
		var sh: Vector3 = j.chest + right * e * 0.170 - up * 0.075; var elbow: Vector3 = j.elbow[s]; var hand: Vector3 = j.hand[s]
		b.limb([[sh, 0.052], [sh.lerp(elbow, 0.6), 0.050]], detail - 1, shirt); b.limb([[sh.lerp(elbow, 0.5), 0.040], [elbow, 0.034], [hand, 0.024], [hand + (hand - elbow).normalized() * 0.09, 0.026]], detail - 2, skin_)

static func _standing(at_: Vector3, reach: Vector3) -> Dictionary:             # at the wheel: feet, then hands forward
	return {"hips": at_ + Vector3(0, 0.95, 0.02), "chest": at_ + Vector3(0, 1.45, -0.03), "head": at_ + Vector3(0, 1.66, -0.07), "knee": [at_ + Vector3(-0.12, 0.50, -0.05), at_ + Vector3(0.12, 0.50, -0.03)], "foot": [at_ + Vector3(-0.13, 0.08, 0.02), at_ + Vector3(0.14, 0.08, 0.06)], "elbow": [at_ + Vector3(-0.28, 1.13, -0.10), at_ + Vector3(0.28, 1.13, -0.10)], "hand": [at_ + reach + Vector3(-0.16, 0, 0), at_ + reach + Vector3(0.16, 0, 0)]}

# ---------------------------------------------------------------- boats
## Hull by stations from the stern to the stem: [z, half width at the rail, at the chine, height of rail, chine, keel]. Gives the outside, the rail and the inside down to `floor_`.
static func _hull(b: Shape, st: Array, lip: float, floor_: float, colour: Variant, inside: Color) -> void:
	var out := []; var cap := []; var ins := []
	for s: Array in st:
		var z: float = s[0]; var w: float = s[1]; var k: float = s[2]; var mid := lerpf(w, k, 0.5) + 0.02 * w
		out.append(PackedVector3Array([Vector3(-w, s[3], z), Vector3(-mid, lerpf(s[3], s[4], 0.5), z), Vector3(-k, s[4], z), Vector3(0, s[5], z), Vector3(k, s[4], z), Vector3(mid, lerpf(s[3], s[4], 0.5), z), Vector3(w, s[3], z)]))
		var i := maxf(w - lip, 0.0); cap.append([PackedVector3Array([Vector3(-w, s[3], z), Vector3(-i, s[3] + 0.02, z)]), PackedVector3Array([Vector3(i, s[3] + 0.02, z), Vector3(w, s[3], z)])])
		var f := minf(floor_, s[3] - 0.05); ins.append(PackedVector3Array([Vector3(-i, s[3] + 0.02, z), Vector3(-i * 0.94, f, z), Vector3(i * 0.94, f, z), Vector3(i, s[3] + 0.02, z)]))
	b.skin(out, false, colour, Callable(), true)
	var white := grey(0.72); var was := b.mat; b.mat = PAINT
	for side in 2: b.skin(cap.map(func(x: Array) -> PackedVector3Array: return x[side]), false, white, Callable(), true)
	b.skin(ins, false, func(q: Vector3, _m: Vector3, _i: int, _j: int) -> Color: return Color(inside.r, inside.g, inside.b, 0.55 if q.y < float(st[0][3]) - 0.1 else 0.9), Callable(), false)
	var a: Array = st[0]; b.mat = was; var i0 := b.p.size(); var z0: float = a[0]; var t := [Vector3(-a[1], a[3], z0), Vector3(a[1], a[3], z0), Vector3(a[2], a[4], z0), Vector3(0, a[5], z0), Vector3(-a[2], a[4], z0)]
	for q: Vector3 in t: b.vert(q, Vector3.BACK, colour.call(q, Vector3.BACK, 0, 0) if colour is Callable else colour)
	for k in 3: b.face(i0, i0 + k + 1, i0 + k + 2)

static func _outboard(b: Shape, at_: Vector3, c: Color) -> void:
	b.mat = PAINT; b.body([[at_.z - 0.22, at_.y + 0.42, 0.13, 0.12, 0.30], [at_.z - 0.10, at_.y + 0.44, 0.19, 0.22, 0.36], [at_.z + 0.22, at_.y + 0.44, 0.17, 0.18, 0.34], [at_.z + 0.36, at_.y + 0.42, 0.08, 0.08, 0.18]], 6, c); b.block(at_ + Vector3(0, -0.15, 0.02), Vector3(0.12, 0.75, 0.30), shade(c, 0.8))

## Centre console, 8.6 m, planing: deep V, flared bow, console with screen, hard top on pipes, two outboards, two people
static func speedboat() -> Shape:
	var b := Shape.new(); b.mat = TINT
	var st := [[4.0, 1.22, 1.12, 0.92, 0.18, -0.30], [2.0, 1.32, 1.16, 0.95, 0.20, -0.32], [0.0, 1.35, 1.12, 1.02, 0.26, -0.28], [-1.8, 1.28, 0.90, 1.14, 0.40, -0.16], [-3.0, 1.02, 0.55, 1.26, 0.62, 0.08], [-3.9, 0.55, 0.20, 1.36, 0.92, 0.50], [-4.4, 0.05, 0.02, 1.42, 1.25, 1.05]]
	_hull(b, st, 0.16, 0.45, func(q: Vector3, _m: Vector3, _i: int, _j: int) -> Color: return Color(1, 1, 1) if q.y > 0.35 else Color(0.35, 0.35, 0.36), grey(0.62, 0.03))
	b.mat = PAINT; var white := grey(0.70); b.block(Vector3(0, 1.0, -0.05), Vector3(0.95, 1.10, 1.0), white, Vector3(0.72, 0.86, 0.06)); b.block(Vector3(0, 0.75, -0.85), Vector3(0.80, 0.55, 0.55), grey(0.60), Vector3(0.9, 0.95, 0.02)); b.block(Vector3(0, 0.85, 1.55), Vector3(1.05, 0.85, 0.55), white); b.block(Vector3(0, 1.33, 1.50), Vector3(1.05, 0.12, 0.50), Color(0.55, 0.52, 0.46))
	b.mat = GLASS; b.quad(Vector3(-0.42, 1.52, -0.36), Vector3(0.42, 1.52, -0.36), Vector3(0.36, 2.02, -0.10), Vector3(-0.36, 2.02, -0.10), Color(0.05, 0.06, 0.065))
	b.mat = METAL
	for s: float in [1.0, -1.0]: b.limb([[Vector3(s * 0.50, 0.45, -0.30), 0.028], [Vector3(s * 0.62, 2.50, 0.05), 0.028]], 4, grey(0.6)); b.limb([[Vector3(s * 0.50, 0.45, 0.95), 0.028], [Vector3(s * 0.62, 2.50, 0.95), 0.028]], 4, grey(0.6)); b.limb([[Vector3(s * 0.62, 2.62, 1.10), 0.014], [Vector3(s * 1.10, 4.3, 2.0), 0.008]], 3, grey(0.7))
	b.mat = PAINT; var top := []
	for z: float in [-0.75, -0.2, 0.7, 1.35]: var e := 0.0 if absf(z - 0.3) < 0.6 else -0.05; top.append(PackedVector3Array([Vector3(-0.88, 2.50 + e, z), Vector3(-0.5, 2.60 + e, z), Vector3(0.5, 2.60 + e, z), Vector3(0.88, 2.50 + e, z)]))
	b.skin(top, false, white); b.quad(Vector3(-0.88, 2.44, -0.75), Vector3(0.88, 2.44, -0.75), Vector3(0.88, 2.44, 1.35), Vector3(-0.88, 2.44, 1.35), Color(0.45, 0.46, 0.46, 0.7))
	for s: float in [1.0, -1.0]: _outboard(b, Vector3(s * 0.42, 0.62, 4.25), grey(0.62) if s > 0 else grey(0.60))
	person(b, _standing(Vector3(-0.12, 0.45, 0.95), Vector3(0, 1.08, -0.42)), Color(0.36, 0.20, 0.13), Color(0.55, 0.57, 0.58), Color(0.05, 0.07, 0.12), Color(0.04, 0.03, 0.02), 5)
	return b

## Sloop, 11 m, reaching: both sails full, crew of one at the wheel
static func sail() -> Shape:
	var b := Shape.new(); b.mat = PAINT; var white := grey(0.72)
	_hull(b, [[5.2, 1.25, 0.85, 1.05, 0.15, -0.05], [3.0, 1.68, 1.25, 1.03, 0.0, -0.35], [0.5, 1.80, 1.30, 1.08, -0.1, -0.5], [-2.0, 1.45, 0.85, 1.18, 0.0, -0.45], [-4.0, 0.72, 0.30, 1.32, 0.2, -0.25], [-5.5, 0.04, 0.02, 1.45, 0.8, 0.45]], 0.12, 0.95, func(q: Vector3, _m: Vector3, _i: int, _j: int) -> Color: return Color(0.04, 0.10, 0.22) if q.y < 0.18 else white, grey(0.55, 0.05))
	b.block(Vector3(0, 1.30, -0.9), Vector3(1.9, 0.55, 4.2), white, Vector3(0.80, 0.72, 0.25)); b.mat = GLASS
	for s: float in [1.0, -1.0]: b.quad(Vector3(s * 0.90, 1.24, -2.0), Vector3(s * 0.90, 1.24, 0.5), Vector3(s * 0.79, 1.45, 0.5), Vector3(s * 0.79, 1.45, -1.7), Color(0.03, 0.035, 0.04))
	b.mat = METAL; b.limb([[Vector3(0, 1.4, -1.1), 0.085], [Vector3(0, 9.0, -0.95), 0.075], [Vector3(0, 15.3, -0.75), 0.045]], 5, grey(0.62)); b.limb([[Vector3(0, 2.35, -1.0), 0.07], [Vector3(0.95, 2.45, 3.5), 0.055]], 5, grey(0.62))
	for s: float in [1.0, -1.0]: b.limb([[Vector3(s * 1.6, 1.1, -0.6), 0.012], [Vector3(s * 0.75, 8.6, -0.85), 0.012], [Vector3(0, 14.9, -0.76), 0.010]], 3, grey(0.5))
	b.mat = CLOTH; var sheet := func(foot: Vector3, clew: Vector3, head: Vector3, belly: float, roach: float) -> Array:
		var rows := []
		for i in 7:
			var t := i / 6.0; var luff := foot.lerp(head, t); var leech := clew.lerp(head, t) + (clew - foot).normalized() * sin(t * PI) * roach; var l := PackedVector3Array()
			for k in 5: var u := k / 4.0; l.append(luff.lerp(leech, u) + Vector3(1, 0, 0.15) * sin(minf(u * 1.25, 1.0) * PI) * belly * (1.0 - t * 0.75) * leech.distance_to(luff) * 0.25)
			rows.append(l)
		return rows
	var cloth := func(_q: Vector3, _m: Vector3, i: int, _j: int) -> Color: return Color(0.78, 0.77, 0.73, 1.0) if i % 2 else Color(0.74, 0.73, 0.69, 1.0)
	b.skin(sheet.call(Vector3(0, 2.55, -0.92), Vector3(0.95, 2.6, 3.45), Vector3(0, 15.0, -0.72), 0.55, 0.65), false, cloth); b.skin(sheet.call(Vector3(0, 1.75, -5.3), Vector3(1.25, 2.2, -0.35), Vector3(0, 13.6, -0.9), 0.75, 0.05), false, cloth)
	person(b, _standing(Vector3(-0.3, 0.95, 3.6), Vector3(0, 0.98, -0.40)), Color(0.42, 0.25, 0.17), Color(0.50, 0.08, 0.06), Color(0.35, 0.33, 0.28), Color(0.20, 0.13, 0.06), 5); return b

## Motor yacht, 27 m: raked decks set back one over the other, dark bands of glass, open bridge with arch, tender crane left out
static func yacht() -> Shape:
	var b := Shape.new(); b.mat = PAINT; var white := grey(0.74)
	_hull(b, [[13.2, 2.9, 2.6, 1.9, 0.2, -0.9], [8.0, 3.15, 2.8, 2.2, 0.2, -1.2], [1.0, 3.2, 2.7, 2.7, 0.2, -1.4], [-6.0, 2.8, 1.9, 3.2, 0.35, -1.1], [-10.0, 1.75, 0.8, 3.6, 0.8, -0.6], [-13.5, 0.06, 0.03, 3.95, 2.2, 1.4]], 0.25, 1.7, func(q: Vector3, _m: Vector3, _i: int, _j: int) -> Color: return Color(0.03, 0.035, 0.05) if q.y < 0.45 else white, grey(0.45, 0.08))
	var deck := func(z0: float, z1: float, w: float, y: float, h_: float, rake: float, dark: float) -> void:       # walls lean in; the band of glass is a skin a hand's width outside them
		b.mat = PAINT; var c := Vector3(0, y + h_ * 0.5, (z0 + z1) * 0.5); b.block(c, Vector3(w * 2.0, h_, z1 - z0), white, Vector3(1.0 - rake * 0.55 / (z1 - z0), 0.88, rake * 0.25)); b.mat = GLASS
		var o := 0.03; var q := func(s: float, z: float, t: float) -> Vector3: var k := 1.0 - rake * 0.55 / (z1 - z0); return Vector3(s * (w * lerpf(1.0, 0.88, t) + o), y + h_ * t, c.z + (z - c.z) * lerpf(1.0, k, t) + rake * 0.25 * t)
		for s: float in [1.0, -1.0]: b.quad(q.call(s, z0 + 0.4, 0.32), q.call(s, z1 - dark, 0.32), q.call(s, z1 - dark, 0.74), q.call(s, z0 + 0.4, 0.74), Color(0.02, 0.025, 0.03))
		b.quad(q.call(-0.95, z0 - o, 0.32), q.call(0.95, z0 - o, 0.32), q.call(0.92, z0 - o, 0.80), q.call(-0.92, z0 - o, 0.80), Color(0.02, 0.025, 0.03)); b.mat = PAINT; b.block(Vector3(0, y + h_ + 0.07, c.z + 0.7), Vector3(w * 1.95, 0.14, z1 - z0 + 0.9), white)
	deck.call(-6.4, 8.0, 2.65, 2.6, 2.3, 3.2, 1.2); deck.call(-2.6, 6.2, 2.25, 5.0, 2.1, 2.6, 0.9); b.block(Vector3(0, 7.45, 0.4), Vector3(3.7, 0.5, 5.2), white, Vector3(0.9, 0.95, 0.1)); b.mat = GLASS; b.quad(Vector3(-1.6, 7.7, -2.1), Vector3(1.6, 7.7, -2.1), Vector3(1.5, 8.2, -1.7), Vector3(-1.5, 8.2, -1.7), Color(0.03, 0.035, 0.04))
	b.mat = PAINT
	for s: float in [1.0, -1.0]: b.limb([[Vector3(s * 1.75, 7.2, 3.1), 0.22], [Vector3(s * 1.55, 9.0, 2.4), 0.16]], 5, white)
	b.block(Vector3(0, 9.15, 2.5), Vector3(3.9, 0.18, 1.7), white); b.body([[2.2, 9.6, 0.05, 0.28, 0.3], [2.4, 9.6, 0.34, 0.34], [2.8, 9.6, 0.34, 0.34], [3.0, 9.6, 0.05, 0.28, 0.3]], 6, white); b.limb([[Vector3(0, 9.2, 2.2), 0.05], [Vector3(0, 11.6, 2.6), 0.02]], 3, grey(0.6)); b.block(Vector3(0, 1.62, 11.0), Vector3(5.2, 0.12, 4.2), Color(0.34, 0.22, 0.12))
	b.mat = METAL
	for s: float in [1.0, -1.0]: b.limb([[Vector3(s * 0.4, 4.75, -12.9), 0.03], [Vector3(s * 2.0, 4.25, -9.8), 0.03], [Vector3(s * 2.75, 3.9, -6.2), 0.03]], 3, grey(0.6))
	return b

## Water taxi, 14 m: two floats, long roof on posts, benches, open sides, passengers as rows of heads and shoulders
static func taxi() -> Shape:
	var b := Shape.new(); b.mat = PAINT; var yellow := Color(0.62, 0.36, 0.03); var white := grey(0.70)
	b.body([[-7.2, 0.45, 0.04, 0.25, 0.1], [-6.2, 0.25, 0.42, 0.40, 0.45], [0.0, 0.2, 0.50, 0.45, 0.5], [6.6, 0.2, 0.50, 0.45, 0.5], [6.9, 0.2, 0.2, 0.3]], 6, func(q: Vector3, _m: Vector3, _i: int, _j: int) -> Color: return Color(0.05, 0.06, 0.08) if q.y < 0.2 else white)
	var half := b.p.size(); var tris_ := b.ix.size()                         # the pair of floats: move the first one out, copy it over
	for i in half: b.p[i] += Vector3(1.45, 0, 0)
	for i in half: b.vert(Vector3(-b.p[i].x, b.p[i].y, b.p[i].z), Vector3(-b.n[i].x, b.n[i].y, b.n[i].z), b.c[i])
	for i in range(0, tris_, 3): b.face(b.ix[i] + half, b.ix[i + 2] + half, b.ix[i + 1] + half)
	b.block(Vector3(0, 0.78, 0), Vector3(4.1, 0.25, 13.6), yellow, Vector3(1, 1, 0), true); b.block(Vector3(0, 1.30, 0.3), Vector3(4.05, 0.80, 11.6), white); b.block(Vector3(0, 3.12, 0.4), Vector3(4.4, 0.16, 12.4), yellow, Vector3(0.98, 0.96, 0), true); b.block(Vector3(0, 3.24, 0.4), Vector3(4.1, 0.10, 12.0), white, Vector3(0.97, 0.94, 0))
	b.mat = METAL
	for z: float in [-5.2, -2.4, 0.4, 3.2, 6.0]:
		for s: float in [1.0, -1.0]: b.limb([[Vector3(s * 1.95, 1.6, z), 0.045], [Vector3(s * 1.95, 3.1, z), 0.045]], 4, white)
	b.mat = GLASS; b.quad(Vector3(-1.9, 1.7, -5.45), Vector3(1.9, 1.7, -5.45), Vector3(1.85, 3.0, -5.0), Vector3(-1.85, 3.0, -5.0), Color(0.05, 0.06, 0.065)); b.mat = DULL
	var shirts := [Color(0.5, 0.5, 0.5), Color(0.10, 0.16, 0.30), Color(0.45, 0.10, 0.08), Color(0.55, 0.48, 0.30), Color(0.12, 0.28, 0.24)]
	for k in 11: var x: float = [-1.2, 1.25, -0.45, 0.6][k % 4]; var q := Vector3(x, 1.65, -3.6 + k * 0.86); b.body([[q.z - 0.13, q.y + 0.10, 0.12, 0.10, 0.3], [q.z + 0.13, q.y + 0.10, 0.20, 0.16, 0.3]], 5, shirts[(k * 3) % 5]); b.body([[q.z - 0.10, q.y + 0.46, 0.06, 0.08], [q.z + 0.10, q.y + 0.47, 0.08, 0.10]], 5, Color(0.30, 0.18, 0.12) if k % 3 else Color(0.06, 0.045, 0.035))
	_outboard(b, Vector3(0.9, 0.55, 7.05), grey(0.05)); return b

## Jet ski with rider, 3.2 m, nose up
static func ski() -> Shape:
	var b := Shape.new(); b.mat = TINT
	b.body([[-1.70, 0.62, 0.05, 0.06], [-1.35, 0.48, 0.36, 0.18, 0.25], [-0.7, 0.36, 0.55, 0.24, 0.42], [0.4, 0.30, 0.60, 0.20, 0.45], [1.45, 0.28, 0.55, 0.16, 0.40], [1.55, 0.28, 0.35, 0.10, 0.25]], 8, func(q: Vector3, _m: Vector3, _i: int, _j: int) -> Color: return Color(1, 1, 1) if q.y > 0.22 else Color(0.10, 0.10, 0.11))
	b.mat = PAINT; b.body([[-1.05, 0.52, 0.10, 0.08], [-0.75, 0.62, 0.26, 0.28, 0.2], [-0.42, 0.66, 0.24, 0.38, 0.2], [-0.25, 0.62, 0.17, 0.28, 0.2]], 6, grey(0.05)); b.mat = RUBBER; b.body([[-0.15, 0.58, 0.14, 0.18], [0.3, 0.60, 0.20, 0.22], [1.1, 0.56, 0.18, 0.22], [1.3, 0.50, 0.10, 0.10]], 6, grey(0.035)); b.limb([[Vector3(-0.42, 1.06, -0.36), 0.022], [Vector3(0, 1.02, -0.44), 0.03], [Vector3(0.42, 1.06, -0.36), 0.022]], 4, grey(0.03))
	person(b, {"hips": Vector3(0, 0.92, 0.38), "chest": Vector3(0, 1.40, 0.12), "head": Vector3(0, 1.62, 0.02), "knee": [Vector3(-0.34, 0.82, -0.02), Vector3(0.34, 0.82, -0.02)], "foot": [Vector3(-0.40, 0.42, 0.22), Vector3(0.40, 0.42, 0.22)], "elbow": [Vector3(-0.36, 1.10, -0.02), Vector3(0.36, 1.10, -0.02)], "hand": [Vector3(-0.38, 1.08, -0.32), Vector3(0.38, 1.08, -0.32)]}, Color(0.33, 0.18, 0.12), Color(0.50, 0.12, 0.03), Color(0.03, 0.04, 0.06), Color(0.03, 0.022, 0.02), 6); return b

## Cruise ship, 316 m, 62 m high, moored: sheer white bow, balconies in the shader, boats slung under them, bridge wings, funnel, pools and slides on top
static func cruise() -> Shape:
	var b := Shape.new(); b.mat = PAINT; var white := grey(0.70); var blue := Color(0.018, 0.045, 0.12)
	var tone := func(q: Vector3, _m: Vector3, _i: int, _j: int) -> Color: return Color(0.18, 0.03, 0.025) if q.y < 0.6 else blue if q.y < 5.0 else white
	var st := []
	for s: Array in [[156.0, 15.0], [150.0, 19.0], [80.0, 20.0], [-70.0, 20.0], [-105.0, 17.5], [-130.0, 11.0], [-146.0, 4.8], [-157.0, 0.3]]:
		var rows := PackedVector3Array(); var bow := smoothstep(-90.0, -157.0, s[0])
		for side: float in [-1.0, 1.0]:
			var l := [Vector3(side * s[1], 19.0 + bow * 5.0, s[0] - bow * 4.0), Vector3(side * s[1] * lerpf(1.0, 0.80, bow), 11.0, s[0] + bow * 1.0), Vector3(side * s[1] * lerpf(1.0, 0.62, bow), 5.0, s[0] + bow * 5.0), Vector3(side * s[1] * lerpf(1.0, 0.45, bow), 0.5, s[0] + bow * 9.0), Vector3(side * s[1] * lerpf(1.0, 0.4, bow), -1.0, s[0] + bow * 9.0)]
			if side > 0.0: l.reverse()
			for q: Vector3 in l: rows.append(q)
		st.append(rows)
	b.skin(st, false, tone, Callable(), true); b.quad(Vector3(-15, 19, 156), Vector3(15, 19, 156), Vector3(15, 0, 156), Vector3(-15, 0, 156), white)
	b.quad(Vector3(-19, 19, 150), Vector3(19, 19, 150), Vector3(17, 21, -108), Vector3(-17, 21, -108), Color(0.25, 0.30, 0.27)); b.quad(Vector3(-17, 21, -108), Vector3(17, 21, -108), Vector3(1, 24, -156), Vector3(-1, 24, -156), Color(0.22, 0.34, 0.30))
	var wall := func(z0: float, z1: float, w: float, y0: float, y1: float, m: int) -> void:            # both long sides, on the grid of the cabins
		b.mat = m; b.row = y0
		for s: float in [1.0, -1.0]: b.quad(Vector3(s * w, y0, z0), Vector3(s * w, y0, z1), Vector3(s * w, y1, z1), Vector3(s * w, y1, z0), white)
	wall.call(-92.0, 146.0, 20.3, 24.7, 24.7 + 2.85 * 8.0, SHIP); wall.call(-98.0, 148.0, 18.4, 19.0, 24.7, PAINT)                                  # the recessed promenade below the cabins
	b.mat = PAINT
	for r: Array in [[24.7, 28.0, -98.0, -92.0], [28.0, 36.1, -96.0, -90.0], [36.1, 47.5, -93.5, -87.0]]: b.quad(Vector3(-20.3, r[0], r[2]), Vector3(20.3, r[0], r[2]), Vector3(20.3, r[1], r[3]), Vector3(-20.3, r[1], r[3]), white); b.quad(Vector3(-20.3, r[1], r[3]), Vector3(20.3, r[1], r[3]), Vector3(20.3, r[1], r[3] + 9.0), Vector3(-20.3, r[1], r[3] + 9.0), Color(0.3, 0.3, 0.28))
	b.quad(Vector3(-20.3, 24.7, 146), Vector3(20.3, 24.7, 146), Vector3(20.3, 47.5, 146), Vector3(-20.3, 47.5, 146), white); b.block(Vector3(0, 48.0, 28.0), Vector3(41.6, 1.0, 238.0), white, Vector3(1, 1, 0), true)
	b.mat = GLASS                                                                                       # bridge and lounge fronts
	for r: Array in [[33.2, 35.2, -97.5, 22.6], [44.0, 46.6, -91.5, 17.0], [29.5, 31.2, -98.5, 15.0]]: b.quad(Vector3(-r[3], r[0], r[2]), Vector3(r[3], r[0], r[2]), Vector3(r[3], r[1], r[2] - 0.9), Vector3(-r[3], r[1], r[2] - 0.9), Color(0.018, 0.022, 0.026))
	b.mat = PAINT; b.block(Vector3(0, 35.6, -96.0), Vector3(46.0, 0.8, 4.5), white, Vector3(1, 1, 0), true); b.block(Vector3(0, 32.4, -95.5), Vector3(45.6, 1.4, 4.0), white, Vector3(1, 1, 0), true)
	for r: Array in [[-66.0, 34.0, 17.0, 6.0], [-20.0, 46.0, 15.0, 3.2], [40.0, 50.0, 16.0, 4.0], [112.0, 46.0, 17.5, 6.5]]: b.mat = PAINT; b.block(Vector3(0, 48.5 + r[3] * 0.5, r[0]), Vector3(r[2] * 2.0, r[3], r[1]), white, Vector3(0.94, 0.95, 0)); b.mat = GLASS; b.quad(Vector3(r[2] + 0.1, 49.2, r[0] - r[1] * 0.45), Vector3(r[2] + 0.1, 49.2, r[0] + r[1] * 0.45), Vector3(r[2] * 0.96 + 0.1, 47.8 + r[3], r[0] + r[1] * 0.44), Vector3(r[2] * 0.96 + 0.1, 47.8 + r[3], r[0] - r[1] * 0.44), Color(0.02, 0.03, 0.035)); b.quad(Vector3(-r[2] - 0.1, 49.2, r[0] - r[1] * 0.45), Vector3(-r[2] - 0.1, 49.2, r[0] + r[1] * 0.45), Vector3(-r[2] * 0.96 - 0.1, 47.8 + r[3], r[0] + r[1] * 0.44), Vector3(-r[2] * 0.96 - 0.1, 47.8 + r[3], r[0] - r[1] * 0.44), Color(0.02, 0.03, 0.035))
	b.mat = PAINT; var stack := []                                                                      # funnel: swept back, two tones, black pipes
	for s: Array in [[54.0, 9.0, 5.2, 78.0], [62.0, 8.2, 4.6, 81.0], [68.5, 7.0, 4.0, 84.0], [70.0, 6.6, 3.8, 84.8]]: var l := PackedVector3Array(); for k in 10: var t := TAU * k / 10; l.append(Vector3(cos(t) * s[2], s[0], s[3] + sin(t) * s[1])); stack.append(l)
	b.skin(stack, true, func(_q: Vector3, _m: Vector3, i: int, _j: int) -> Color: return blue if i < 3 else grey(0.03), Callable(), true)
	for k in 3: b.limb([[Vector3(-1.8 + k * 1.8, 68.0, 85.0), 0.6], [Vector3(-1.8 + k * 1.8, 72.5, 87.0), 0.55]], 5, grey(0.04))
	b.limb([[Vector3(0, 54, -60), 1.2], [Vector3(0, 66, -56), 0.4]], 5, white); b.body([[-54.0, 57.5, 0.4, 2.0], [-52.5, 57.5, 2.2, 2.4], [-49.5, 57.5, 2.2, 2.4], [-48.0, 57.5, 0.4, 2.0]], 7, white)
	var slide := []; for k in 15: var t := k / 14.0; slide.append([Vector3(cos(t * 15.0) * (7.0 + t * 3.0), 64.0 - t * 13.0, 18.0 + sin(t * 15.0) * 7.0 + t * 8.0), 0.85])
	b.limb(slide, 4, Color(0.55, 0.22, 0.02))
	for k in 9:                                                                                         # lifeboats in a row under the balconies, on the starboard side: the other one is never seen from the causeway
		var z := -72.0 + k * 21.0 + (4.0 if k > 4 else 0.0); b.body([[z - 6.2, 21.6, 0.3, 0.8, 0.4], [z - 4.8, 21.7, 1.7, 1.5, 1.6], [z + 4.8, 21.7, 1.7, 1.5, 1.6], [z + 6.2, 21.6, 0.3, 0.8, 0.4]], 6, func(q: Vector3, _m: Vector3, _i: int, _j: int) -> Color: return Color(0.62, 0.16, 0.02) if q.y > 21.7 else white)
		for i in 24: b.p[b.p.size() - 1 - i].x += 19.6
	return b

# ---------------------------------------------------------------- aircraft
static func _plate(b: Shape, root: Array, tip: Array, thick: float, c: Variant) -> void:          # a wing or fin: [leading point, trailing point] at both ends, with a true section
	var rows := []
	for e: Array in [root, tip]:
		var f: Vector3 = e[0]; var r: Vector3 = e[1]; var up: Vector3 = ((tip[0] - root[0]) as Vector3).cross(r - f).normalized(); var t := thick * f.distance_to(r); var l := PackedVector3Array(); l.append(f); l.append(f.lerp(r, 0.3) + up * t); l.append(r); l.append(f.lerp(r, 0.3) - up * t); rows.append(l)
	b.skin(rows, true, c)

## Two-engined airliner, 38 m, wheels and flaps down, landing lamps lit
static func airliner() -> Shape:
	var b := Shape.new(); b.mat = CABIN; b.row = 0.35; var white := grey(0.72); var teal := Color(0.015, 0.16, 0.20)
	b.body([[-19.0, -0.55, 0.05, 0.05], [-18.3, -0.42, 0.75, 0.70, 0.65], [-16.6, -0.12, 1.55, 1.55, 1.45], [-14.0, 0.0, 1.95, 2.0, 1.95], [10.0, 0.0, 1.95, 2.0, 1.95], [15.0, 0.75, 1.15, 1.35, 1.25], [19.4, 1.35, 0.25, 0.35]], 12, func(q: Vector3, m: Vector3, _i: int, _j: int) -> Color: return teal if q.z > 11.5 and q.y > -0.4 else shade(white, 0.75) if m.y < -0.6 else white)
	b.mat = GLASS; b.quad(Vector3(-0.95, 0.62, -17.15), Vector3(0.95, 0.62, -17.15), Vector3(0.95, 1.12, -16.45), Vector3(-0.95, 1.12, -16.45), Color(0.02, 0.022, 0.025)); b.mat = PAINT; var g := Color(0.42, 0.43, 0.44)
	for s: float in [1.0, -1.0]:
		_plate(b, [Vector3(s * 1.6, -0.9, -4.6), Vector3(s * 1.6, -1.0, 3.2)], [Vector3(s * 6.0, -0.45, -1.4), Vector3(s * 6.0, -0.6, 3.4)], 0.06, g); _plate(b, [Vector3(s * 6.0, -0.45, -1.4), Vector3(s * 6.0, -0.6, 3.4)], [Vector3(s * 17.0, 0.75, 4.8), Vector3(s * 17.0, 0.72, 6.3)], 0.05, g); _plate(b, [Vector3(s * 17.0, 0.75, 4.8), Vector3(s * 17.0, 0.72, 6.3)], [Vector3(s * 17.8, 2.9, 6.6), Vector3(s * 17.8, 2.9, 7.3)], 0.05, teal)
		b.quad(Vector3(s * 2.0, -1.05, 3.1), Vector3(s * 12.0, 0.15, 4.95), Vector3(s * 12.0, -0.30, 5.8), Vector3(s * 2.0, -1.75, 4.3), shade(g, 0.8)); b.quad(Vector3(s * 2.0, -1.0, -4.9), Vector3(s * 15.5, 0.58, 3.7), Vector3(s * 15.5, 0.38, 3.3), Vector3(s * 2.0, -1.35, -5.3), shade(g, 0.9))
		b.body([[-4.9, -2.05, 0.95, 0.98], [-4.6, -2.05, 1.12, 1.12], [-2.6, -2.05, 1.15, 1.15], [-0.6, -2.0, 0.75, 0.75], [0.2, -1.95, 0.3, 0.3]], 9, func(_q: Vector3, _m: Vector3, i: int, _j: int) -> Color: return grey(0.55) if i == 0 else teal if i < 3 else grey(0.25))
		for i in range(b.p.size() - 45, b.p.size()): b.p[i].x += s * 5.75
		var hub := b.p.size(); b.vert(Vector3(s * 5.75, -2.05, -4.6), Vector3.FORWARD, grey(0.02)); for k in 9: b.vert(Vector3(s * 5.75 + cos(TAU * (k + 0.5) / 9) * 0.95, -2.05 + sin(TAU * (k + 0.5) / 9) * 0.98, -4.88), Vector3.FORWARD, grey(0.04))
		for k in 9: b.face(hub, hub + 1 + k, hub + 1 + (k + 1) % 9)
		_plate(b, [Vector3(s * 0.7, 1.35, 15.2), Vector3(s * 0.7, 1.35, 18.6)], [Vector3(s * 6.2, 1.9, 18.0), Vector3(s * 6.2, 1.9, 19.4)], 0.05, g); b.limb([[Vector3(s * 3.0, -1.2, 1.4), 0.14], [Vector3(s * 3.0, -3.6, 1.6), 0.12]], 4, grey(0.4))
		b.mat = RUBBER; b.body([[1.0, -3.7, 0.42, 0.1], [1.25, -3.7, 0.42, 0.5], [1.95, -3.7, 0.42, 0.5], [2.2, -3.7, 0.42, 0.1]], 6, grey(0.03)); for i in range(b.p.size() - 24, b.p.size()): b.p[i].x += s * 3.0
		b.mat = PAINT
	b.limb([[Vector3(0, -1.6, -13.4), 0.1], [Vector3(0, -3.5, -13.5), 0.1]], 4, grey(0.4)); b.mat = RUBBER; b.body([[-13.9, -3.55, 0.25, 0.1], [-13.7, -3.55, 0.25, 0.36], [-13.3, -3.55, 0.25, 0.36], [-13.1, -3.55, 0.25, 0.1]], 6, grey(0.03)); b.mat = PAINT
	_plate(b, [Vector3(0, 1.6, 12.0), Vector3(0, 1.6, 18.2)], [Vector3(0, 8.0, 17.4), Vector3(0, 8.0, 19.8)], 0.045, teal); return b

## The letters of a towed banner, as strokes of ripstop between two rods: [x0, y0, x1, y1] in a box 0.6 wide and 1 high
const GLYPH := {"H": [[0, 0, 0, 1], [.5, 0, .5, 1], [0, .5, .5, .5]], "A": [[0, 0, .25, 1], [.5, 0, .25, 1], [.1, .35, .4, .35]], "P": [[0, 0, 0, 1], [0, 1, .45, 1], [.45, 1, .45, .5], [0, .5, .45, .5]], "Y": [[.25, 0, .25, .5], [.25, .5, 0, 1], [.25, .5, .5, 1]], "O": [[0, 0, 0, 1], [.5, 0, .5, 1], [0, 1, .5, 1], [0, 0, .5, 0]], "U": [[0, 0, 0, 1], [.5, 0, .5, 1], [0, 0, .5, 0]], "R": [[0, 0, 0, 1], [0, 1, .45, 1], [.45, 1, .45, .5], [0, .5, .45, .5], [.2, .5, .5, 0]], "4": [[.4, 0, .4, 1], [.4, 1, 0, .35], [0, .35, .5, .35]], "T": [[.25, 0, .25, 1], [0, 1, .5, 1]], "7": [[0, 1, .5, 1], [.5, 1, .15, 0]]}
## High-winged tail-dragger, 10.7 m across, with its rope and the banner
static func banner() -> Shape:
	var b := Shape.new(); b.mat = PAINT; var y := Color(0.66, 0.36, 0.015)
	b.body([[-2.75, 0.0, 0.18, 0.2], [-2.5, 0.0, 0.38, 0.40], [-1.5, 0.05, 0.42, 0.50, 0.55], [-1.0, 0.15, 0.40, 0.62, 0.65], [0.7, 0.15, 0.38, 0.60, 0.62], [2.0, 0.1, 0.24, 0.36], [4.1, 0.15, 0.05, 0.16]], 8, func(q: Vector3, _m: Vector3, i: int, _j: int) -> Color: return grey(0.03) if (i == 3 or i == 4) and q.y > 0.35 else y)
	for s: float in [1.0, -1.0]:
		_plate(b, [Vector3(0, 0.82, -1.15), Vector3(0, 0.82, 0.45)], [Vector3(s * 5.35, 0.98, -1.10), Vector3(s * 5.35, 0.98, 0.42)], 0.055, y); _plate(b, [Vector3(0, 0.15, 3.1), Vector3(0, 0.15, 4.0)], [Vector3(s * 1.45, 0.15, 3.4), Vector3(s * 1.4, 0.15, 4.1)], 0.03, y); b.mat = METAL; b.limb([[Vector3(s * 0.38, -0.35, -0.7), 0.035], [Vector3(s * 2.6, 0.85, -0.6), 0.03]], 3, grey(0.3)); b.limb([[Vector3(s * 0.35, -0.4, -1.0), 0.05], [Vector3(s * 0.95, -1.15, -1.1), 0.04]], 4, y); b.mat = RUBBER; b.body([[-1.42, -1.18, 0.09, 0.05], [-1.28, -1.18, 0.09, 0.24], [-0.92, -1.18, 0.09, 0.24], [-0.78, -1.18, 0.09, 0.05]], 6, grey(0.03)); for i in range(b.p.size() - 24, b.p.size()): b.p[i].x += s * 1.0
		b.mat = PAINT
	_plate(b, [Vector3(0, 0.25, 3.0), Vector3(0, 0.25, 4.1)], [Vector3(0, 1.35, 3.75), Vector3(0, 1.35, 4.4)], 0.03, y); b.mat = CLOTH
	var x := 58.0; var red := Color(0.45, 0.012, 0.015); var high := 2.1; b.hinge = Vector3(1, 0.12, 0)
	for ch: String in "HAPPY HOUR 4 TO 7":
		if ch == " ": x += 1.5; continue
		for s: Array in GLYPH[ch]:
			var p0 := Vector2(x + s[0] * 1.9, s[1] * high - 1.2); var p1 := Vector2(x + s[2] * 1.9, s[3] * high - 1.2); var d := (p1 - p0).normalized(); var o := d.orthogonal() * 0.17; p0 -= d * 0.17; p1 += d * 0.17; var i := b.p.size()
			for q: Vector2 in [p0 - o, p1 - o, p1 + o, p0 + o]: b.part = Vector4(5, q.x * 0.22, 0.9, 0.0); b.vert(Vector3(0, q.y - 1.5, q.x), Vector3.RIGHT, red)
			b.face(i, i + 1, i + 2); b.face(i, i + 2, i + 3)
		x += 1.62
	b.mat = DULL; for h_: float in [-2.75, -0.55]:
		for k in 3: var z0 := 57.4 + k * (x - 57.0) / 3.0; var z1 := z0 + (x - 57.0) / 3.0; var i := b.p.size(); for q: Vector2 in [Vector2(z0, h_ - 0.02), Vector2(z1, h_ - 0.02), Vector2(z1, h_ + 0.02), Vector2(z0, h_ + 0.02)]: b.part = Vector4(5, q.x * 0.22, 0.9, 0.0); b.vert(Vector3(0, q.y, q.x), Vector3.RIGHT, grey(0.05))
	for i in range(b.p.size() - 24, b.p.size(), 4): b.face(i, i + 1, i + 2); b.face(i, i + 2, i + 3)
	b.part = Vector4.ZERO; b.hinge = Vector3.ZERO; b.limb([[Vector3(0, 0.0, 4.2), 0.02], [Vector3(0, -2.2, 30.0), 0.02], [Vector3(0, -1.65, 57.4), 0.02]], 3, grey(0.2)); return b

## Light helicopter, 11 m: glazed nose, tail boom, skids; the disc of the rotor is in the soft mesh, two blades here
static func heli() -> Shape:
	var b := Shape.new(); b.mat = TINT
	b.body([[-2.35, -0.15, 0.10, 0.12], [-2.1, -0.1, 0.50, 0.45, 0.42], [-1.35, 0.0, 0.78, 0.82, 0.70], [-0.3, 0.05, 0.85, 0.92, 0.80], [0.9, 0.15, 0.78, 0.88, 0.75], [1.8, 0.45, 0.40, 0.50, 0.42], [2.6, 0.62, 0.19, 0.22], [6.6, 0.85, 0.10, 0.12]], 10, func(q: Vector3, m: Vector3, i: int, _j: int) -> Color: return Color(0.03, 0.035, 0.04) if i in [1, 2, 3] and q.y > -0.25 and (absf(m.x) > 0.35 or m.z < -0.2) else Color(1, 1, 1))
	b.mat = PAINT; _plate(b, [Vector3(0, 0.55, 6.0), Vector3(0, 0.55, 7.0)], [Vector3(0, 2.0, 6.9), Vector3(0, 2.0, 7.6)], 0.05, grey(0.6)); _plate(b, [Vector3(0, 0.8, 6.1), Vector3(0, 0.8, 6.9)], [Vector3(0, -0.2, 6.7), Vector3(0, -0.2, 7.2)], 0.05, grey(0.6)); _plate(b, [Vector3(-1.0, 0.85, 5.0), Vector3(-1.0, 0.85, 5.5)], [Vector3(1.0, 0.85, 5.0), Vector3(1.0, 0.85, 5.5)], 0.04, grey(0.6)); b.block(Vector3(0, 1.15, 0.6), Vector3(0.7, 0.55, 1.7), grey(0.55), Vector3(0.6, 0.6, 0.1))
	b.mat = METAL; b.limb([[Vector3(0, 1.1, 0.1), 0.08], [Vector3(0, 1.85, 0.1), 0.07]], 5, grey(0.2))
	for s: float in [1.0, -1.0]: b.limb([[Vector3(s * 0.95, -1.25, -2.2), 0.04], [Vector3(s * 0.95, -1.42, -1.8), 0.045], [Vector3(s * 0.95, -1.42, 1.5), 0.045]], 4, grey(0.12)); b.limb([[Vector3(s * 0.5, -0.6, -0.9), 0.04], [Vector3(s * 0.95, -1.4, -0.9), 0.04]], 3, grey(0.12)); b.limb([[Vector3(s * 0.5, -0.6, 0.8), 0.04], [Vector3(s * 0.95, -1.4, 0.8), 0.04]], 3, grey(0.12))
	return b

## Delta kite, 2.4 m, two tails that wave
static func kite() -> Shape:
	var b := Shape.new(); b.mat = CLOTH; var c := [Color(0.62, 0.04, 0.03), Color(0.70, 0.42, 0.02), Color(0.03, 0.12, 0.42)]
	for s: float in [1.0, -1.0]:
		var rows := [PackedVector3Array([Vector3(0, 0.75, 0), Vector3(0, 0.1, 0), Vector3(0, -0.55, 0)]), PackedVector3Array([Vector3(s * 0.6, 0.32, 0.18), Vector3(s * 0.55, -0.1, 0.20), Vector3(s * 0.5, -0.42, 0.14)]), PackedVector3Array([Vector3(s * 1.2, -0.28, 0.26), Vector3(s * 1.12, -0.36, 0.26), Vector3(s * 1.0, -0.40, 0.24)])]
		b.skin(rows, false, func(_q: Vector3, _m: Vector3, i: int, _j: int) -> Color: return c[i])
	b.hinge = Vector3(0.35, 0.1, 0.5)
	for s: float in [1.0, -1.0]:
		var rows := []; for k in 9: var y := -0.4 - k * 0.42; rows.append(PackedVector3Array([Vector3(s * 0.32 - 0.05, y, 0.1), Vector3(s * 0.32 + 0.05, y, 0.1)]))
		b.skin(rows, false, func(_q: Vector3, _m: Vector3, i: int, _j: int) -> Color: return c[i % 3], func(i: int, _j: int, q: Vector3) -> void: b.part = Vector4(5, q.y * -2.4 + s, i / 8.0, 0.0))
	b.part = Vector4.ZERO; b.hinge = Vector3.ZERO; return b

# ---------------------------------------------------------------- street
## Kick scooter of a hire firm (none named), rider with backpack or without
static func scooter(which: int) -> Shape:
	var b := Shape.new(); b.mat = RUBBER; var body_: Color = [Color(0.06, 0.30, 0.22), Color(0.58, 0.24, 0.015)][which % 2]
	for z: float in [-0.52, 0.52]:                                       # wheels as true rounds: rim, then hub
		var rows := []
		for r: Array in [[0.03, 0.04], [0.13, 0.024], [0.13, -0.024], [0.03, -0.04]]: var l := PackedVector3Array(); for k in 10: var t := TAU * k / 10; l.append(Vector3(r[1], 0.13 + cos(t) * r[0], z + sin(t) * r[0])); rows.append(l)
		b.skin(rows, true, func(_q: Vector3, _m: Vector3, i: int, _j: int) -> Color: return grey(0.025) if i in [1, 2] else grey(0.25))
	b.mat = PAINT; b.block(Vector3(0, 0.17, 0.05), Vector3(0.17, 0.07, 0.78), grey(0.04), Vector3(1, 0.9, 0), true); b.limb([[Vector3(0, 0.20, -0.33), 0.045], [Vector3(0, 0.36, -0.46), 0.045], [Vector3(0, 1.10, -0.36), 0.030]], 6, body_); b.block(Vector3(0, 0.26, 0.52), Vector3(0.10, 0.04, 0.26), body_); b.mat = RUBBER; b.limb([[Vector3(-0.27, 1.12, -0.33), 0.018], [Vector3(0, 1.12, -0.37), 0.022], [Vector3(0.27, 1.12, -0.33), 0.018]], 5, grey(0.03))
	b.mat = LAMP; b.block(Vector3(0, 0.98, -0.42), Vector3(0.05, 0.05, 0.03), Color(1.0, 0.93, 0.8)); b.block(Vector3(0, 0.30, 0.66), Vector3(0.05, 0.03, 0.02), Color(0.5, 0.01, 0.005))
	var skin_: Color = [Color(0.42, 0.25, 0.17), Color(0.16, 0.085, 0.055)][which % 2]; var shirt: Color = [Color(0.62, 0.61, 0.58), Color(0.07, 0.15, 0.28)][which % 2]
	person(b, {"hips": Vector3(0, 1.12, 0.16), "chest": Vector3(0, 1.63, 0.06), "head": Vector3(0, 1.85, 0.02), "knee": [Vector3(-0.09, 0.70, -0.02), Vector3(0.10, 0.70, 0.18)], "foot": [Vector3(-0.04, 0.28, -0.12), Vector3(0.05, 0.28, 0.26)], "elbow": [Vector3(-0.33, 1.32, 0.0), Vector3(0.33, 1.32, 0.0)], "hand": [Vector3(-0.24, 1.15, -0.27), Vector3(0.24, 1.15, -0.27)]}, skin_, shirt, [Color(0.10, 0.12, 0.17), Color(0.40, 0.36, 0.28)][which % 2], [Color(0.10, 0.06, 0.03), Color(0.02, 0.015, 0.012)][which % 2], 8)
	if which % 2 == 0: b.mat = DULL; b.body([[0.13, 1.42, 0.11, 0.19, 0.17], [0.20, 1.42, 0.15, 0.22, 0.20], [0.30, 1.40, 0.13, 0.18, 0.18], [0.34, 1.39, 0.05, 0.08]], 6, Color(0.05, 0.05, 0.055))
	return b

## A man at the open window of a stopped car: dark uniform, cap, belt
static func officer() -> Shape:
	var b := Shape.new(); var navy := Color(0.018, 0.022, 0.035); person(b, {"hips": Vector3(0, 0.98, 0), "chest": Vector3(0, 1.50, -0.03), "head": Vector3(0, 1.71, -0.09), "knee": [Vector3(-0.11, 0.52, -0.02), Vector3(0.12, 0.52, 0.03)], "foot": [Vector3(-0.13, 0.08, 0.02), Vector3(0.15, 0.08, 0.07)], "elbow": [Vector3(-0.27, 1.17, 0.04), Vector3(0.25, 1.17, -0.06)], "hand": [Vector3(-0.20, 0.99, -0.16), Vector3(0.12, 1.20, -0.28)]}, Color(0.36, 0.21, 0.14), navy, navy, Color(0.05, 0.035, 0.02), 7)
	for s: float in [1.0, -1.0]: b.limb([[Vector3(s * 0.12, 0.62, 0.01), 0.070], [Vector3(s * 0.14, 0.10, 0.05), 0.062]], 6, navy)
	b.block(Vector3(0, 0.99, 0), Vector3(0.36, 0.06, 0.26), grey(0.012)); b.block(Vector3(0.19, 0.93, 0.02), Vector3(0.05, 0.16, 0.12), grey(0.015)); b.limb([[Vector3(0, 1.77, -0.08), 0.095], [Vector3(0, 1.84, -0.08), 0.112], [Vector3(0, 1.855, -0.08), 0.02]], 8, navy); return b

## Guitar player on the beach side of Ocean Drive: hat, guitar, amplifier, open case
static func busker() -> Shape:
	var b := Shape.new(); var wood := Color(0.36, 0.15, 0.04); person(b, {"hips": Vector3(0, 0.96, 0), "chest": Vector3(0, 1.47, 0.0), "head": Vector3(0.02, 1.67, -0.07), "knee": [Vector3(-0.13, 0.50, -0.05), Vector3(0.12, 0.50, 0.02)], "foot": [Vector3(-0.17, 0.08, -0.03), Vector3(0.15, 0.08, 0.08)], "elbow": [Vector3(-0.32, 1.18, -0.10), Vector3(0.30, 1.16, 0.0)], "hand": [Vector3(-0.42, 1.24, -0.27), Vector3(0.10, 1.10, -0.25)]}, Color(0.20, 0.105, 0.065), Color(0.50, 0.46, 0.36), Color(0.05, 0.055, 0.075), Color(0.02, 0.015, 0.012), 8)
	b.mat = PAINT; var front := []; for z: float in [-0.265, -0.175]:
		var l := PackedVector3Array(); for k in 12: var t := TAU * k / 12; var r := 0.175 + 0.035 * cos(2.0 * t) - 0.02 * cos(t); l.append(Vector3(0.12 + cos(t) * r * 1.15, 1.07 + sin(t) * r * 0.85 - cos(t) * 0.05, z)); front.append(l)
	b.skin(front, true, shade(wood, 0.6)); var c := b.p.size(); b.vert(Vector3(0.12, 1.07, -0.268), Vector3.FORWARD, wood); for k in 12: b.vert(front[0][k], Vector3.FORWARD, wood)
	for k in 12: b.face(c, c + 1 + (k + 1) % 12, c + 1 + k)
	b.limb([[Vector3(0.0, 1.09, -0.25), 0.028], [Vector3(-0.52, 1.28, -0.25), 0.024], [Vector3(-0.62, 1.32, -0.25), 0.036]], 4, grey(0.03)); b.mat = DULL; b.limb([[Vector3(0.02, 1.735, -0.05), 0.185], [Vector3(0.02, 1.745, -0.05), 0.095], [Vector3(0.02, 1.83, -0.05), 0.085], [Vector3(0.02, 1.84, -0.05), 0.01]], 9, Color(0.42, 0.34, 0.20))
	for s: float in [1.0, -1.0]: b.limb([[Vector3(s * 0.12, 0.60, 0.0), 0.075], [Vector3(s * 0.16, 0.10, 0.02), 0.062]], 6, Color(0.05, 0.055, 0.075))
	b.block(Vector3(0.75, 0.22, 0.35), Vector3(0.42, 0.44, 0.26), grey(0.02)); b.block(Vector3(-0.35, 0.05, -0.95), Vector3(0.42, 0.10, 1.05), grey(0.025)); b.quad(Vector3(-0.54, 0.105, -1.45), Vector3(-0.16, 0.105, -1.45), Vector3(-0.16, 0.105, -0.45), Vector3(-0.54, 0.105, -0.45), Color(0.20, 0.02, 0.03)); return b

## What the wind rolls over the road: 0 leaflet of a palm, 1 dry frond, 2 paper, 3 sea grape leaf
static func litter(which: int) -> Shape:
	var b := Shape.new(); b.mat = CLOTH
	if which == 1:
		b.limb([[Vector3(0, 0, 0.55), 0.016], [Vector3(0, 0.05, 0), 0.011], [Vector3(0, 0, -0.55), 0.005]], 3, Color(0.22, 0.14, 0.06))
		for k in 7:
			for s: float in [1.0, -1.0]: var z := 0.35 - k * 0.13; var l := 0.30 * sin((k + 1.2) / 8.4 * PI) + 0.05; var i := b.p.size(); b.vert(Vector3(0, 0.03, z), Vector3.UP, Color(0.26, 0.17, 0.07)); b.vert(Vector3(0, 0.03, z - 0.035), Vector3.UP, Color(0.30, 0.20, 0.08)); b.vert(Vector3(s * l, -0.03, z - 0.17), Vector3.UP, Color(0.36, 0.25, 0.11)); b.face(i, i + 1, i + 2)
		return b
	var size: Vector2 = [Vector2(0.035, 0.42), Vector2.ZERO, Vector2(0.21, 0.28), Vector2(0.17, 0.16)][which]; var c: Color = [Color(0.27, 0.18, 0.07), Color(), Color(0.66, 0.64, 0.58), Color(0.24, 0.10, 0.035)][which]; var rows := []
	for i in 3: var v_ := i / 2.0 - 0.5; var w: float = size.x * (0.5 if which == 2 else [0.12, 0.5, 0.16][i]); rows.append(PackedVector3Array([Vector3(-w, 0.03 * absf(v_) * 2.0, v_ * size.y), Vector3(0.01, -0.02 + 0.035 * i, v_ * size.y), Vector3(w, 0.035 * (1 - absf(v_)), v_ * size.y)]))
	b.skin(rows, false, c); return b

# ---------------------------------------------------------------- soft things
static func soft(kind: String) -> Shape:
	var b := Shape.new(); var foam := Color(0.80, 0.84, 0.86, 0.62)
	match kind:
		"speedboat", "ski", "taxi":                                       # sheets of spray from the chines, plume behind the screws, churned water
			var big: float = {"speedboat": 1.0, "ski": 0.62, "taxi": 0.5}[kind]; var stern: float = {"speedboat": 4.6, "ski": 1.7, "taxi": 7.4}[kind]; var half_: float = {"speedboat": 1.2, "ski": 0.6, "taxi": 1.9}[kind]
			if kind != "taxi":
				for k in 5: for s: float in [1.0, -1.0]: b.puff(1, Vector3(s * half_, 0.18, stern * (0.05 + 0.10 * k)), 0.95 * big, foam, k * 0.21 + s * 0.05, 0.75, Vector3(s * 3.2, 1.7, 2.0) * big, 6.5)
			for k in 7: b.puff(1, Vector3((k % 3 - 1) * 0.4 * half_, 0.1, stern + 0.3), 1.15 * big, foam, k * 0.143, 1.2 if kind != "ski" else 0.9, Vector3((k % 3 - 1) * 0.7, (4.4 if kind == "ski" else 2.6) * big, 5.5 * big), 6.0)
			for k in 4: var z := stern + k * 5.0 * big; b.part = Vector4(5, k * 3.7, 0, 0); b.quad(Vector3(-half_ * (1.0 + k * 0.28), 0.10, z), Vector3(half_ * (1.0 + k * 0.28), 0.10, z), Vector3(half_ * (1.28 + k * 0.28), 0.10, z + 5.0 * big), Vector3(-half_ * (1.28 + k * 0.28), 0.10, z + 5.0 * big), Color(0.78, 0.83, 0.85, 0.55 * (1.0 - k * 0.24)))
		"splash":                                                         # drops torn off at the leap and at the entry; the script turns them on
			for k in 7: var a := k * 0.9; b.puff(1, Vector3(cos(a) * 0.25, 0.0, sin(a) * 0.35), 0.55, foam, k * 0.03, 0.9, Vector3(cos(a) * 1.3, 2.4 + (k % 3) * 0.7, sin(a) * 1.3), 9.0)
		"heli":
			b.part = Vector4(3, 0, 0, 0); b.quad(Vector3(-5.2, 1.86, -5.1), Vector3(5.2, 1.86, -5.1), Vector3(5.2, 1.86, 5.3), Vector3(-5.2, 1.86, 5.3), Color(0.045, 0.045, 0.05, 0.30)); b.quad(Vector3(0.16, 1.75, 6.35), Vector3(0.16, 1.75, 8.05), Vector3(0.16, 0.05, 8.05), Vector3(0.16, 0.05, 6.35), Color(0.05, 0.05, 0.05, 0.28)); b.puff(2, Vector3(0, -0.72, -1.4), 1.6, Color(1, 0.95, 0.85)); b.puff(2, Vector3(0, 2.1, 7.4), 0.9, Color(0.8, 0.02, 0.01), 0.3)
		"banner": b.part = Vector4(3, 0, 0, 0); b.quad(Vector3(-0.95, -0.95, -2.85), Vector3(0.95, -0.95, -2.85), Vector3(0.95, 0.95, -2.85), Vector3(-0.95, 0.95, -2.85), Color(0.05, 0.05, 0.05, 0.22))
		"airliner":
			for s: float in [1.0, -1.0]: b.puff(2, Vector3(s * 2.0, -0.95, -5.2), 9.0, Color(1.0, 0.96, 0.88)); b.puff(2, Vector3(s * 17.8, 1.0, 4.6), 2.2, Color(1, 1, 1), 0.2)
			b.puff(2, Vector3(0, -3.0, -13.7), 6.0, Color(1.0, 0.96, 0.88)); b.puff(2, Vector3(0, 2.3, 0), 2.0, Color(0.8, 0.02, 0.01), 0.5)
		"cruise":
			for k in 12: b.puff(2, Vector3(0, 0, 0) + [Vector3(20.8, 23.6, -80 + k * 38.0), Vector3(-20.8, 23.6, -80 + (k - 6) * 38.0)][k / 6], 5.0, Color(0.02, 0.014, 0.008))
		"steam":                                                          # a slow leak, not a geyser
			for k in 10: b.puff(1, Vector3(sin(k * 2.4) * 0.16, 0.05, cos(k * 2.4) * 0.16), 0.95, Color(0.62, 0.63, 0.64, 0.20), k * 0.1, 3.4, Vector3(sin(k * 1.7) * 0.10, 0.85, cos(k * 1.3) * 0.10), -1.0)
		"moths":
			for k in 9: b.puff(4, Vector3(0, -0.12, 0), 0.014 + 0.004 * (k % 3), Color(0.60, 0.54, 0.42, 0.9), k * 0.117 + 0.03)
	return b

static func make(kind: String, k := 0) -> Shape:
	match kind:
		"gull": return gull()
		"pelican": return pelican()
		"frigate": return frigate()
		"pigeon": return pigeon()
		"dolphin": return dolphin()
		"speedboat": return speedboat()
		"sail": return sail()
		"yacht": return yacht()
		"taxi": return taxi()
		"ski": return ski()
		"cruise": return cruise()
		"airliner": return airliner()
		"banner": return banner()
		"heli": return heli()
		"kite": return kite()
		"scooter": return scooter(k)
		"officer": return officer()
		"busker": return busker()
		"litter": return litter([0, 3, 2, 0, 1, 3, 0, 2][k % 8])
	return Shape.new()

## slots: [[slot number, Shape], ...] -> one mesh
static func fleet(slots: Array) -> ArrayMesh:
	var all := Shape.new(); var v := PackedFloat32Array()
	for e: Array in slots:
		var s: Shape = e[1]; var from := all.p.size(); all.p.append_array(s.p); all.n.append_array(s.n); all.c.append_array(s.c); all.uv.append_array(s.uv); all.a.append_array(s.a); all.h.append_array(s.h); v.append_array(s.v)
		for u: Vector2 in s.u2: all.u2.append(Vector2(e[0], u.y))
		for i: int in s.ix: all.ix.append(i + from)
	if all.ix.is_empty(): return null
	var d := []; d.resize(Mesh.ARRAY_MAX); d[Mesh.ARRAY_VERTEX] = all.p; d[Mesh.ARRAY_NORMAL] = all.n; d[Mesh.ARRAY_COLOR] = all.c; d[Mesh.ARRAY_TEX_UV] = all.uv; d[Mesh.ARRAY_TEX_UV2] = all.u2; d[Mesh.ARRAY_CUSTOM0] = all.a; d[Mesh.ARRAY_CUSTOM1] = all.h; d[Mesh.ARRAY_CUSTOM2] = v; d[Mesh.ARRAY_INDEX] = all.ix
	var m := ArrayMesh.new(); m.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, d, [], {}, (Mesh.ARRAY_CUSTOM_RGBA_FLOAT << Mesh.ARRAY_FORMAT_CUSTOM0_SHIFT) | (Mesh.ARRAY_CUSTOM_RGBA_FLOAT << Mesh.ARRAY_FORMAT_CUSTOM1_SHIFT) | (Mesh.ARRAY_CUSTOM_RGBA_FLOAT << Mesh.ARRAY_FORMAT_CUSTOM2_SHIFT)); return m
