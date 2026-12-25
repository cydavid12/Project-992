extends RefCounted
## Everything that stands on a cafe terrace, drawn by code: no model files, no picture files, nothing to license. One surface and one material per model.
## meshes(kind) = one ArrayMesh per level of detail, fine to coarse. Metres, y up, on the ground; a chair looks towards +Z, a planter runs along X.
## Vertex data for cafe.gdshader: COLOR.rgb linear colour, COLOR.a shade between the parts, UV metres (canvas: rib number, share of the slope),
## UV2.x material class, UV2.y how much of the instance's own colour it takes (canvas: how loose the edge hangs).
enum { PAINT, CANVAS, WOOD, WEAVE, CHINA, LEAF, LAMP, PRINT, GLOW, STONE, LINEN, STEEL, SLATE, FOOD }
const KINDS := {   # kind: [levels, metres to which each level is drawn, in sun shadows up to]
	"parasol_sq": [3, [30.0, 110.0, 420.0], 130.0], "parasol_oct": [3, [30.0, 110.0, 420.0], 130.0], "parasol_shut": [2, [26.0, 220.0], 60.0],
	"chair_bistro": [3, [12.0, 34.0, 120.0], 24.0], "chair_tub": [3, [12.0, 34.0, 120.0], 24.0], "chair_slat": [3, [12.0, 34.0, 120.0], 24.0],
	"table_cloth": [2, [18.0, 130.0], 24.0], "table_round": [2, [18.0, 130.0], 24.0], "table_wood": [2, [18.0, 130.0], 24.0],
	"set_laid": [1, [24.0], 0.0], "set_meal": [1, [24.0], 0.0], "set_drinks": [1, [24.0], 0.0],
	"stand": [2, [26.0, 90.0], 24.0], "board": [1, [80.0], 24.0], "heater": [2, [24.0, 120.0], 24.0],
	"box_hedge": [2, [18.0, 130.0], 24.0], "box_croton": [2, [18.0, 130.0], 24.0], "pot_palm": [2, [24.0, 130.0], 24.0],
	"glass_table": [1, [15.0], 0.0], "glass_bowl": [1, [24.0], 0.0]}
const GLASS := ["glass_table", "glass_bowl"]
var _v := PackedVector3Array(); var _n := PackedVector3Array(); var _t := PackedFloat32Array(); var _c := PackedColorArray(); var _u := PackedVector2Array(); var _w := PackedVector2Array(); var _i := PackedInt32Array()
var _cls := 0; var _col := Color.WHITE; var _own := 0.0; var _r := RandomNumberGenerator.new()

func meshes(kind: String) -> Array[Mesh]:
	var out: Array[Mesh] = []
	for l in int(KINDS[kind][0]): _open(kind); call("_" + kind, l); out.append(_close())
	return out

func _open(key: String) -> void:
	for a: Variant in [_v, _n, _t, _c, _u, _w, _i]: a.clear()
	_r.seed = hash(key); ink(PAINT, Color.WHITE)

func _close() -> ArrayMesh:
	var a := []; a.resize(Mesh.ARRAY_MAX); a[Mesh.ARRAY_VERTEX] = _v; a[Mesh.ARRAY_NORMAL] = _n; a[Mesh.ARRAY_TANGENT] = _t; a[Mesh.ARRAY_COLOR] = _c; a[Mesh.ARRAY_TEX_UV] = _u; a[Mesh.ARRAY_TEX_UV2] = _w; a[Mesh.ARRAY_INDEX] = _i
	var m := ArrayMesh.new(); m.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, a, [], {}, 0); return m

## What the next parts are made of; own = share of the instance's colour.
func ink(cls: int, col: Variant, own := 0.0) -> void: _cls = cls; _col = (col if col is Color else Color(String(col))).srgb_to_linear(); _own = own
func tris() -> int: return _i.size() / 3

# ------------------------------------------------------------------ shapes
func _p(p: Vector3, n: Vector3, t: Vector3, uv: Vector2, ao := 1.0, loose := -1.0) -> int:
	_v.append(p); _n.append(n.normalized()); var tt := t.normalized(); _t.append_array([tt.x, tt.y, tt.z, 1.0]); _c.append(Color(_col.r, _col.g, _col.b, ao)); _u.append(uv); _w.append(Vector2(_cls, _own if loose < 0.0 else loose)); return _v.size() - 1

## Triangle that shows its front (clockwise in Godot) on the side its normals point to.
func _f(a: int, b: int, c: int) -> void:
	if (_v[b] - _v[a]).cross(_v[c] - _v[a]).dot(_n[a] + _n[b] + _n[c]) > 0.0: _i.append_array([a, c, b])
	else: _i.append_array([a, b, c])

## Round bar through points with mitred joints; r one radius or one per point.
func bar(pts: Array, r: Variant, sides := 6, ao := 1.0, closed := false) -> void:
	var n := pts.size(); var up := Vector3.UP; var base := _v.size(); var len := 0.0
	for k in n:
		var a: Vector3 = pts[(k - 1 + n) % n] if closed or k > 0 else pts[k]; var b: Vector3 = pts[(k + 1) % n] if closed or k < n - 1 else pts[k]; var d := (b - a).normalized()
		if k == 0: up = Vector3.UP if absf(d.y) < 0.9 else Vector3.RIGHT
		var x := up.cross(d).normalized(); up = d.cross(x); var rr: float = r[k] if r is Array else r
		if k > 0: len += (pts[k] as Vector3).distance_to(pts[k - 1])
		for s in sides + 1:
			var t := TAU * s / sides; var nn := x * cos(t) + up * sin(t); _p(pts[k] + nn * rr, nn, d, Vector2(len, t * rr), ao)
	for k in (n if closed else n - 1):
		var a := base + k * (sides + 1); var b := base + ((k + 1) % n) * (sides + 1)
		for s in sides: _f(a + s, a + s + 1, b + s); _f(a + s + 1, b + s + 1, b + s)

## Turned shape about the vertical through c. prof: x = radius, y = height, z = shade; every break of more than about 35 degrees stays an edge.
func turn(c: Vector3, prof: Array, sides := 12, tilt := Basis.IDENTITY) -> void:
	var dirs: Array[Vector2] = []
	for k in prof.size() - 1: var e := Vector2(prof[k + 1].x - prof[k].x, prof[k + 1].y - prof[k].y); dirs.append(Vector2(e.y, -e.x).normalized())
	for k in dirs.size():
		var na := dirs[k]; var nb := dirs[k]
		if k > 0 and dirs[k].dot(dirs[k - 1]) > 0.8: na = (dirs[k] + dirs[k - 1]).normalized()
		if k < dirs.size() - 1 and dirs[k].dot(dirs[k + 1]) > 0.8: nb = (dirs[k] + dirs[k + 1]).normalized()
		var base := _v.size(); var p: Vector3 = prof[k]; var q: Vector3 = prof[k + 1]
		for s in sides + 1:
			var t := TAU * s / sides; var o := Vector3(cos(t), 0, sin(t)); var tg := Vector3(-sin(t), 0, cos(t))
			_p(c + tilt * (o * p.x + Vector3.UP * p.y), tilt * (o * na.x + Vector3.UP * na.y), tilt * tg, Vector2(t * maxf(p.x, q.x), p.y + p.x), p.z)
			_p(c + tilt * (o * q.x + Vector3.UP * q.y), tilt * (o * nb.x + Vector3.UP * nb.y), tilt * tg, Vector2(t * maxf(p.x, q.x), q.y + q.x), q.z)
		for s in sides:
			var a := base + s * 2
			if p.x > 1e-5: _f(a, a + 2, a + 1)
			if q.x > 1e-5: _f(a + 2, a + 3, a + 1)

## Box; with a bevel its edges catch the light. ao of the foot and of the top.
func box(c: Vector3, size: Vector3, b := Basis.IDENTITY, bevel := 0.0, ao0 := 1.0, ao1 := 1.0, faces := 63) -> void:
	var h := size * 0.5
	for ax in 3:
		for sg: float in [-1.0, 1.0]:
			if not faces & (1 << (ax * 2 + (1 if sg > 0.0 else 0))): continue
			var u := (ax + 1) % 3; var w := (ax + 2) % 3; var e := Vector3.ZERO; e[ax] = sg; var tu := Vector3.ZERO; tu[u] = 1.0; var k := _v.size()
			if size[w] > size[u]: tu = Vector3.ZERO; tu[w] = 1.0
			for q: Vector2 in [Vector2(-1, -1), Vector2(1, -1), Vector2(1, 1), Vector2(-1, 1)]:
				var p := Vector3.ZERO; p[ax] = sg * h[ax]; p[u] = q.x * (h[u] - bevel); p[w] = q.y * (h[w] - bevel)
				_p(c + b * p, b * e, b * tu, Vector2(p[w], p[u]) if tu[w] > 0.0 else Vector2(p[u], p[w]), ao1 if p.y > 0.0 else ao0)
			_f(k, k + 1, k + 2); _f(k, k + 2, k + 3)
			if bevel <= 0.0: continue
			for side: Vector2 in [Vector2(1, 0), Vector2(0, 1)]:      # each edge once: towards the next axis, both ways
				if side.y > 0.0: continue
				for s2: float in [-1.0, 1.0]:
					var e2 := Vector3.ZERO; e2[u] = s2; var k2 := _v.size(); var nn := (e + e2).normalized(); var td := Vector3.ZERO; td[w] = 1.0
					for q: Vector2 in [Vector2(0, -1), Vector2(0, 1), Vector2(1, 1), Vector2(1, -1)]:
						var p := Vector3.ZERO; p[w] = q.y * (h[w] - bevel); p[ax] = sg * (h[ax] - (bevel if q.x > 0.0 else 0.0)); p[u] = s2 * (h[u] - (0.0 if q.x > 0.0 else bevel))
						_p(c + b * p, b * nn, b * td, Vector2(p[w], q.x * bevel), ao1 if p.y > 0.0 else ao0)
					_f(k2, k2 + 1, k2 + 2); _f(k2, k2 + 2, k2 + 3)

## Sheet through rows x cols points with smooth normals; at(row share, column share) -> [point, uv, shade, loose].
func sheet(rows: int, cols: int, at: Callable, flip := false) -> void:
	var base := _v.size(); var q := []
	for i in rows: for j in cols: q.append(at.call(float(i) / (rows - 1), float(j) / (cols - 1)))
	for i in rows:
		for j in cols:
			var du: Vector3 = q[i * cols + mini(j + 1, cols - 1)][0] - q[i * cols + maxi(j - 1, 0)][0]; var dv: Vector3 = q[mini(i + 1, rows - 1) * cols + j][0] - q[maxi(i - 1, 0) * cols + j][0]
			var n := du.cross(dv) if du.cross(dv).length_squared() > 1e-14 else Vector3.UP
			var e: Array = q[i * cols + j]; _p(e[0], -n if flip else n, du if du.length_squared() > 1e-12 else Vector3.RIGHT, e[1], e[2], e[3] if e.size() > 3 else -1.0)
	for i in rows - 1: for j in cols - 1: var a := base + i * cols + j; _f(a, a + 1, a + cols); _f(a + 1, a + cols + 1, a + cols)

## One leaf, folded along its middle and bent down at the tip: 4 triangles, or 2.
func leaf(p: Vector3, d: Vector3, side: Vector3, len: float, wide: float, droop: float, n: Vector3, ao: float, fine: bool) -> void:
	var up := side.cross(d).normalized(); var m := p + d * len * 0.5 + up * len * 0.06; var tip := p + d * len - Vector3.UP * droop * len; var k := _v.size(); var s := side * wide * 0.5; var fold := up * wide * 0.16
	_p(p, n, d, Vector2(0, 0), ao * 0.7); _p(m + s + fold, n + side * 0.45, d, Vector2(0.5, 1), ao); _p(tip, n + d * 0.3, d, Vector2(1, 0), ao); _p(m - s + fold, n - side * 0.45, d, Vector2(0.5, -1), ao)
	if fine: _p(m, n, d, Vector2(0.5, 0), ao * 0.9); _f(k, k + 1, k + 4); _f(k + 1, k + 2, k + 4); _f(k, k + 4, k + 3); _f(k + 4, k + 2, k + 3)
	else: _f(k, k + 1, k + 2); _f(k, k + 2, k + 3)

# ------------------------------------------------------------------ parasols
## Canvas on n ribs: every panel is its own tight sheet, so the ribs stand out as ridges; a second small roof lets the wind through; loose valance below.
func _parasol(n: int, half: float, l: int) -> void:
	var h := 2.92; var rise := 0.62 if n == 4 else 0.5; var R := half / cos(PI / n) if n == 4 else half; var turn0 := PI / n
	var cols: int = [7, 4, 2][l] if n == 4 else [5, 3, 2][l]; var rows: int = [6, 4, 2][l]
	ink(CANVAS, Color.WHITE)
	for k in n:
		var a := TAU * k / n + turn0; var b := TAU * (k + 1) / n + turn0; var pa := Vector3(cos(a), 0, sin(a)); var pb := Vector3(cos(b), 0, sin(b)); var out := (pa + pb).normalized()
		var roof := func(f: float, g: float, r0: float, r1: float, y0: float, sag: float) -> Array:
			var s := lerpf(r0, r1, f); var mid := sin(PI * g); var e := pa.lerp(pb, g) * s
			return [e - out * mid * f * 0.05 * r1 + Vector3.UP * (y0 - rise * pow(s / R, 1.1) - sag * mid * f * (1.25 - f)), Vector2(k + g, f), 1.0, 0.0]
		sheet(rows, cols, func(f: float, g: float) -> Array: return roof.call(f, g, R * 0.1, R, h, 0.09))
		if l < 2: sheet(3 if l == 0 else 2, cols, func(f: float, g: float) -> Array: return roof.call(f, g, 0.0, R * 0.2, h + 0.09, 0.02))
		var hem := func(f: float, g: float) -> Array:
			var q: Array = roof.call(1.0, g, R * 0.1, R, h, 0.09); var wave := sin(g * TAU * 2.0 + k) * 0.012 * f
			return [q[0] + Vector3(0, -0.17 * f, 0) + out * (wave + 0.004), Vector2(k + g, 1.0 + f * 0.2), 1.0 - 0.1 * f, f]
		sheet(3 if l == 0 else 2, cols * (2 if l == 0 else 1), hem)
	ink(STEEL, "#c9c8c2"); bar([Vector3(0, 0.05, 0), Vector3(0, h + 0.13, 0)], 0.024, [9, 5, 3][l])
	if l == 2: return
	ink(PAINT, "#4b4a47"); box(Vector3(0, 0.035, 0), Vector3(0.62, 0.07, 0.62), Basis.IDENTITY, 0.012 if l == 0 else 0.0, 0.5, 1.0); bar([Vector3(0, 0.07, 0), Vector3(0, 0.42, 0)], 0.034, 9 if l == 0 else 5)
	if l == 1: return
	ink(CHINA, "#c9c8c2"); turn(Vector3(0, h + 0.13, 0), [Vector3(0.024, 0, 1), Vector3(0.036, 0.03, 1), Vector3(0.024, 0.07, 1), Vector3(0, 0.085, 1)], 9)
	ink(STEEL, "#b9b8b2"); turn(Vector3(0, h - 0.95, 0), [Vector3(0.024, -0.05, 1), Vector3(0.05, -0.04, 1), Vector3(0.05, 0.03, 1), Vector3(0.024, 0.04, 1)], 9); turn(Vector3(0, h - 0.08, 0), [Vector3(0.024, -0.05, 0.6), Vector3(0.055, -0.04, 0.6), Vector3(0.055, 0.03, 0.6)], 9)
	var ribs := 8
	for k in ribs:
		var a := TAU * k / ribs + turn0; var corner := n == 8 or k % 2 == 0; var r := R if corner else half; var d := Vector3(cos(a), 0, sin(a)); var y1 := h - rise * pow(minf(r / R, 1.0), 1.1) - (0.03 if corner else 0.05)
		ink(STEEL, "#b9b8b2"); bar([Vector3(0, h - 0.06, 0), d * r * 0.5 + Vector3.UP * (h - 0.055 - rise * pow(0.5 * r / R, 1.1) - (0.0 if corner else 0.06)), d * r * 0.985 + Vector3.UP * y1], 0.008, 4, 0.7)
		bar([Vector3(0, h - 0.95, 0) + d * 0.04, d * r * 0.52 + Vector3.UP * (h - 0.07 - rise * pow(0.52 * r / R, 1.1) - (0.0 if corner else 0.06))], 0.007, 4, 0.7)
		ink(LAMP, "#ffcf94")      # string lights along the ribs
		for q in 3: turn(d * r * (0.3 + 0.27 * q) + Vector3.UP * (h - 0.13 - rise * pow((0.3 + 0.27 * q) * r / R, 1.1) - (0.0 if corner else 0.05)), [Vector3(0, -0.028, 1), Vector3(0.019, -0.008, 1), Vector3(0, 0.02, 1)], 5)
func _parasol_sq(l: int) -> void: _parasol(4, 1.42, l)
func _parasol_oct(l: int) -> void: _parasol(8, 1.45, l)

func _parasol_shut(l: int) -> void:
	var folds := 8; var cols := 49 if l == 0 else 17; var rows := 12 if l == 0 else 5; ink(CANVAS, Color.WHITE)
	sheet(rows, cols, func(f: float, g: float) -> Array:
		var y := lerpf(2.92, 1.02, f); var r := lerpf(0.045, 0.17, pow(f, 0.7)) * (1.0 - 0.42 * exp(-pow((f - 0.62) * 11.0, 2.0))); var t := g * TAU; var pleat := pow(absf(cos(t * folds * 0.5)), 0.7)
		var q := r * (0.45 + 0.55 * pleat) + 0.012 * sin(t * 3.0 + f * 5.0) * f; return [Vector3(cos(t + f * 0.35) * q, y + 0.03 * sin(t * 5.0) * f * f, sin(t + f * 0.35) * q), Vector2(g * folds, f), 0.45 + 0.55 * pleat, 0.0], true)
	ink(CANVAS, Color.WHITE); turn(Vector3(0, 1.72, 0), [Vector3(0.095, -0.03, 0.9), Vector3(0.112, 0, 0.9), Vector3(0.095, 0.03, 0.9)], 10 if l == 0 else 5)
	ink(STEEL, "#c9c8c2"); bar([Vector3(0, 0.05, 0), Vector3(0, 3.05, 0)], 0.024, 8 if l == 0 else 4)
	ink(PAINT, "#4b4a47"); box(Vector3(0, 0.035, 0), Vector3(0.62, 0.07, 0.62), Basis.IDENTITY, 0.012 if l == 0 else 0.0, 0.5, 1.0); bar([Vector3(0, 0.07, 0), Vector3(0, 0.42, 0)], 0.034, 8 if l == 0 else 4)

# ------------------------------------------------------------------ chairs
static func _arc(a: Vector3, b: Vector3, bulge: Vector3, n: int) -> Array:
	var out := []
	for k in n + 1: var f := float(k) / n; out.append(a.lerp(b, f) + bulge * sin(PI * f))
	return out

## Cafe chair of bent cane: round seat, woven seat and back in the house's colour.
func _chair_bistro(l: int) -> void:
	var s: int = [7, 4, 3][l]; var cane := "#a9743e"; var hoop := []; var n: int = [15, 8, 4][l]
	for k in n + 1:      # the back legs run up into one hoop
		var t := PI * k / n; hoop.append(Vector3(cos(t) * 0.205, 0.56 + sin(t) * 0.36, -0.2 - 0.075 * sin(t) - 0.03 * sin(t) * sin(t)))
	ink(WOOD, cane); bar([Vector3(0.215, 0, -0.25), Vector3(0.21, 0.45, -0.185)] + hoop + [Vector3(-0.21, 0.45, -0.185), Vector3(-0.215, 0, -0.25)], 0.0135 if l < 2 else 0.017, s)
	for x: float in [-1.0, 1.0]: bar([Vector3(0.2 * x, 0, 0.215), Vector3(0.18 * x, 0.44, 0.17)], 0.0135 if l < 2 else 0.017, s, 0.9)
	var rim := []; var m: int = [18, 10, 6][l]
	for k in m: var t := TAU * k / m; rim.append(Vector3(cos(t) * 0.215, 0.45, sin(t) * 0.205))
	bar(rim, 0.015, s, 1.0, true)
	ink(WEAVE, Color.WHITE, 1.0)
	var disc := func(f: float, g: float) -> Array: var t := g * TAU; return [Vector3(cos(t) * 0.212 * f, 0.462 - 0.012 * (1.0 - f * f), sin(t) * 0.202 * f), Vector2(cos(t) * f * 0.21, sin(t) * f * 0.21), 0.95]
	sheet(3 if l == 0 else 2, m + 1, disc, true)
	var back := func(f: float, g: float) -> Array:
		var t := lerpf(0.1, PI - 0.1, g); var top := 0.56 + sin(t) * 0.35; var y := lerpf(0.55, top, f); var x := cos(t) * 0.2; var b := clampf((y - 0.56) / 0.36, 0, 1); return [Vector3(x, y, -0.2 - 0.105 * b * (0.6 + 0.4 * b)), Vector2(x, y), 1.0]
	sheet([5, 3, 2][l], [11, 6, 4][l], back, true)
	if l > 0: return
	ink(WOOD, cane); bar(_arc(Vector3(0.2, 0.55, -0.2), Vector3(-0.2, 0.55, -0.2), Vector3(0, 0, -0.02), 5), 0.011, 6)
	var low := []; for k in 14: var t := TAU * k / 14; low.append(Vector3(cos(t) * 0.17, 0.24, sin(t) * 0.17 - 0.01))
	bar(low, 0.0085, 5, 0.75, true)
	for x: float in [-1.0, 1.0]:
		bar(_arc(Vector3(0.195 * x, 0.1, 0.205), Vector3(0.21 * x, 0.1, -0.235), Vector3(0, 0.3, 0), 7), 0.008, 5, 0.8)

## Low woven tub chair with a loose cushion.
func _chair_tub(l: int) -> void:
	var n: int = [17, 9, 5][l]
	var shell := func(f: float, g: float, inner: float) -> Array:
		var t := lerpf(-0.22, PI + 0.22, g); var r := Vector2(0.3 - inner, 0.29 - inner); var arm := smoothstep(0.62, 1.0, absf(cos(t))) if t > 0 and t < PI else 1.0; var top := lerpf(0.83, 0.64, arm); var y := lerpf(0.2 if inner == 0.0 else 0.4, top, f); var lean := 1.0 + 0.14 * smoothstep(0.4, 0.85, y)
		return [Vector3(cos(t) * r.x * lean, y, -sin(t) * r.y * lean + 0.02), Vector2(t * 0.3, y), 0.62 + 0.38 * f]
	ink(WEAVE, Color.WHITE, 1.0)
	sheet([4, 3, 2][l], n, func(f: float, g: float) -> Array: return shell.call(f, g, 0.0))
	if l < 2:
		sheet([4, 2, 2][l], n, func(f: float, g: float) -> Array: return shell.call(f, g, 0.045), true)
		var rim := []; for k in n: var a: Vector3 = shell.call(1.0, float(k) / (n - 1), 0.0)[0]; var b: Vector3 = shell.call(1.0, float(k) / (n - 1), 0.045)[0]; rim.append((a + b) * 0.5)
		bar(rim, 0.027, 7 if l == 0 else 4)
	box(Vector3(0, 0.31, 0.06), Vector3(0.52, 0.2, 0.46), Basis.IDENTITY, 0.0, 0.5, 0.9, 63 if l < 2 else 48)
	ink(LINEN, "#e9e4d6")
	if l == 0: box(Vector3(0, 0.44, 0.055), Vector3(0.49, 0.085, 0.47), Basis.IDENTITY, 0.022, 0.6, 1.0)
	else: box(Vector3(0, 0.44, 0.055), Vector3(0.49, 0.085, 0.47), Basis.IDENTITY, 0.0, 0.6, 1.0)
	ink(PAINT, "#4a4038")
	for x: float in [-0.21, 0.21]: for z: float in [-0.17, 0.24]: bar([Vector3(x, 0, z), Vector3(x, 0.22, z)], 0.015, [6, 4, 3][l], 0.6)

## Stacking chair: metal tube with slats in the house's colour.
func _chair_slat(l: int) -> void:
	var s: int = [7, 4, 3][l]; ink(STEEL, "#c2c3c0")
	for x: float in [-1.0, 1.0]:
		var leg := [Vector3(0.225 * x, 0, -0.27), Vector3(0.215 * x, 0.42, -0.19), Vector3(0.21 * x, 0.6, -0.205), Vector3(0.205 * x, 0.86, -0.29)]
		bar(leg if l < 2 else [leg[0], leg[1], leg[3]], 0.0125, s)
		if l == 2: bar([Vector3(0.235 * x, 0, 0.23), Vector3(0.225 * x, 0.44, 0.19)], 0.0125, s); continue
		bar([Vector3(0.235 * x, 0, 0.23), Vector3(0.23 * x, 0.62, 0.17), Vector3(0.23 * x, 0.655, 0.13), Vector3(0.225 * x, 0.66, 0.05), Vector3(0.21 * x, 0.665, -0.215)], 0.0125, s)
		if l == 0: ink(WOOD, Color.WHITE, 1.0); box(Vector3(0.228 * x, 0.678, -0.03), Vector3(0.045, 0.018, 0.32), Basis.IDENTITY, 0.005); ink(STEEL, "#c2c3c0")
		bar([Vector3(0.23 * x, 0.42, 0.2), Vector3(0.215 * x, 0.42, -0.19)], 0.011, s, 0.8)
	ink(WOOD, Color.WHITE, 1.0)
	if l < 2:
		for k in 6: box(Vector3(0, 0.44 - 0.012 * sin(PI * k / 5.0), 0.19 - k * 0.075), Vector3(0.43, 0.016, 0.06), Basis.IDENTITY, 0.004 if l == 0 else 0.0, 0.8, 1.0)
		for k in 4: var y := 0.55 + k * 0.088; box(Vector3(0, y, -0.2 - (y - 0.5) * 0.24), Vector3(0.41, 0.062, 0.014), Basis(Vector3.RIGHT, -0.24), 0.004 if l == 0 else 0.0)
	else: box(Vector3(0, 0.44, 0), Vector3(0.43, 0.02, 0.42), Basis.IDENTITY, 0.0, 0.8, 1.0, 60); box(Vector3(0, 0.69, -0.25), Vector3(0.41, 0.32, 0.014), Basis(Vector3.RIGHT, -0.24), 0.0, 1.0, 1.0, 48)

# ------------------------------------------------------------------ tables
func _foot(l: int) -> void:
	ink(PAINT, "#26272a"); turn(Vector3.ZERO, [Vector3(0.03, 0.05, 0.6), Vector3(0.028, 0.12, 0.7), Vector3(0.028, 0.71, 0.5)] if l else [Vector3(0.06, 0.03, 0.5), Vector3(0.035, 0.1, 0.6), Vector3(0.026, 0.16, 0.7), Vector3(0.026, 0.62, 0.6), Vector3(0.04, 0.66, 0.5), Vector3(0.1, 0.71, 0.5)], 9 if l == 0 else 4)
	for k in 4: var t := PI / 4 + k * PI / 2; var d := Vector3(cos(t), 0, sin(t)); bar([d * 0.03 + Vector3(0, 0.075, 0), d * 0.17 + Vector3(0, 0.045, 0), d * 0.29 + Vector3(0, 0.014, 0)], [0.022, 0.018, 0.013], 5 if l == 0 else 3, 0.6)

func _table_round(l: int) -> void:
	_foot(l); ink(STONE, "#e6e3dc"); var s := 26 if l == 0 else 12
	turn(Vector3.ZERO, [Vector3(0, 0.712, 0.4), Vector3(0.352, 0.712, 0.5)], s); turn(Vector3.ZERO, [Vector3(0.352, 0.738, 1), Vector3(0, 0.738, 1)], s)
	ink(STEEL, "#b08a4a"); turn(Vector3.ZERO, [Vector3(0.35, 0.71, 0.8), Vector3(0.36, 0.714, 1), Vector3(0.36, 0.736, 1), Vector3(0.35, 0.74, 1)], s)

func _table_wood(l: int) -> void:
	_foot(l); ink(WOOD, "#8a5c36")
	if l: box(Vector3(0, 0.723, 0), Vector3(0.76, 0.034, 0.76), Basis.IDENTITY, 0.0, 0.5, 1.0); return
	for k in 6: ink(WOOD, Color("#8a5c36") * _r.randf_range(0.86, 1.1)); box(Vector3(-0.317 + k * 0.1268, 0.725, 0), Vector3(0.121, 0.03, 0.76), Basis.IDENTITY, 0.004, 0.5, 1.0)
	ink(WOOD, "#6f4a2c"); for z: float in [-0.25, 0.25]: box(Vector3(0, 0.7, z), Vector3(0.7, 0.025, 0.05), Basis.IDENTITY, 0.0, 0.5, 0.5)

## Square table under a cloth: flat top, soft edge, the overhang falls in folds and hangs in a cone at each corner.
func _table_cloth(l: int) -> void:
	_foot(l); ink(LINEN, Color.WHITE, 1.0); var e := 0.385; var cols := 81 if l == 0 else 25
	var drape := func(f: float, g: float) -> Array:
		var t := g * TAU; var c := maxf(absf(cos(t)), absf(sin(t))); var rim := Vector2(cos(t), sin(t)) * e / c; var corner := pow(clampf((1.0 / c - 1.0) / 0.4142, 0, 1), 2.0)
		if f < 0.34: return [Vector3(rim.x * f * 2.94, 0.746, rim.y * f * 2.94), rim * f * 2.94, 1.0]
		var d := (f - 0.34) / 0.66; var o := Vector2(cos(t), sin(t)); var side := (Vector2(signf(o.x), 0) if absf(o.x) > absf(o.y) else Vector2(0, signf(o.y))).lerp(o, corner).normalized()
		var fold := sin(t * 12.0 + 0.7) * 0.016 + sin(t * 19.0) * 0.007; var hang := (0.27 + 0.13 * corner) * d; var bulge := 0.012 * smoothstep(0.0, 0.12, d) + (0.02 + fold) * d * (1.0 - corner) + 0.085 * corner * d
		var q := rim + side * bulge; return [Vector3(q.x, 0.746 - hang - 0.012 * smoothstep(0.0, 0.1, d) * (1.0 - d), q.y), q + side * hang, (1.0 - 0.22 * d) * (1.0 - 0.3 * d * smoothstep(0.0, -0.02, fold) * (1.0 - corner))]
	sheet(9 if l == 0 else 4, cols, drape, true)

# ------------------------------------------------------------------ what stands on the tables
func _plate(c: Vector3, r: float) -> void: ink(CHINA, "#f7f6f1"); turn(c, [Vector3(r * 0.55, 0.002, 0.6), Vector3(r * 0.72, 0.006, 0.8), Vector3(r, 0.021, 1), Vector3(r * 0.985, 0.023, 1), Vector3(r * 0.7, 0.011, 0.9), Vector3(0, 0.009, 1)], 16)
func _tools(c: Vector3, yaw: float) -> void:
	ink(STEEL, "#d9dad8"); var b := Basis(Vector3.UP, yaw)
	for x: float in [-0.165, 0.165, 0.188]: box(c + b * Vector3(x, 0.004, 0.0), Vector3(0.011, 0.004, 0.13), b, 0.0, 1, 1, 60); box(c + b * Vector3(x, 0.005, -0.08), Vector3(0.021, 0.004, 0.05), b, 0.0, 1, 1, 60)
## Small table lamp: metal foot, shade that glows after dark. The light it throws is worked out in the shader (at 0.98 m over the middle).
func _lamp(c: Vector3) -> void:
	ink(STEEL, "#a98a55"); turn(c, [Vector3(0.045, 0, 0.8), Vector3(0.045, 0.01, 1), Vector3(0.007, 0.016, 1), Vector3(0.007, 0.2, 1)], 10)
	ink(LAMP, "#ffd2a0"); turn(c, [Vector3(0.062, 0.165, 1), Vector3(0.058, 0.2, 1), Vector3(0.036, 0.235, 1), Vector3(0, 0.245, 1)], 12)
func _card(c: Vector3, yaw: float) -> void:
	for s: float in [-1.0, 1.0]:
		var b := Basis(Vector3.UP, yaw) * Basis(Vector3.RIGHT, -0.22 * s); var k := _v.size(); ink(PRINT, "#f4efe2")
		for q: Vector2 in [Vector2(-1, 0), Vector2(1, 0), Vector2(1, 1), Vector2(-1, 1)]: _p(c + b * Vector3(q.x * 0.055, q.y * 0.17, 0) + Basis(Vector3.UP, yaw) * Vector3(0, 0, 0.037 * s), b * Vector3(0, 0, s), b * Vector3.RIGHT, Vector2(q.x * 0.5 + 0.5, q.y), 0.95)
		_f(k, k + 1, k + 2); _f(k, k + 2, k + 3)

func _set_laid(_l: int) -> void:
	for s: float in [-1.0, 1.0]:
		var c := Vector3(0, 0.747, 0.235 * s); _plate(c, 0.13); _tools(c, 0.0 if s > 0 else PI)
		ink(LINEN, Color.WHITE, 1.0); turn(c + Vector3(0, 0.01, 0), [Vector3(0.055, 0, 0.7), Vector3(0.035, 0.05, 0.9), Vector3(0, 0.12, 1)], 4, Basis(Vector3.UP, 0.6))
	_lamp(Vector3(0.0, 0.747, 0.0)); _card(Vector3(0.24, 0.747, 0.02), 0.5)
	ink(CHINA, "#f7f6f1"); for q in 2: turn(Vector3(-0.22 + q * 0.045, 0.747, 0.0), [Vector3(0.014, 0, 0.8), Vector3(0.017, 0.03, 1), Vector3(0.01, 0.055, 1), Vector3(0, 0.06, 1)], 7)

func _heap(c: Vector3, r: float, h: float, cols: Array, n: int) -> void:
	for k in n:
		var t := _r.randf() * TAU; var q := sqrt(_r.randf()) * r; ink(FOOD, Color(String(cols[k % cols.size()])) * _r.randf_range(0.75, 1.1)); var s := _r.randf_range(0.013, 0.03)
		turn(c + Vector3(cos(t) * q, h * (1.0 - q / r) * _r.randf(), sin(t) * q), [Vector3(s * 0.8, 0, 0.55), Vector3(s, s * 0.6, 0.85), Vector3(s * 0.5, s * 1.3, 1), Vector3(0, s * 1.45, 1)], 5, Basis(Vector3(1, 0, 0), _r.randf_range(-0.5, 0.5)))

func _set_meal(_l: int) -> void:
	for s: float in [-1.0, 1.0]:
		var c := Vector3(0.02 * s, 0.747, 0.225 * s); _plate(c, 0.145); _tools(c, 0.15 if s > 0 else PI - 0.2)
		if s > 0:
			ink(FOOD, "#c98a45"); turn(c + Vector3(-0.045, 0.012, 0), [Vector3(0.05, 0, 0.6), Vector3(0.055, 0.02, 0.9)], 11); ink(FOOD, "#4f7a2c"); turn(c + Vector3(-0.045, 0.032, 0), [Vector3(0.058, 0, 0.8), Vector3(0.062, 0.008, 1), Vector3(0.05, 0.016, 0.8)], 9)
			ink(FOOD, "#5a3420"); turn(c + Vector3(-0.045, 0.046, 0), [Vector3(0.053, 0, 0.7), Vector3(0.053, 0.018, 0.8)], 11); ink(FOOD, "#c07d3a"); turn(c + Vector3(-0.045, 0.064, 0), [Vector3(0.055, 0, 0.9), Vector3(0.052, 0.022, 1), Vector3(0.03, 0.04, 1), Vector3(0, 0.046, 1)], 11)
			ink(FOOD, "#e0b04c"); for k in 11: box(c + Vector3(0.058 + _r.randf_range(-0.03, 0.03), 0.016 + 0.004 * (k % 5), _r.randf_range(-0.05, 0.05)), Vector3(0.065, 0.008, 0.008), Basis(Vector3.UP, _r.randf() * 3.0) * Basis(Vector3(0, 0, 1), _r.randf_range(-0.3, 0.3)), 0.0, 0.8, 1.0, 60)
		else: _heap(c + Vector3(0, 0.012, 0), 0.085, 0.03, ["#4f7a2c", "#6d9a3a", "#b8372a", "#7fa84a", "#e9dfc0", "#e07a4a"], 18)
	_lamp(Vector3(0.0, 0.747, 0.0)); ink(LINEN, Color.WHITE, 1.0); box(Vector3(-0.26, 0.753, 0.12), Vector3(0.12, 0.012, 0.09), Basis(Vector3.UP, 0.7), 0.0)
	ink(CHINA, "#151517"); box(Vector3(0.27, 0.752, -0.12), Vector3(0.075, 0.008, 0.155), Basis(Vector3.UP, 0.3), 0.002)      # somebody's telephone
	ink(FOOD, "#8a1f1a"); turn(Vector3(-0.25, 0.747, -0.1), [Vector3(0.027, 0, 0.8), Vector3(0.027, 0.1, 1), Vector3(0.012, 0.145, 1)], 9); ink(CHINA, "#f2f0ea"); turn(Vector3(-0.25, 0.892, -0.1), [Vector3(0.014, 0, 1), Vector3(0.013, 0.025, 1), Vector3(0, 0.026, 1)], 8)

## The giant goblets of this street, each with two little bottles head down in it.
func _set_drinks(_l: int) -> void:
	for s: float in [-1.0, 1.0]:
		var c := Vector3(0.1 * s, 0.747, 0.2 * s); ink(CHINA, Color.WHITE, 1.0)      # the drink takes the instance's colour
		turn(c, [Vector3(0.012, 0.115, 0.7), Vector3(0.07, 0.14, 0.8), Vector3(0.094, 0.185, 0.9), Vector3(0.096, 0.212, 1), Vector3(0, 0.212, 1)], 15)
		for q: float in [-1.0, 1.0]:
			var b := Basis(Vector3(0, 0, 1), 0.38 * q); ink(CHINA, "#d9b45a"); turn(c + Vector3(0.035 * q, 0.2, 0), [Vector3(0.011, -0.04, 0.8), Vector3(0.012, 0.0, 1), Vector3(0.026, 0.05, 1), Vector3(0.027, 0.15, 1), Vector3(0, 0.154, 1)], 9, b)
		ink(CHINA, "#e23d5a"); bar([c + Vector3(0, 0.17, 0.04), c + Vector3(0.03, 0.35, 0.09)], 0.0035, 4); ink(CHINA, "#f4f2ea"); bar([c + Vector3(0, 0.17, -0.04), c + Vector3(-0.03, 0.35, -0.09)], 0.0035, 4)
		ink(FOOD, "#9cc23f"); turn(c + Vector3(-0.09, 0.225, 0.02), [Vector3(0.024, -0.003, 1), Vector3(0.024, 0.003, 1), Vector3(0, 0.003, 1)], 10, Basis(Vector3(0, 0, 1), 1.3))
	_lamp(Vector3(-0.02, 0.747, 0.02)); _card(Vector3(-0.2, 0.747, 0.16), -0.7); _heap(Vector3(0.23, 0.755, -0.02), 0.05, 0.04, ["#e3b95a", "#d9a441"], 9)

func _glass_table(_l: int) -> void:
	ink(CHINA, Color.WHITE)
	for s: float in [-1.0, 1.0]:
		turn(Vector3(0.15 * s, 0.747, 0.115 * s), [Vector3(0.034, 0.001, 1), Vector3(0.004, 0.006, 1), Vector3(0.004, 0.085, 1), Vector3(0.026, 0.1, 1), Vector3(0.04, 0.135, 1), Vector3(0.036, 0.18, 1), Vector3(0.031, 0.205, 1)], 13)
		turn(Vector3(0.235 * s, 0.747, 0.16 * s), [Vector3(0.0, 0.004, 1), Vector3(0.03, 0.004, 1), Vector3(0.036, 0.115, 1), Vector3(0.034, 0.115, 1), Vector3(0.029, 0.012, 1)], 12)
func _glass_bowl(_l: int) -> void:
	ink(CHINA, Color.WHITE)
	for s: float in [-1.0, 1.0]: turn(Vector3(0.1 * s, 0.747, 0.2 * s), [Vector3(0.062, 0.001, 1), Vector3(0.009, 0.01, 1), Vector3(0.009, 0.1, 1), Vector3(0.072, 0.13, 1), Vector3(0.1, 0.18, 1), Vector3(0.101, 0.225, 1), Vector3(0.094, 0.26, 1)], 17)

# ------------------------------------------------------------------ boards, heater
func _face(c: Vector3, size: Vector2, b: Basis, cls: int, col: Variant, uv := Rect2(0, 0, 1, 1)) -> void:
	ink(cls, col); var k := _v.size()
	for q: Vector2 in [Vector2(0, 0), Vector2(1, 0), Vector2(1, 1), Vector2(0, 1)]: _p(c + b * Vector3((q.x - 0.5) * size.x, (q.y - 0.5) * size.y, 0), b.z, b.x, uv.position + q * uv.size, 1.0)
	_f(k, k + 1, k + 2); _f(k, k + 2, k + 3)

## The host's desk with the lit menu.
func _stand(l: int) -> void:
	var b := Basis(Vector3.RIGHT, -0.62); ink(WOOD, "#3a2a20"); box(Vector3(0, 0.03, 0), Vector3(0.44, 0.06, 0.36), Basis.IDENTITY, 0.008 if l == 0 else 0.0, 0.5, 1.0)
	box(Vector3(0, 0.56, -0.02), Vector3(0.34, 1.02, 0.22), Basis.IDENTITY, 0.008 if l == 0 else 0.0, 0.7, 1.0); box(Vector3(0, 1.13, 0.0), Vector3(0.54, 0.03, 0.44), b, 0.006 if l == 0 else 0.0)
	_face(Vector3(0, 1.13, 0.0) + b * Vector3(0, 0, 0), Vector2(0.4, 0.3), b * Basis(Vector3.RIGHT, 0.0), PRINT, "#f6f1e4"); _face(Vector3(0, 0.62, 0.0935), Vector2(0.26, 0.62), Basis.IDENTITY, PRINT, "#f6f1e4")
	if l == 0:
		for x: float in [-0.13, 0.13]: _face(Vector3(0, 1.13, 0.0) + b * Vector3(x, 0.23, 0.0), Vector2(0.24, 0.3), b, PRINT, "#f6f1e4")
		ink(STEEL, "#b08a4a"); bar([Vector3(0.2, 1.18, -0.16), Vector3(0.2, 1.42, -0.17), Vector3(0.17, 1.47, -0.1), Vector3(0.1, 1.46, -0.02)], 0.007, 6)
	ink(LAMP, "#ffd9a8"); box(Vector3(0.0, 1.45, -0.01) if l == 0 else Vector3(0, 1.4, 0), Vector3(0.24, 0.025, 0.04))

func _board(_l: int) -> void:
	for s: float in [-1.0, 1.0]:
		var b := Basis(Vector3.UP, 0.0 if s > 0 else PI) * Basis(Vector3.RIGHT, -0.24); var c := Vector3(0, 0.5, 0.13 * s)
		for x: float in [-0.29, 0.29]: ink(WOOD, "#7a5233"); box(c + b * Vector3(x, 0, 0), Vector3(0.045, 1.02, 0.026), b, 0.004, 0.6, 1.0)
		for y: float in [-0.36, 0.47]: ink(WOOD, "#7a5233"); box(c + b * Vector3(0, y, 0), Vector3(0.54, 0.045, 0.024), b, 0.004)
		_face(c + b * Vector3(0, 0.055, 0.004), Vector2(0.54, 0.79), b, SLATE, "#1c1f1e")

func _heater(l: int) -> void:
	var s := 18 if l == 0 else 8; ink(STEEL, "#bfc1c0")
	turn(Vector3.ZERO, [Vector3(0.23, 0.0, 0.5), Vector3(0.23, 0.05, 0.8), Vector3(0.2, 0.07, 1), Vector3(0.2, 0.72, 1), Vector3(0.17, 0.76, 1), Vector3(0.035, 0.78, 1)], s); bar([Vector3(0, 0.78, 0), Vector3(0, 1.86, 0)], 0.03, 9 if l == 0 else 4)
	turn(Vector3(0, 1.84, 0), [Vector3(0.05, 0, 1), Vector3(0.1, 0.04, 1), Vector3(0.1, 0.1, 1)], s); ink(GLOW, "#6b6660"); turn(Vector3(0, 1.94, 0), [Vector3(0.098, 0, 1), Vector3(0.105, 0.24, 1)], s)
	ink(STEEL, "#c9cbca"); turn(Vector3(0, 2.18, 0), [Vector3(0.1, 0, 0.8), Vector3(0.42, 0.015, 0.7), Vector3(0.425, 0.022, 1), Vector3(0.3, 0.075, 1), Vector3(0.05, 0.12, 1), Vector3(0, 0.125, 1)], s + 4)

# ------------------------------------------------------------------ planters
func _trough(l: int) -> void:
	ink(STONE, Color.WHITE, 1.0); box(Vector3(0, 0.25, 0), Vector3(0.96, 0.46, 0.4), Basis.IDENTITY, 0.012 if l == 0 else 0.0, 0.55, 1.0, 63 - 8); box(Vector3(0, 0.02, 0), Vector3(0.86, 0.04, 0.32), Basis.IDENTITY, 0.0, 0.3, 0.3, 51)
	if l == 0:
		for z: float in [-0.185, 0.185]: box(Vector3(0, 0.49, z), Vector3(1.0, 0.05, 0.07), Basis.IDENTITY, 0.01)
		for x: float in [-0.465, 0.465]: box(Vector3(x, 0.49, 0), Vector3(0.07, 0.05, 0.31), Basis.IDENTITY, 0.01)
	ink(STONE, "#2a2019"); box(Vector3(0, 0.45, 0), Vector3(0.9, 0.04, 0.34), Basis.IDENTITY, 0.0, 0.4, 0.4, 8)

func _box_hedge(l: int) -> void:
	_trough(l); ink(LEAF, "#16240f"); box(Vector3(0, 0.63, 0), Vector3(0.8, 0.3, 0.26), Basis.IDENTITY, 0.0, 0.4, 0.6, 63 - 4)
	for k in (420 if l == 0 else 110):
		var q := Vector3(_r.randf_range(-1, 1), _r.randf_range(-0.7, 1), _r.randf_range(-1, 1)); var ax := absf(q.x); var m := maxf(ax, maxf(absf(q.y), absf(q.z))); q /= maxf(m, 0.01)
		q = q.lerp(q.normalized() * 1.12, 0.35); var p := Vector3(q.x * 0.45, 0.66 + q.y * 0.21, q.z * 0.185) * Vector3(1, 1, 1) + Vector3(_r.randf_range(-0.02, 0.02), _r.randf_range(-0.03, 0.03), _r.randf_range(-0.02, 0.02))
		var n := (q * Vector3(0.6, 1.0, 1.1)).normalized(); var d := (n + Vector3(_r.randf_range(-1, 1), _r.randf_range(-0.4, 1), _r.randf_range(-1, 1)) * 0.8).normalized(); ink(LEAF, Color("#4d7030") * _r.randf_range(0.6, 1.25))
		leaf(p, d, d.cross(Vector3(_r.randf_range(-1, 1), 0.3, _r.randf_range(-1, 1))).normalized(), _r.randf_range(0.05, 0.08) * (1.0 if l == 0 else 1.9), _r.randf_range(0.028, 0.042) * (1.0 if l == 0 else 1.9), 0.1, n + Vector3.UP * 0.3, clampf(0.55 + q.y * 0.45, 0.35, 1.0), false)

func _box_croton(l: int) -> void:
	_trough(l); var cols := ["#c23b22", "#d9892a", "#e6b93a", "#3f6b2a", "#5a2a30", "#2f5a26", "#7a9a35"]
	for s in 3:
		var root := Vector3(-0.31 + s * 0.31 + _r.randf_range(-0.03, 0.03), 0.47, _r.randf_range(-0.04, 0.04)); var tall := _r.randf_range(0.34, 0.5); ink(WOOD, "#5a4a35"); bar([root, root + Vector3(0.02, tall * 0.8, 0.01)], 0.009, 4 if l == 0 else 3, 0.5)
		for k in (44 if l == 0 else 20):
			var f := (k + 0.5) / (44.0 if l == 0 else 20.0); var t := k * 2.4 + s; var d := Vector3(cos(t), lerpf(0.15, 1.1, f) + _r.randf_range(-0.2, 0.2), sin(t)).normalized(); ink(LEAF, Color(cols[(k + s * 2) % cols.size() if _r.randf() < 0.6 else 3]) * _r.randf_range(0.7, 1.1))
			leaf(root + Vector3(0, tall * (0.12 + 0.88 * f), 0), d, d.cross(Vector3.UP).normalized(), _r.randf_range(0.17, 0.26), _r.randf_range(0.05, 0.075) * (1.0 if l == 0 else 1.6), 0.25 + _r.randf() * 0.25, (d + Vector3.UP).normalized(), 0.45 + 0.55 * f, l == 0)

func _pot_palm(l: int) -> void:
	ink(STONE, Color.WHITE, 1.0); turn(Vector3.ZERO, [Vector3(0.17, 0, 0.5), Vector3(0.25, 0.3, 0.9), Vector3(0.275, 0.46, 1), Vector3(0.295, 0.47, 1), Vector3(0.295, 0.53, 1), Vector3(0.26, 0.53, 1), Vector3(0.25, 0.47, 0.6)], 20 if l == 0 else 9); ink(STONE, "#2a2019"); turn(Vector3(0, 0.47, 0), [Vector3(0.255, 0, 0.4), Vector3(0, 0.01, 0.4)], 9)
	for k in 12:
		var t := k * 2.4; var rise := lerpf(0.75, 1.35, _r.randf()); var reach := lerpf(0.75, 0.3, (rise - 0.75) / 0.6); var o := Vector3(cos(t), 0, sin(t)); var spine := []
		for q in 7: var f := q / 6.0; spine.append(Vector3(0, 0.48, 0) + o * (0.04 + reach * pow(f, 1.4)) + Vector3.UP * (rise * sin(f * 1.95) / 1.0 * 0.95))
		ink(LEAF, "#8a9a3f"); bar([spine[0], spine[2], spine[4], spine[6]], [0.009, 0.007, 0.005, 0.002], 4 if l == 0 else 3, 0.7)
		var n := 14 if l == 0 else 6
		for q in n:
			var f := lerpf(0.3, 1.0, float(q) / (n - 1)); var at := f * 6.0; var i := mini(int(at), 5); var p: Vector3 = spine[i].lerp(spine[i + 1], at - i); var along: Vector3 = (spine[i + 1] - spine[i]).normalized(); var out := along.cross(Vector3.UP).normalized()
			for s: float in [-1.0, 1.0]:
				var d := (out * s + along * 0.75 + Vector3.UP * 0.25).normalized(); ink(LEAF, Color("#4f7f2c") * _r.randf_range(0.7, 1.2))
				leaf(p, d, along.cross(d).cross(d).normalized(), 0.27 * (1.15 - 0.55 * absf(f - 0.55) * 2.0), 0.03 if l == 0 else 0.07, 0.28, Vector3.UP + d * 0.4, 0.6 + 0.4 * f, l == 0)

# ------------------------------------------------------------------ surface patterns
## One small texture array for all: r = lightness round 0.5, g b = slope. Layers: 0 dirt and scratches, 1 wood grain, 2 woven cane, 3 canvas threads.
const PX := 128
static func patterns() -> Texture2DArray:
	var im: Array[Image] = []; var nz := FastNoiseLite.new(); nz.seed = 7; nz.frequency = 1.0; nz.fractal_octaves = 4
	for l in 4:
		var h := PackedFloat32Array(); var tone := PackedFloat32Array(); h.resize(PX * PX); tone.resize(PX * PX)
		for y in PX:
			var fy := float(y) / PX
			for x in PX:
				var fx := float(x) / PX; var a := fx * TAU; var b := fy * TAU; var v := 0.0; var t := 0.5      # noise on a torus, so that it repeats without a seam
				match l:
					0: v = nz.get_noise_3d(cos(a) * 1.3 + cos(b) * 3.1, sin(a) * 1.3, sin(b) * 1.3 + 9.0) * 0.8; t = 0.5 + v * 0.5; v *= 0.25
					1: var g := nz.get_noise_3d(cos(a) * 0.35 + 4.0, sin(b) * 5.0, cos(b) * 5.0 + sin(a) * 0.35); v = 0.5 + 0.5 * sin(fy * TAU * 11.0 + g * 9.0); t = 0.36 + 0.24 * v + g * 0.25; v *= 0.5
					2:
						var cx := fx * 8.0; var cy := fy * 8.0; var over := (int(cx) + int(cy)) % 2 == 0; var u := absf(fposmod(cy if over else cx, 1.0) - 0.5) * 2.0; var w := absf(fposmod(cx if over else cy, 1.0) - 0.5) * 2.0
						v = sqrt(maxf(1.0 - u * u * 1.25, 0.0)) * (1.0 - 0.45 * w * w); t = 0.12 + 0.48 * v
					3: v = (0.5 + 0.5 * sin(fx * TAU * 32.0)) * (0.5 + 0.5 * sin(fy * TAU * 32.0)); t = 0.44 + 0.08 * v + 0.12 * nz.get_noise_3d(cos(a) * 2.0, sin(a) * 2.0, sin(b) * 0.6); v *= 0.3
				h[y * PX + x] = v; tone[y * PX + x] = t
		var px := PackedByteArray(); px.resize(PX * PX * 3)
		for y in PX:
			for x in PX:
				var k := y * PX + x; var gx := h[y * PX + (x + 1) % PX] - h[y * PX + (x + PX - 1) % PX]; var gy := h[((y + 1) % PX) * PX + x] - h[((y + PX - 1) % PX) * PX + x]
				px[k * 3] = int(clampf(tone[k], 0, 1) * 255.0); px[k * 3 + 1] = int(clampf(0.5 - gx * 0.8, 0, 1) * 255.0); px[k * 3 + 2] = int(clampf(0.5 - gy * 0.8, 0, 1) * 255.0)
		var i := Image.create_from_data(PX, PX, false, Image.FORMAT_RGB8, px); i.generate_mipmaps(); im.append(i)
	var out := Texture2DArray.new(); out.create_from_images(im); return out
