extends RefCounted
## Shapes of the railway, made in code: coach, passenger locomotive, freight locomotive, container cars, warning masts, arms. Front is -Z, y 0 is the top of the rail.
var st: SurfaceTool
var tris := 0

func begin() -> void: st = SurfaceTool.new(); st.begin(Mesh.PRIMITIVE_TRIANGLES)

func end() -> ArrayMesh: st.index(); st.generate_tangents(); return st.commit()

func _v(p: Vector3, n: Vector3, uv: Vector2, c: Color, id: int, num: float) -> void:
	st.set_color(c); st.set_uv(uv); st.set_uv2(Vector2(id, num)); st.set_normal(n); st.add_vertex(p)

## Corners in order round the face, seen from outside clockwise (Godot's front).
func quad(p: Array, n: Array, uv: Array, c: Color, id: int, num := 0.0) -> void:
	for i: int in [0, 1, 2, 0, 2, 3]: _v(p[i], n[i], uv[i], c, id, num)
	tris += 2

func flat(p: Array, uv: Array, c: Color, id: int, num := 0.0) -> void:
	var n: Vector3 = (p[2] - p[0]).cross(p[1] - p[0]).normalized(); quad(p, [n, n, n, n], uv, c, id, num)

func box(at: Vector3, size: Vector3, c: Color, id: int, num := 0.0, b := Basis(), skip_bottom := false) -> void:
	var h := size * 0.5
	for f: Array in [[Vector3.RIGHT, Vector3.BACK], [Vector3.LEFT, Vector3.FORWARD], [Vector3.BACK, Vector3.LEFT], [Vector3.FORWARD, Vector3.RIGHT], [Vector3.UP, Vector3.RIGHT], [Vector3.DOWN, Vector3.RIGHT]]:
		if skip_bottom and f[0] == Vector3.DOWN: continue
		var n: Vector3 = f[0]; var u: Vector3 = f[1]; var v := u.cross(n) if absf(n.y) > 0.5 else Vector3.UP; var p := []; var uv := []
		for q: Vector2 in [Vector2(-1, 1), Vector2(1, 1), Vector2(1, -1), Vector2(-1, -1)]:
			var x := (n + u * q.x + v * q.y) * h; p.append(at + b * x); var w := at + x; uv.append(Vector2(w.dot(u.abs()) , w.dot(v.abs())))
		if (p[2] - p[0]).cross(p[1] - p[0]).dot(b * n) < 0.0: p.reverse(); uv.reverse()
		quad(p, [b * n, b * n, b * n, b * n], uv, c, id, num)

func tube(a: Vector3, b: Vector3, r: float, c: Color, id: int, num := 0.0, sides := 8, caps := false, r2 := -1.0) -> void:
	var d := (b - a).normalized(); var x := (d.cross(Vector3.UP) if absf(d.y) < 0.9 else d.cross(Vector3.RIGHT)).normalized(); var y := d.cross(x); var l := a.distance_to(b); r2 = r if r2 < 0.0 else r2
	for i in sides:
		var m := TAU * i / sides; var k := TAU * (i + 1) / sides; var n0 := x * cos(m) + y * sin(m); var n1 := x * cos(k) + y * sin(k)
		var p := [a + n0 * r, a + n1 * r, b + n1 * r2, b + n0 * r2]; var n := [n0, n1, n1, n0]; var uv := [Vector2(0, m * r), Vector2(0, k * r), Vector2(l, k * r), Vector2(l, m * r)]
		if (p[2] - p[0]).cross(p[1] - p[0]).dot(n0 + n1) < 0.0: p.reverse(); n.reverse(); uv.reverse()
		quad(p, n, uv, c, id, num)
		if caps:
			for e: Array in [[a, -d, r], [b, d, r2]]:
				var q := [e[0], e[0] + n0 * e[2], e[0] + n1 * e[2]]; var w := [Vector2.ZERO, Vector2(cos(m), sin(m)) * e[2], Vector2(cos(k), sin(k)) * e[2]]
				if (q[2] - q[0]).cross(q[1] - q[0]).dot(e[1]) < 0.0: q.reverse(); w.reverse()
				for j in 3: _v(q[j], e[1], w[j], c, id, num)
				tris += 1

## A skin over cross sections [z, points of the right half from the bottom up]. how(section, strip) gives [colour, id, num] or [] for a hole.
func skin(sec: Array, how: Callable) -> void:
	var m: int = sec[0][1].size(); var P := []; var N := []
	for s: Array in sec: P.append((s[1] as Array).map(func(q: Vector2) -> Vector3: return Vector3(q.x, q.y, s[0])))
	for i in sec.size():
		var row := []
		for j in m:
			var a: Vector3 = P[i][maxi(j - 1, 0)]; var b: Vector3 = P[i][mini(j + 1, m - 1)]; if j == m - 1: b = Vector3(-a.x, a.y, a.z)
			var c: Vector3 = P[maxi(i - 1, 0)][j]; var d: Vector3 = P[mini(i + 1, sec.size() - 1)][j]; var n := (b - a).cross(d - c).normalized(); row.append(-n if n.dot(Vector3(P[i][j].x + 0.01, P[i][j].y - 2.0, 0.0)) < 0.0 else n)
		N.append(row)
	for i in sec.size() - 1:
		for j in m - 1:
			var h: Array = how.call(i, j)
			if h.is_empty(): continue
			for side: float in [1.0, -1.0]:
				var f := Vector3(side, 1, 1); var p := [P[i][j] * f, P[i][j + 1] * f, P[i + 1][j + 1] * f, P[i + 1][j] * f]; var n := [N[i][j] * f, N[i][j + 1] * f, N[i + 1][j + 1] * f, N[i + 1][j] * f]
				var uv := p.map(func(q: Vector3) -> Vector2: return Vector2(q.z + 40.0, q.y))
				if (p[2] - p[0]).cross(p[1] - p[0]).dot(n[0] + n[2]) < 0.0: p.reverse(); n.reverse(); uv.reverse()
				quad(p, n, uv, h[0], h[1], h[2])

## The flat end of a body.
func wall(z: float, pts: Array, out: float, c: Color, id: int, num := 0.0) -> void:
	for j in pts.size() - 1:
		var a: Vector2 = pts[j]; var b: Vector2 = pts[j + 1]; var p := [Vector3(a.x, a.y, z), Vector3(b.x, b.y, z), Vector3(-b.x, b.y, z), Vector3(-a.x, a.y, z)]
		if (p[2] - p[0]).cross(p[1] - p[0]).z * out < 0.0: p.reverse()
		if absf(b.x) < 0.01: p[1].x = 0.002; p[2].x = -0.002
		var n := Vector3(0, 0, out); quad(p, [n, n, n, n], p.map(func(q: Vector3) -> Vector2: return Vector2(q.x, q.y)), c, id, num)

const DARK := Color(0.022, 0.022, 0.024)
const GREY := Color(0.10, 0.105, 0.11)
const STEEL := Color(0.30, 0.30, 0.30)

func bogie(z: float, base := 2.6, wheel := 0.457) -> void:
	for s: float in [-1.0, 1.0]:
		box(Vector3(s * 1.02, 0.60, z), Vector3(0.14, 0.24, base + 0.9), DARK, 2); box(Vector3(s * 1.05, 0.86, z), Vector3(0.24, 0.26, 0.7), DARK, 2)
		for e: float in [-0.5, 0.5]:
			tube(Vector3(s * 0.70, wheel, z + e * base), Vector3(s * 0.84, wheel, z + e * base), wheel, Color(0.05, 0.04, 0.035), 2, 0.0, 20, true); box(Vector3(s * 1.06, wheel, z + e * base), Vector3(0.20, 0.27, 0.34), GREY, 2)
			tube(Vector3(s * 1.04, 0.62, z + e * (base - 0.62)), Vector3(s * 1.04, 0.92, z + e * (base - 0.62)), 0.10, DARK, 2)
	for e: float in [-0.5, 0.5]: tube(Vector3(-0.7, wheel, z + e * base), Vector3(0.7, wheel, z + e * base), 0.09, DARK, 2, 0.0, 6)
	box(Vector3(0, 0.72, z), Vector3(1.9, 0.18, 0.6), DARK, 2)

const BODY: Array = [Vector2(1.34, 0.98), Vector2(1.53, 1.16), Vector2(1.565, 1.78), Vector2(1.565, 3.06), Vector2(1.50, 3.42), Vector2(1.27, 3.80), Vector2(0.86, 4.08), Vector2(0.40, 4.20), Vector2(0.0, 4.23)]

static func body(h: float, w: float) -> Array: return BODY.map(func(q: Vector2) -> Vector2: return Vector2(q.x * w, 0.98 + (q.y - 0.98) * (h - 0.98) / 3.25))

func coach() -> ArrayMesh:
	begin(); var pale := Color(0.66, 0.67, 0.68); var roof := Color(0.30, 0.31, 0.32); var z := [-12.75, -12.6, -12.0, -11.0, -10.56, 0.0, 10.56, 11.0, 12.0, 12.6, 12.75]; var sec := []
	for q: float in z: sec.append([q, body(4.23 if absf(q) < 12.7 else 4.17, 1.0 if absf(q) < 12.7 else 0.975)])
	skin(sec, func(i: int, j: int) -> Array:
		if j == 2: return [pale, 1 if absf(z[i] + z[i + 1]) < 10.6 else 0, 0.0]
		return [pale, 0, 1.0] if j < 2 else [pale if j == 3 else roof, 0, 0.0])
	for s: float in [-1.0, 1.0]:
		wall(s * 12.75, sec[0][1], s, Color(0.20, 0.205, 0.21), 0); box(Vector3(0, 2.25, s * 12.88), Vector3(1.25, 2.45, 0.34), Color(0.012, 0.012, 0.012), 15); box(Vector3(0, 0.86, s * 12.9), Vector3(0.36, 0.26, 0.5), DARK, 2)
		for e: float in [-1.0, 1.0]:                            # doors with a window, a step under each
			var x := s * 1.572; var w := e * 11.5
			_panel(x, w, 0.92, 1.18, 3.2, Color(0.44, 0.45, 0.46), 0); _panel(x + s * 0.006, w, 0.42, 1.95, 2.95, DARK, 12); _panel(x + s * 0.004, w + 0.56, 0.05, 1.5, 2.6, STEEL, 10); box(Vector3(s * 1.45, 0.78, w), Vector3(0.26, 0.05, 0.9), GREY, 2)
		box(Vector3(s * 1.18, 0.72, 0.0), Vector3(0.5, 0.52, 9.4), GREY, 2); box(Vector3(s * 1.20, 0.68, -5.4), Vector3(0.52, 0.6, 1.1), DARK, 2); box(Vector3(s * 1.20, 0.70, 5.6), Vector3(0.52, 0.55, 0.9), DARK, 2)
	box(Vector3(0, 0.80, 0), Vector3(1.9, 0.36, 12.6), DARK, 2)
	for q: float in [-6.6, 6.6]:
		box(Vector3(0, 4.27, q), Vector3(1.75, 0.22, 3.4), roof, 0)
		for k: float in [-0.9, 0.9]: tube(Vector3(0, 4.37, q + k), Vector3(0, 4.42, q + k), 0.48, DARK, 13, 0.0, 14, true)
	bogie(-9.1); bogie(9.1); return end()

func _panel(x: float, z: float, w: float, y0: float, y1: float, c: Color, id: int, num := 0.0) -> void:
	var p := [Vector3(x, y1, z - w * 0.5), Vector3(x, y1, z + w * 0.5), Vector3(x, y0, z + w * 0.5), Vector3(x, y0, z - w * 0.5)]
	if (p[2] - p[0]).cross(p[1] - p[0]).x * x < 0.0: p.reverse()
	flat(p, p.map(func(q: Vector3) -> Vector2: return Vector2(q.z + 40.0, q.y)), c, id, num)

func engine() -> ArrayMesh:
	begin(); var pale := Color(0.66, 0.67, 0.68); var roof := Color(0.22, 0.225, 0.23)
	var sec := [[-10.62, body(1.95, 0.70)], [-10.45, body(2.18, 0.84)], [-10.05, body(2.42, 0.93)], [-9.55, body(2.66, 0.975)], [-8.28, body(3.98, 0.995)], [-7.7, body(4.20, 1.0)], [-6.9, body(4.23, 1.0)], [0.0, body(4.23, 1.0)], [10.3, body(4.23, 1.0)], [10.55, body(4.17, 0.97)]]
	skin(sec, func(i: int, j: int) -> Array:
		if i == 3 and j >= 4: return [DARK, 12, 0.0]
		if i < 3 and j >= 3: return [Color(0.03, 0.03, 0.033), 0, 0.0]
		if j < 2 or (i <= 5 and j <= 3): return [pale, 0, 1.0]
		return [pale if j <= 3 else roof, 0, 0.0])
	wall(-10.62, sec[0][1], -1.0, Color(0.03, 0.03, 0.033), 0); wall(10.55, sec[9][1], 1.0, GREY, 0)
	box(Vector3(0, 0.62, -10.35), Vector3(2.5, 0.62, 0.35), DARK, 2, 0.0, Basis(Vector3.RIGHT, 0.25)); box(Vector3(0, 0.92, -10.75), Vector3(0.4, 0.3, 0.5), DARK, 2)
	for s: float in [-1.0, 1.0]:
		for k in 2: tube(Vector3(s * (0.62 + 0.25 * k), 1.50, -10.60 + 0.06 * k), Vector3(s * (0.62 + 0.25 * k), 1.50, -10.66 + 0.06 * k), 0.095, Color.WHITE, 4, 0.0, 14, true)
		tube(Vector3(s * 0.75, 1.24, -10.60), Vector3(s * 0.75, 1.24, -10.66), 0.07, Color.WHITE, 5, 2.0, 12, true)
		tube(Vector3(s * 0.11, 4.13, -8.15), Vector3(s * 0.11, 4.11, -8.24), 0.085, Color.WHITE, 4, 0.0, 12, true)
		var x := s * 1.573
		_panel(x, -7.25, 0.85, 2.35, 3.05, DARK, 12); _panel(x, -6.15, 0.72, 1.2, 3.12, Color(0.40, 0.41, 0.42), 0); _panel(x + s * 0.006, -6.15, 0.44, 2.3, 2.95, DARK, 12)
		for k in 3: _panel(x, -3.6 + k * 2.1, 1.75, 1.95, 3.0, Color(0.16, 0.165, 0.17), 13)
		_panel(x, 5.6, 4.2, 1.7, 3.02, Color(0.16, 0.165, 0.17), 13)
		box(Vector3(s * 1.15, 0.62, 0.2), Vector3(0.62, 0.70, 6.2), GREY, 2); tube(Vector3(s * 1.50, 1.2, -5.62), Vector3(s * 1.62, 3.0, -5.62), 0.018, STEEL, 10, 0.0, 6); tube(Vector3(s * 1.62, 1.2, -6.66), Vector3(s * 1.62, 3.0, -6.66), 0.018, STEEL, 10, 0.0, 6)
	box(Vector3(0, 0.78, 0.2), Vector3(1.8, 0.45, 8.0), DARK, 2)
	for q: float in [-4.2, -2.6, 3.4, 5.4, 7.4]: tube(Vector3(0, 4.20, q), Vector3(0, 4.34, q), 0.62, Color(0.05, 0.05, 0.052), 13, 0.0, 16, true)
	box(Vector3(0, 4.26, 0.6), Vector3(0.9, 0.16, 1.4), DARK, 2); box(Vector3(0, 2.2, 10.66), Vector3(1.2, 2.3, 0.3), Color(0.012, 0.012, 0.012), 15)
	bogie(-7.0, 2.8, 0.53); bogie(7.0, 2.8, 0.53); return end()

func hauler() -> ArrayMesh:
	begin(); var blue := Color(0.018, 0.045, 0.11); var cream := Color(0.62, 0.56, 0.42)
	box(Vector3(0, 1.26, 0), Vector3(2.95, 0.28, 17.0), Color(0.03, 0.03, 0.032), 0); box(Vector3(0, 0.75, 0), Vector3(2.7, 0.78, 5.2), DARK, 2); box(Vector3(0, 1.0, 0), Vector3(1.5, 0.3, 16.6), DARK, 2)
	box(Vector3(0, 2.60, 2.75), Vector3(1.72, 2.4, 11.1), blue, 0, 0.0, Basis(), true); box(Vector3(0, 3.86, 2.75), Vector3(1.45, 0.16, 11.0), blue, 0); box(Vector3(0, 2.18, -6.75), Vector3(1.72, 1.56, 2.3), blue, 0, 0.0, Basis(), true); box(Vector3(0, 2.98, -6.75), Vector3(1.45, 0.10, 2.2), blue, 0)
	box(Vector3(0, 2.80, -4.2), Vector3(2.92, 2.80, 2.75), blue, 0, 0.0, Basis(), true); box(Vector3(0, 4.25, -4.2), Vector3(2.5, 0.14, 2.9), blue, 0)
	for s: float in [-1.0, 1.0]:
		var x := s * 0.866; _panel(s * 1.466, -4.2, 1.5, 3.08, 3.78, DARK, 12); _panel(s * 1.463, -4.2, 2.74, 2.42, 2.78, cream, 0); _panel(x, 2.75, 11.08, 2.42, 2.78, cream, 0); _panel(x, -6.75, 2.28, 2.42, 2.78, cream, 0); _panel(x + s * 0.004, 7.0, 1.9, 2.85, 3.68, GREY, 13); _panel(x + s * 0.004, -0.6, 2.4, 2.9, 3.6, GREY, 13)
		for k in 9: _panel(x + s * 0.003, -1.9 + k * 1.1, 0.025, 1.45, 3.7, Color(0.006, 0.01, 0.02), 0)
		flat([Vector3(s * 0.95 - 0.33, 3.82, -5.59), Vector3(s * 0.95 + 0.33, 3.82, -5.59), Vector3(s * 0.95 + 0.33, 3.12, -5.59), Vector3(s * 0.95 - 0.33, 3.12, -5.59)], [Vector2(0, 3.8), Vector2(0.6, 3.8), Vector2(0.6, 3.1), Vector2(0, 3.1)], DARK, 12)
		tube(Vector3(s * 1.42, 2.45, -8.3), Vector3(s * 1.42, 2.45, -5.7), 0.018, cream, 10, 0.0, 6); tube(Vector3(s * 1.42, 2.45, -2.75), Vector3(s * 1.42, 2.45, 8.3), 0.018, cream, 10, 0.0, 6); tube(Vector3(s * 1.42, 2.45, -8.35), Vector3(s * 0.3, 2.45, -8.45), 0.018, cream, 10, 0.0, 6)
		for k in 12:
			var q := -8.3 + k * 1.51
			if q < -5.8 or q > -2.8: tube(Vector3(s * 1.42, 1.4, q), Vector3(s * 1.42, 2.45, q), 0.016, cream, 10, 0.0, 6)
		for e: float in [-8.55, 8.55]: for k in 3: box(Vector3(s * 1.32, 0.45 + 0.32 * k, e), Vector3(0.5, 0.04, 0.35), GREY, 2)
		tube(Vector3(s * 0.12, 4.02, -5.60), Vector3(s * 0.12, 4.02, -5.68), 0.09, Color.WHITE, 4, 0.0, 14, true); tube(Vector3(s * 1.05, 1.75, -7.88), Vector3(s * 1.05, 1.75, -7.98), 0.08, Color.WHITE, 4, 0.0, 12, true); tube(Vector3(s * 0.8, 3.7, 8.30), Vector3(s * 0.8, 3.7, 8.36), 0.06, Color.WHITE, 5, 2.0, 10, true)
	for q: float in [3.2, 5.0, 7.0]: tube(Vector3(0, 3.92, q), Vector3(0, 4.12, q), 0.60, Color(0.03, 0.04, 0.05), 13, 0.0, 16, true)
	tube(Vector3(0, 3.92, 0.9), Vector3(0, 4.22, 0.9), 0.16, DARK, 2, 0.0, 10, true)
	for e: float in [-1.0, 1.0]: box(Vector3(0, 0.62, e * 8.75), Vector3(2.7, 0.75, 0.06), DARK, 2); box(Vector3(0, 0.88, e * 8.95), Vector3(0.36, 0.3, 0.5), DARK, 2)
	bogie(-5.6, 2.74, 0.50); bogie(5.6, 2.74, 0.50); return end()

const BOXES: Array = [Color(0.30, 0.055, 0.035), Color(0.03, 0.085, 0.20), Color(0.55, 0.54, 0.50), Color(0.40, 0.17, 0.035), Color(0.045, 0.16, 0.09), Color(0.17, 0.18, 0.19), Color(0.42, 0.40, 0.33), Color(0.06, 0.13, 0.17)]

func crate(at: Vector3, l: float, h: float, c: Color) -> void:
	for s: float in [-1.0, 1.0]:
		_panel(s * 1.215, at.z, l, at.y + 0.12, at.y + h - 0.10, c, 7)
		for y: float in [at.y + 0.06, at.y + h - 0.05]: box(Vector3(s * 1.20, y, at.z), Vector3(0.075, 0.12, l), c, 7, 1.0)
		for e: float in [-1.0, 1.0]: box(Vector3(s * 1.18, at.y + h * 0.5, at.z + e * (l * 0.5 - 0.06)), Vector3(0.13, h, 0.13), c, 7, 1.0)
		box(Vector3(0, at.y + h * 0.5, at.z + s * (l * 0.5 - 0.03)), Vector3(2.34, h - 0.1, 0.05), c, 7, 1.0)
		for k: float in [-0.75, -0.3, 0.3, 0.75]: tube(Vector3(k, at.y + 0.12, at.z + s * (l * 0.5 + 0.03)), Vector3(k, at.y + h - 0.12, at.z + s * (l * 0.5 + 0.03)), 0.02, STEEL, 10, 0.0, 5)
	box(Vector3(0, at.y + h - 0.03, at.z), Vector3(2.4, 0.04, l - 0.1), c, 7, 1.0)

func well(n: int) -> ArrayMesh:
	begin(); var c := Color(0.13, 0.045, 0.03) if n % 2 == 0 else Color(0.30, 0.22, 0.05)
	for s: float in [-1.0, 1.0]:
		box(Vector3(s * 1.38, 0.86, 0), Vector3(0.16, 0.78, 13.2), c, 7, 1.0); for k in 9: box(Vector3(s * 1.47, 0.86, -5.8 + k * 1.45), Vector3(0.05, 0.72, 0.09), c, 7, 1.0)
		box(Vector3(0, 1.10, s * 8.2), Vector3(2.7, 0.22, 3.6), c, 7, 1.0); box(Vector3(0, 0.86, s * 10.45), Vector3(0.4, 0.3, 0.9), DARK, 2); box(Vector3(0, 1.28, s * 9.6), Vector3(2.7, 0.10, 0.5), GREY, 2)
		for e: float in [-1.0, 1.0]: tube(Vector3(e * 1.25, 0.6, s * 9.95), Vector3(e * 1.25, 1.75, s * 9.95), 0.018, GREY, 10, 0.0, 5)
	box(Vector3(0, 0.42, 0), Vector3(2.7, 0.10, 12.4), DARK, 2); bogie(-8.9, 1.78, 0.457); bogie(8.9, 1.78, 0.457)
	crate(Vector3(0, 0.50, 0), 12.19, 2.90 if n != 2 else 2.59, BOXES[n * 3 % 8])
	if n != 3: crate(Vector3(0, 3.41 if n != 2 else 3.10, 0), 16.15 if n % 2 == 0 else 12.19, 2.90, BOXES[(n * 3 + 1) % 8])
	return end()

## Warning mast beside the road: it looks along -Z at the drivers. The arm is a mesh of its own.
func mast(count: int) -> ArrayMesh:
	begin(); var al := Color(0.52, 0.53, 0.54); var white := Color(0.74, 0.74, 0.72); var black := Color(0.012, 0.012, 0.012)
	box(Vector3(0, 0.02, 0), Vector3(0.9, 0.24, 0.9), Color(0.42, 0.41, 0.38), 8); tube(Vector3(0, 0.1, 0), Vector3(0, 4.55, 0), 0.057, al, 10, 0.0, 12, true); box(Vector3(0, 0.22, 0), Vector3(0.34, 0.18, 0.34), al, 10)
	for s: float in [-1.0, 1.0]:                                # crossed boards, both faces
		for f: float in [-1.0, 1.0]:
			var b := Basis(Vector3.BACK, s * PI * 0.25); box(Vector3(0, 3.95, f * (0.075 if s > 0 else 0.095)), Vector3(1.22, 0.23, 0.012), white, 11, 0.0, b)
		tube(Vector3(-0.70 * s, 2.72, 0), Vector3(0, 2.72, 0), 0.03, al, 10, 0.0, 8)
		for f: float in [-1.0, 1.0]:                            # lamp pair, forwards and back
			var c := Vector3(s * 0.38, 2.72, f * 0.10); tube(c, c + Vector3(0, 0, f * 0.02), 0.255, black, 2, 0.0, 24, true); tube(c + Vector3(0, 0, f * 0.02), c + Vector3(0, 0, f * 0.05), 0.152, Color.WHITE, 5, 0.0 if s * f > 0 else 1.0, 22, true)
			for k in 9:                                         # hood over the lens
				var a0 := PI * (k / 9.0) ; var a1 := PI * ((k + 1) / 9.0); var p0 := Vector3(cos(a0), sin(a0), 0) * 0.17; var p1 := Vector3(cos(a1), sin(a1), 0) * 0.17; var far := Vector3(0, -0.02, f * 0.26)
				for turn in 2: var p := [c + p0, c + p1, c + p1 + far, c + p0 + far]; if turn == 1: p.reverse(); flat(p, [Vector2.ZERO, Vector2.ZERO, Vector2.ONE, Vector2.ONE], black, 2)
	if count > 1: for f: float in [-1.0, 1.0]: box(Vector3(0, 3.30, f * 0.075), Vector3(0.68, 0.24, 0.012), white, 11)
	tube(Vector3(0, 4.55, 0), Vector3(0, 4.60, 0), 0.05, al, 10); tube(Vector3(0, 4.60, 0), Vector3(0, 4.70, 0), 0.15, al, 10, 0.0, 16, true, 0.10)      # bell
	box(Vector3(0, 1.15, 0.24), Vector3(0.36, 0.52, 0.40), al, 10); tube(Vector3(-0.27, 1.20, 0.24), Vector3(0.27, 1.20, 0.24), 0.05, STEEL, 10)
	return end()

## Arm along -X from the pivot; the weights hang on the other side.
func arm(l: float) -> ArrayMesh:
	begin()
	for s: float in [-1.0, 1.0]: box(Vector3(0.34, 0.0, s * 0.27), Vector3(0.95, 0.10, 0.025), Color(0.3, 0.3, 0.3), 10); box(Vector3(0.80, -0.02, s * 0.27), Vector3(0.22, 0.36, 0.08), GREY, 2)
	box(Vector3(-0.35, 0.0, 0), Vector3(0.75, 0.13, 0.05), Color(0.5, 0.5, 0.5), 10)
	var n := maxi(int(l / 1.2), 3)
	for k in n: var a := -0.6 - (l - 0.6) * k / n; var b := -0.6 - (l - 0.6) * (k + 1) / n; var h := lerpf(0.115, 0.075, float(k) / n); box(Vector3((a + b) * 0.5, 0, 0), Vector3(a - b, h, 0.032), Color.WHITE, 6)
	for q: float in [0.33, 0.66, 0.985]:
		var x := -l * q; box(Vector3(x, 0.10, 0), Vector3(0.06, 0.10, 0.05), DARK, 2)
		for f: float in [-1.0, 1.0]: tube(Vector3(x, 0.14, f * 0.03), Vector3(x, 0.14, f * 0.07), 0.055, Color.WHITE, 5, 2.5 + 0.6 if q < 0.9 else 2.6, 12, true)
	return end()

func hut() -> ArrayMesh:
	begin(); var c := Color(0.50, 0.51, 0.51); box(Vector3(0, 0.1, 0), Vector3(2.3, 0.4, 2.0), Color(0.4, 0.39, 0.36), 8); box(Vector3(0, 1.5, 0), Vector3(1.9, 2.4, 1.6), c, 10); box(Vector3(0, 2.76, 0), Vector3(2.1, 0.12, 1.85), c, 10)
	box(Vector3(0.3, 1.4, -0.81), Vector3(0.8, 1.9, 0.03), Color(0.44, 0.45, 0.45), 10); box(Vector3(0.0, 1.45, -0.84), Vector3(0.05, 0.16, 0.04), DARK, 2); box(Vector3(-0.6, 2.2, -0.82), Vector3(0.36, 0.26, 0.03), DARK, 13); return end()

## Car of the people mover, 11.9 m, on rubber tyres; front (-Z) with white lamps, back with red ones. y 0 is the running surface, the floor lies at 1.02 m.
func mover() -> ArrayMesh:
	begin(); var pale := Color(0.62, 0.635, 0.64); var roof := Color(0.42, 0.43, 0.44)
	var side := func(w: float, h: float) -> Array: return [Vector2(1.22 * w, 0.34), Vector2(1.38 * w, 0.52), Vector2(1.41 * w, 1.30), Vector2(1.40 * w, 2.95), Vector2(1.30 * w, h - 0.22), Vector2(1.02 * w, h - 0.05), Vector2(0.5 * w, h), Vector2(0.0, h + 0.02)]
	var z := [-5.95, -5.86, -5.5, -4.9, 0.0, 4.9, 5.5, 5.86, 5.95]; var sec := []
	for q: float in z: var e := absf(q); var w := 0.90 if e > 5.9 else 0.945 if e > 5.8 else 0.985 if e > 5.4 else 1.0; sec.append([q, side.call(w, 3.32 if e > 5.8 else 3.42)])
	skin(sec, func(i: int, j: int) -> Array:
		if j == 2: return [pale, 1 if i > 2 and i < 6 - 1 else 0, 0.0]
		return [pale, 0, 1.0 if j == 1 else 0.0] if j < 4 else [roof, 0, 0.0])
	for s: float in [-1.0, 1.0]:
		wall(s * 5.95, sec[0][1], s, pale, 0)
		var f := func(x0: float, x1: float, y0: float, y1: float, o: float, c: Color, id: int, num: float) -> void:
			var p := [Vector3(x0, y1, s * (5.95 + o)), Vector3(x1, y1, s * (5.95 + o)), Vector3(x1, y0, s * (5.95 + o)), Vector3(x0, y0, s * (5.95 + o))]
			if (p[2] - p[0]).cross(p[1] - p[0]).z * s < 0.0: p.reverse()
			flat(p, p.map(func(q: Vector3) -> Vector2: return Vector2(q.x, q.y)), c, id, num)
		f.call(-1.06, 1.06, 1.42, 2.80, 0.006, DARK, 12, 0.0); f.call(-0.62, 0.62, 2.86, 3.10, 0.008, Color(0.012, 0.012, 0.013), 15, 0.0)      # windscreen, destination board
		f.call(-1.12, 1.12, 0.66, 0.92, 0.006, Color(0.03, 0.03, 0.033), 0, 0.0)
		for x: float in [-0.88, 0.88]: tube(Vector3(x, 1.12, s * 5.95), Vector3(x, 1.12, s * 5.975), 0.10, Color.WHITE, 4 if s < 0.0 else 5, 0.0, 14, true)
		tube(Vector3(-0.55, 1.62, s * 5.99), Vector3(-0.1, 2.35, s * 5.99), 0.012, DARK, 2, 0.0, 5)
		box(Vector3(0, 0.42, s * 6.06), Vector3(0.34, 0.24, 0.36), DARK, 2)
		for e: float in [-1.0, 1.0]:                            # two doors a side, two leaves each, glass nearly to the floor
			var q := e * 2.75; _panel(s * 1.417, q, 2.10, 1.02, 3.02, Color(0.40, 0.415, 0.42), 0)
			for k: float in [-0.51, 0.51]: _panel(s * 1.424, q + k, 0.80, 1.32, 2.86, DARK, 12)
			_panel(s * 1.427, q, 0.03, 1.02, 3.02, Color(0.02, 0.02, 0.02), 2)
			for w: float in [-0.95, 0.95]: tube(Vector3(s * 0.86, 0.46, e * 3.5 + w * 0.0), Vector3(s * 1.14, 0.46, e * 3.5 + w * 0.0), 0.46, Color(0.02, 0.02, 0.021), 2, 0.0, 18, true)
	box(Vector3(0, 0.62, 0), Vector3(1.7, 0.5, 10.4), DARK, 2)
	for q: float in [-3.1, 3.1]: box(Vector3(0, 3.52, q), Vector3(1.9, 0.24, 2.4), roof, 0); _panel(0.951, q, 2.0, 3.44, 3.6, DARK, 13); _panel(-0.951, q, 2.0, 3.44, 3.6, DARK, 13)
	return end()

## End car of the elevated railway, 22.8 m, cab at -Z.
func cab() -> ArrayMesh:
	begin(); var pale := Color(0.60, 0.61, 0.62); var roof := Color(0.34, 0.35, 0.36); var z := [-11.4, -11.28, -10.8, -9.7, -9.2, 9.6, 10.6, 11.2, 11.3]; var sec := []
	for q: float in z: sec.append([q, body(3.86 if q > -11.3 else 3.74, 0.93 if q < -11.3 else 0.965 if q < -11.0 else 1.0 if q < 11.25 else 0.975)])
	skin(sec, func(i: int, j: int) -> Array:
		if j == 2: return [pale, 1 if i == 4 else 0, 0.0]
		return [pale, 0, 1.0 if j == 1 else 0.0] if j < 4 else [roof, 0, 0.0])
	wall(-11.4, sec[0][1], -1.0, Color(0.05, 0.055, 0.06), 0); wall(11.3, sec[8][1], 1.0, GREY, 0); box(Vector3(0, 2.1, 11.38), Vector3(1.1, 2.2, 0.2), Color(0.012, 0.012, 0.012), 15)
	flat([Vector3(-1.25, 3.25, -11.41), Vector3(1.25, 3.25, -11.41), Vector3(1.25, 2.02, -11.41), Vector3(-1.25, 2.02, -11.41)], [Vector2(-1.2, 3.2), Vector2(1.2, 3.2), Vector2(1.2, 2.0), Vector2(-1.2, 2.0)], DARK, 12)
	for s: float in [-1.0, 1.0]: tube(Vector3(s * 1.12, 1.58, -11.38), Vector3(s * 1.12, 1.58, -11.43), 0.10, Color.WHITE, 4, 0.0, 14, true); tube(Vector3(s * 0.86, 1.58, -11.38), Vector3(s * 0.86, 1.58, -11.43), 0.08, Color.WHITE, 5, 2.0, 12, true)
	_sides(); return end()

## Middle car of the elevated railway.
func mid() -> ArrayMesh:
	begin(); var pale := Color(0.60, 0.61, 0.62); var roof := Color(0.34, 0.35, 0.36); var z := [-11.3, -11.2, -10.6, -9.6, 9.6, 10.6, 11.2, 11.3]; var sec := []
	for q: float in z: sec.append([q, body(3.86, 1.0 if absf(q) < 11.25 else 0.975)])
	skin(sec, func(i: int, j: int) -> Array:
		if j == 2: return [pale, 1 if i == 3 else 0, 0.0]
		return [pale, 0, 1.0 if j == 1 else 0.0] if j < 4 else [roof, 0, 0.0])
	for s: float in [-1.0, 1.0]: wall(s * 11.3, sec[0][1], s, GREY, 0); box(Vector3(0, 2.1, s * 11.38), Vector3(1.1, 2.2, 0.2), Color(0.012, 0.012, 0.012), 15)
	_sides(); return end()

func _sides() -> void:
	for s: float in [-1.0, 1.0]:
		for q: float in [-7.4, 0.0, 7.4]:
			_panel(s * 1.572, q, 1.50, 1.16, 3.12, Color(0.40, 0.415, 0.42), 0); _panel(s * 1.580, q, 0.03, 1.16, 3.12, Color(0.02, 0.02, 0.02), 2)
			for k: float in [-0.37, 0.37]: _panel(s * 1.578, q + k, 0.50, 1.95, 2.95, DARK, 12)
		box(Vector3(s * 1.15, 0.72, 0.0), Vector3(0.5, 0.50, 8.4), GREY, 2)
	box(Vector3(0, 0.80, 0), Vector3(1.9, 0.36, 11.0), DARK, 2)
	for q: float in [-5.4, 5.4]: box(Vector3(0, 3.92, q), Vector3(1.8, 0.22, 3.2), Color(0.34, 0.35, 0.36), 0)
	bogie(-7.8, 2.3); bogie(7.8, 2.3)
