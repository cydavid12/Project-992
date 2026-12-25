extends RefCounted
## Local-space prototypes. UV.x is the material kind, UV.y the phase (filled when instanced).
## CUSTOM0 wing (side, span, chord, anim), CUSTOM1 hinge, CUSTOM2 axis. No textures.
## Kinds: 0 feather, 1 wet skin, 2 paint, 3 glass, 4 cloth, 5 rubber, 6 lamp, 7 window, 8 soft.
const KINDS := ["gull", "pelican", "frigate", "pigeon", "dolphin", "speedboat", "sail", "yacht", "taxi", "ski", "cruise", "plane", "banner", "heli", "kite", "scooter", "bike", "jogger", "police", "performer", "flamingo", "umbrella", "bolt", "leaf", "paper", "steam", "moth"]
const AIR := {"gull": true, "pelican": true, "frigate": true, "pigeon": true, "plane": true, "banner": true, "heli": true, "kite": true, "bolt": true, "cruise": true, "moth": true}

var cur := 0
var P: Array
var N: Array
var C: Array
var UV: Array
var W: Array
var H: Array
var A: Array
var ACC: Array
var LK: Array
var IX: Array

func _reset() -> void:
	cur = 0
	P = [PackedVector3Array(), PackedVector3Array()]
	N = [PackedVector3Array(), PackedVector3Array()]
	C = [PackedColorArray(), PackedColorArray()]
	UV = [PackedVector2Array(), PackedVector2Array()]
	W = [PackedFloat32Array(), PackedFloat32Array()]
	H = [PackedFloat32Array(), PackedFloat32Array()]
	A = [PackedFloat32Array(), PackedFloat32Array()]
	ACC = [PackedVector3Array(), PackedVector3Array()]
	LK = [PackedInt32Array(), PackedInt32Array()]
	IX = [PackedInt32Array(), PackedInt32Array()]

func vert(at: Vector3, col: Color, kind: float, wing := Vector4.ZERO, nlock := Vector3.ZERO, hinge := Vector3.ZERO, axis := Vector3(0, 0, 1)) -> int:
	var s := cur
	var i: int = P[s].size()
	P[s].append(at)
	var locked := nlock.length_squared() > 0.04
	N[s].append(nlock if locked else Vector3.ZERO)
	LK[s].append(1 if locked else 0)
	C[s].append(col)
	UV[s].append(Vector2(kind, 0.0))
	W[s].append(wing.x); W[s].append(wing.y); W[s].append(wing.z); W[s].append(wing.w)
	H[s].append(hinge.x); H[s].append(hinge.y); H[s].append(hinge.z); H[s].append(0.0)
	A[s].append(axis.x); A[s].append(axis.y); A[s].append(axis.z); A[s].append(0.0)
	ACC[s].append(Vector3.ZERO)
	return i

func tri(a: int, b: int, c: int) -> void:
	var s := cur
	IX[s].append(a); IX[s].append(b); IX[s].append(c)
	var fn: Vector3 = (P[s][b] - P[s][a]).cross(P[s][c] - P[s][a])
	if LK[s][a] == 0: ACC[s][a] += fn
	if LK[s][b] == 0: ACC[s][b] += fn
	if LK[s][c] == 0: ACC[s][c] += fn

func squad(a: int, b: int, c: int, d: int) -> void:
	tri(a, b, c); tri(a, c, d)

func fquad(pts: Array, col: Color, kind: float, wing := Vector4.ZERO, hinge := Vector3.ZERO, axis := Vector3(0, 0, 1)) -> void:
	if pts.size() < 3: return
	var fn: Vector3 = (pts[1] - pts[0]).cross(pts[min(2, pts.size() - 1)] - pts[0])
	if fn.length_squared() < 1e-12: return
	fn = fn.normalized()
	var ids: Array = []
	for pt in pts:
		ids.append(vert(pt, col, kind, wing, fn, hinge, axis))
	for i in range(1, ids.size() - 1):
		tri(ids[0], ids[i], ids[i + 1])

func box(c: Vector3, s: Vector3, col: Color, kind: float) -> void:
	var x := s.x * 0.5; var y := s.y * 0.5; var z := s.z * 0.5
	var q := [c + Vector3(-x, -y, -z), c + Vector3(x, -y, -z), c + Vector3(x, y, -z), c + Vector3(-x, y, -z), c + Vector3(-x, -y, z), c + Vector3(x, -y, z), c + Vector3(x, y, z), c + Vector3(-x, y, z)]
	fquad([q[0], q[1], q[2], q[3]], col, kind)
	fquad([q[5], q[4], q[7], q[6]], col, kind)
	fquad([q[1], q[5], q[6], q[2]], col, kind)
	fquad([q[4], q[0], q[3], q[7]], col, kind)
	fquad([q[3], q[2], q[6], q[7]], col, kind)
	fquad([q[4], q[5], q[1], q[0]], col, kind)

func wing(side: float, stations: Array, c0: Color, c1: Color, anim: float, kind := 0.0) -> void:
	var prev: Array = []
	var nst := stations.size()
	for s in nst:
		var st: Array = stations[s]
		var span := float(s) / float(nst - 1)
		var col: Color = c0.lerp(c1, span)
		var x := float(st[0]) * side
		var y := float(st[1])
		## kind 0 is a feather. The airliner passes paint so a metal wing is not a bird.
		var lead := vert(Vector3(x, y, float(st[2])), col, kind, Vector4(side, span, -1.0, anim))
		var trail := vert(Vector3(x, y - 0.006, float(st[3])), col.lerp(Color(0.94, 0.93, 0.9, col.a), 0.3), kind, Vector4(side, span, 1.0, anim))
		if prev.size() == 2:
			if side > 0.0: squad(prev[0], lead, trail, prev[1])
			else: squad(prev[1], trail, lead, prev[0])
		prev = [lead, trail]

func prism(a: Vector3, b: Vector3, ra: float, rb: float, col: Color, kind: float) -> void:
	var d := b - a
	var ax := d.cross(Vector3.UP)
	if ax.length_squared() < 1e-8: ax = d.cross(Vector3.RIGHT)
	ax = ax.normalized()
	var ay := d.cross(ax).normalized()
	var ra_ := [a + ax * ra, a + (-ax * 0.5 + ay * 0.866) * ra, a + (-ax * 0.5 - ay * 0.866) * ra]
	var rb_ := [b + ax * rb, b + (-ax * 0.5 + ay * 0.866) * rb, b + (-ax * 0.5 - ay * 0.866) * rb]
	for i in 3:
		var j := (i + 1) % 3
		fquad([ra_[i], ra_[j], rb_[j], rb_[i]], col, kind)

func bone(a: Vector3, b: Vector3, ra: float, rb: float, col: Color, kind: float) -> void:
	prism(a, b, ra, rb, col, kind)

func wheel(c: Vector3, r: float, axle: Vector3, col: Color, slices := 8) -> void:
	## A disc in the plane normal to the axle. Eight slices: a tyre reads, and it stays cheap.
	var n := axle.normalized()
	var u := n.cross(Vector3.UP)
	if u.length_squared() < 1e-6: u = n.cross(Vector3.FORWARD)
	u = u.normalized()
	var v := n.cross(u).normalized()
	var hub := vert(c, Color(0.55, 0.55, 0.52, 0.4), 2.0, Vector4.ZERO, n)
	var rim: Array = []
	for i in slices:
		var a := float(i) / float(slices) * TAU
		rim.append(vert(c + (u * cos(a) + v * sin(a)) * r, col, 5.0, Vector4.ZERO, n))
	for i in slices:
		tri(hub, rim[i], rim[(i + 1) % slices])

func loft(rings: Array, cols: Array, kind: float) -> void:
	var ids: Array = []
	for ring in rings:
		var row: Array = []
		for j in ring.size():
			var col: Color = cols[j] if cols.size() == ring.size() else cols[0]
			row.append(vert(ring[j], col, kind))
		ids.append(row)
	for i in ids.size() - 1:
		var n: int = ids[i].size()
		for j in n:
			var j2: int = (j + 1) % n
			squad(ids[i][j], ids[i][j2], ids[i + 1][j2], ids[i + 1][j])

func finish() -> Dictionary:
	for s in 2:
		for i in P[s].size():
			if LK[s][i] == 0:
				var acc: Vector3 = ACC[s][i]
				N[s][i] = acc.normalized() if acc.length_squared() > 1e-12 else Vector3.UP
	var d := {}
	var name := ["solid", "soft"]
	var tris := 0
	for s in 2:
		var k: String = name[s]
		d[k + "_p"] = P[s]; d[k + "_n"] = N[s]; d[k + "_c"] = C[s]; d[k + "_uv"] = UV[s]
		d[k + "_w"] = W[s]; d[k + "_h"] = H[s]; d[k + "_a"] = A[s]; d[k + "_i"] = IX[s]
		tris += IX[s].size() / 3
	d["tris"] = tris
	return d

func build(kind: String) -> Dictionary:
	_reset()
	match kind:
		"gull": _gull()
		"pelican": _pelican()
		"frigate": _frigate()
		"pigeon": _pigeon()
		"dolphin": _dolphin()
		"speedboat": _speedboat()
		"sail": _sail()
		"yacht": _yacht()
		"taxi": _taxi()
		"ski": _ski()
		"cruise": _cruise()
		"plane": _plane()
		"banner": _banner()
		"heli": _heli()
		"kite": _kite()
		"scooter": _scooter()
		"bike": _bike()
		"jogger": _jogger()
		"police": _police()
		"performer": _performer()
		"flamingo": _flamingo()
		"umbrella": _umbrella()
		"bolt": _bolt()
		"leaf": _leaf()
		"paper": _paper()
		"steam": _steam()
		"moth": _moth()
		_: push_error("life mesh " + kind)
	return finish()

func _gull() -> void:
	## Laughing gull, winter: white head, grey mantle, black tips, about 1.12 m across.
	var white := Color(0.90, 0.89, 0.85, 0.55)
	var grey := Color(0.52, 0.55, 0.58, 0.62)
	var belly := Color(0.86, 0.86, 0.84, 0.6)
	var rings := [
		[Vector3(0, 0.045, -0.16), Vector3(0.035, 0.02, -0.16), Vector3(0, -0.01, -0.16), Vector3(-0.035, 0.02, -0.16)],
		[Vector3(0, 0.062, -0.10), Vector3(0.048, 0.022, -0.10), Vector3(0, -0.022, -0.10), Vector3(-0.048, 0.022, -0.10)],
		[Vector3(0, 0.07, -0.04), Vector3(0.055, 0.02, -0.04), Vector3(0, -0.03, -0.04), Vector3(-0.055, 0.02, -0.04)],
		[Vector3(0, 0.055, 0.08), Vector3(0.04, 0.015, 0.08), Vector3(0, -0.025, 0.08), Vector3(-0.04, 0.015, 0.08)],
		[Vector3(0, 0.03, 0.18), Vector3(0.018, 0.01, 0.18), Vector3(0, -0.01, 0.18), Vector3(-0.018, 0.01, 0.18)]]
	loft(rings, [grey, white, belly, white], 0.0)
	_head(Vector3(0, 0.045, -0.2), 0.028, 0.026, 0.032, white, Color(0.35, 0.36, 0.38, 0.5))
	fquad([Vector3(0, 0.04, -0.23), Vector3(0.012, 0.03, -0.23), Vector3(0.004, 0.02, -0.34), Vector3(-0.004, 0.02, -0.34)], Color(0.62, 0.28, 0.22, 0.45), 0.0)
	fquad([Vector3(0, 0.02, 0.18), Vector3(0.08, 0.01, 0.30), Vector3(0, 0.0, 0.26)], white, 0.0)
	fquad([Vector3(0, 0.02, 0.18), Vector3(0, 0.0, 0.26), Vector3(-0.08, 0.01, 0.30)], white, 0.0)
	var st := [[0.02, 0.04, -0.02, 0.10], [0.16, 0.07, -0.10, 0.12], [0.34, 0.08, -0.07, 0.08], [0.44, 0.065, -0.03, 0.06], [0.52, 0.045, 0.0, 0.045], [0.58, 0.03, 0.03, 0.05]]
	wing(1.0, st, grey, Color(0.08, 0.08, 0.09, 0.7), 1.0)
	wing(-1.0, st, grey, Color(0.08, 0.08, 0.09, 0.7), 1.0)

func _pelican() -> void:
	## Brown pelican. The bill and the pouch are the silhouette; wings about 2.1 m.
	var body := Color(0.40, 0.36, 0.30, 0.7)
	var pale := Color(0.78, 0.74, 0.64, 0.62)
	var belly := Color(0.55, 0.48, 0.38, 0.68)
	var rings := [
		[Vector3(0, 0.08, -0.22), Vector3(0.07, 0.04, -0.22), Vector3(0, -0.02, -0.22), Vector3(-0.07, 0.04, -0.22)],
		[Vector3(0, 0.12, -0.10), Vector3(0.09, 0.05, -0.10), Vector3(0, -0.045, -0.10), Vector3(-0.09, 0.05, -0.10)],
		[Vector3(0, 0.14, 0.0), Vector3(0.11, 0.05, 0.0), Vector3(0, -0.06, 0.0), Vector3(-0.11, 0.05, 0.0)],
		[Vector3(0, 0.10, 0.22), Vector3(0.08, 0.03, 0.22), Vector3(0, -0.04, 0.22), Vector3(-0.08, 0.03, 0.22)],
		[Vector3(0, 0.04, 0.38), Vector3(0.03, 0.02, 0.38), Vector3(0, -0.01, 0.38), Vector3(-0.03, 0.02, 0.38)]]
	loft(rings, [body, pale, belly, pale], 0.0)
	_head(Vector3(0, 0.09, -0.30), 0.04, 0.035, 0.045, pale, Color(0.25, 0.24, 0.22, 0.5))
	var bill := Color(0.72, 0.62, 0.40, 0.48)
	var pouch := Color(0.72, 0.42, 0.30, 0.55)
	fquad([Vector3(0, 0.10, -0.34), Vector3(0.02, 0.08, -0.34), Vector3(0.012, 0.04, -0.62), Vector3(0, 0.045, -0.66)], bill, 0.0)
	fquad([Vector3(0, 0.10, -0.34), Vector3(0, 0.045, -0.66), Vector3(-0.012, 0.04, -0.62), Vector3(-0.02, 0.08, -0.34)], bill, 0.0)
	fquad([Vector3(0.02, 0.06, -0.36), Vector3(-0.02, 0.06, -0.36), Vector3(-0.015, -0.02, -0.48), Vector3(0.015, -0.02, -0.48)], pouch, 0.0)
	fquad([Vector3(0.015, -0.02, -0.48), Vector3(-0.015, -0.02, -0.48), Vector3(0, 0.03, -0.60)], pouch, 0.0)
	fquad([Vector3(0, 0.03, 0.36), Vector3(0.06, 0.02, 0.48), Vector3(0, 0.0, 0.42)], pale, 0.0)
	var st := [[0.05, 0.08, -0.04, 0.18], [0.28, 0.11, -0.14, 0.20], [0.48, 0.10, -0.10, 0.15], [0.70, 0.06, -0.04, 0.09], [0.90, 0.03, 0.0, 0.06], [1.06, 0.01, 0.03, 0.055]]
	wing(1.0, st, body, Color(0.12, 0.11, 0.10, 0.75), 2.0)
	wing(-1.0, st, body, Color(0.12, 0.11, 0.10, 0.75), 2.0)

func _frigate() -> void:
	## Magnificent frigatebird: a kinked wing and a deep fork, black, about 2.3 m across.
	var blk := Color(0.07, 0.07, 0.08, 0.72)
	var rings := [
		[Vector3(0, 0.04, -0.10), Vector3(0.03, 0.02, -0.10), Vector3(0, -0.01, -0.10), Vector3(-0.03, 0.02, -0.10)],
		[Vector3(0, 0.055, 0.02), Vector3(0.04, 0.02, 0.02), Vector3(0, -0.02, 0.02), Vector3(-0.04, 0.02, 0.02)],
		[Vector3(0, 0.03, 0.14), Vector3(0.02, 0.01, 0.14), Vector3(0, -0.01, 0.14), Vector3(-0.02, 0.01, 0.14)]]
	loft(rings, [blk], 0.0)
	_head(Vector3(0, 0.045, -0.14), 0.022, 0.02, 0.026, blk, blk)
	fquad([Vector3(0, 0.05, -0.16), Vector3(0.008, 0.04, -0.16), Vector3(0, 0.02, -0.26)], Color(0.2, 0.08, 0.08, 0.5), 0.0)
	fquad([Vector3(0, 0.02, 0.12), Vector3(0.04, 0.0, 0.34), Vector3(0, 0.01, 0.16)], blk, 0.0)
	fquad([Vector3(0, 0.02, 0.12), Vector3(0, 0.01, 0.16), Vector3(-0.04, 0.0, 0.34)], blk, 0.0)
	var st := [[0.02, 0.03, -0.01, 0.05], [0.22, 0.07, -0.04, 0.04], [0.42, 0.13, -0.02, 0.035], [0.68, 0.05, 0.02, 0.05], [0.92, -0.01, 0.06, 0.08], [1.14, -0.07, 0.10, 0.12]]
	wing(1.0, st, blk, blk, 3.0)
	wing(-1.0, st, blk, blk, 3.0)

func _pigeon() -> void:
	var grey := Color(0.46, 0.47, 0.49, 0.65)
	var dark := Color(0.28, 0.29, 0.31, 0.7)
	var neck := Color(0.38, 0.42, 0.40, 0.45)
	var rings := [
		[Vector3(0, 0.04, -0.06), Vector3(0.035, 0.02, -0.06), Vector3(0, -0.01, -0.06), Vector3(-0.035, 0.02, -0.06)],
		[Vector3(0, 0.06, 0.02), Vector3(0.05, 0.025, 0.02), Vector3(0, -0.02, 0.02), Vector3(-0.05, 0.025, 0.02)],
		[Vector3(0, 0.035, 0.09), Vector3(0.03, 0.015, 0.09), Vector3(0, -0.01, 0.09), Vector3(-0.03, 0.015, 0.09)]]
	loft(rings, [neck, grey, Color(0.7, 0.7, 0.68, 0.6), grey], 0.0)
	_head(Vector3(0, 0.05, -0.09), 0.02, 0.018, 0.022, dark, dark)
	fquad([Vector3(0, 0.045, -0.11), Vector3(0.006, 0.04, -0.11), Vector3(0, 0.035, -0.15)], Color(0.55, 0.42, 0.28, 0.5), 0.0)
	fquad([Vector3(-0.04, 0.02, 0.08), Vector3(0.04, 0.02, 0.08), Vector3(0.05, 0.01, 0.15), Vector3(-0.05, 0.01, 0.15)], grey, 0.0)
	var st := [[0.02, 0.035, -0.01, 0.06], [0.12, 0.04, -0.03, 0.07], [0.24, 0.03, 0.0, 0.05], [0.32, 0.02, 0.02, 0.04]]
	var bar := Color(0.12, 0.12, 0.13, 0.75)
	wing(1.0, st, grey, bar, 4.0)
	wing(-1.0, st, grey, bar, 4.0)

func _dolphin() -> void:
	## Bottlenose, 2.5 m. Horizontal flukes, not a shark's tail. Roughness is lowest on the back.
	var back := Color(0.14, 0.22, 0.28, 0.06)
	var side := Color(0.40, 0.50, 0.55, 0.16)
	var belly := Color(0.78, 0.80, 0.78, 0.26)
	var rings := []
	var zs := [-1.05, -0.25, 0.55, 1.15]
	var hs := [0.08, 0.22, 0.15, 0.05]
	var ws := [0.05, 0.17, 0.12, 0.04]
	var ys := [0.02, 0.03, -0.01, 0.02]
	for i in zs.size():
		var z: float = zs[i]; var y: float = ys[i]; var h: float = hs[i]; var w: float = ws[i]
		rings.append([Vector3(0, y + h, z), Vector3(w, y + h * 0.15, z), Vector3(w * 0.55, y - h * 0.55, z), Vector3(0, y - h * 0.9, z), Vector3(-w * 0.55, y - h * 0.55, z), Vector3(-w, y + h * 0.15, z)])
	loft(rings, [back, side, side.lerp(belly, 0.5), belly, side.lerp(belly, 0.5), side], 1.0)
	var nose := vert(Vector3(0, 0.04, -1.32), side, 1.0)
	var ring0: Array = rings[0]
	var base: Array = []
	for p in ring0:
		base.append(vert(p, side, 1.0))
	for j in base.size():
		tri(nose, base[j], base[(j + 1) % base.size()])
	var fl := Color(0.20, 0.28, 0.32, 0.1)
	fquad([Vector3(0, 0.02, 1.12), Vector3(0.42, -0.02, 1.28), Vector3(0.08, 0.0, 1.18), Vector3(0, 0.01, 1.12)], fl, 1.0)
	fquad([Vector3(0, 0.02, 1.12), Vector3(0, 0.01, 1.12), Vector3(-0.08, 0.0, 1.18), Vector3(-0.42, -0.02, 1.28)], fl, 1.0)
	fquad([Vector3(0, 0.2, -0.05), Vector3(0.015, 0.22, 0.08), Vector3(0, 0.08, 0.16), Vector3(-0.015, 0.22, 0.08)], back, 1.0)
	fquad([Vector3(0.02, -0.02, -0.25), Vector3(0.22, -0.08, -0.05), Vector3(0.16, -0.02, -0.28)], side, 1.0)
	fquad([Vector3(-0.02, -0.02, -0.25), Vector3(-0.16, -0.02, -0.28), Vector3(-0.22, -0.08, -0.05)], side, 1.0)

func _speedboat() -> void:
	## Centre-console, about 7 m, on plane: flared bow, twin outboards, a T-top. Wake is soft.
	var gel := Color(0.90, 0.89, 0.84, 0.32)
	var boot := Color(0.28, 0.10, 0.08, 0.7)
	var deck := Color(0.40, 0.38, 0.34, 0.82)
	var sheer := Color(0.82, 0.81, 0.76, 0.38)
	var zs := [-2.7, -1.1, 0.9, 2.6, 3.45]
	var hb := [0.42, 0.95, 1.15, 1.02, 0.92]
	var keel := [0.35, -0.22, -0.28, -0.16, -0.02]
	var chine := [0.42, 0.02, -0.04, 0.02, 0.1]
	var shy := [0.62, 0.78, 0.74, 0.66, 0.58]
	var rings := []
	for i in zs.size():
		var z: float = zs[i]
		rings.append([Vector3(0, keel[i], z), Vector3(hb[i], chine[i], z), Vector3(hb[i] * 0.98, shy[i], z), Vector3(-hb[i] * 0.98, shy[i], z), Vector3(-hb[i], chine[i], z)])
	loft(rings, [boot, boot.lerp(gel, 0.4), sheer, sheer, boot.lerp(gel, 0.4)], 2.0)
	var bow := vert(Vector3(0, 0.7, -3.55), gel, 2.0)
	var b0: Array = []
	for p in rings[0]:
		b0.append(vert(p, gel, 2.0))
	for j in b0.size():
		tri(bow, b0[(j + 1) % b0.size()], b0[j])
	for i in rings.size() - 1:
		squad(vert(rings[i][2], deck, 2.0), vert(rings[i + 1][2], deck, 2.0), vert(rings[i + 1][3], deck, 2.0), vert(rings[i][3], deck, 2.0))
	fquad(rings[rings.size() - 1], gel, 2.0)
	var con := Color(0.86, 0.85, 0.80, 0.4)
	box(Vector3(0, 1.15, 0.15), Vector3(0.72, 0.85, 1.15), con, 2.0)
	fquad([Vector3(-0.34, 0.85, -0.4), Vector3(0.34, 0.85, -0.4), Vector3(0.30, 1.55, -0.05), Vector3(-0.30, 1.55, -0.05)], Color(0.12, 0.18, 0.20, 0.05), 3.0)
	var cloth := Color(0.20, 0.38, 0.40, 0.72)
	## Flat posts, not prisms: a tube would spend the whole chase budget on four poles.
	var post := Color(0.75, 0.75, 0.72, 0.45)
	fquad([Vector3(-0.40, 0.9, -0.16), Vector3(-0.30, 0.9, -0.24), Vector3(-0.36, 2.28, -0.18), Vector3(-0.46, 2.28, -0.10)], post, 2.0)
	fquad([Vector3(0.30, 0.9, -0.24), Vector3(0.40, 0.9, -0.16), Vector3(0.46, 2.28, -0.10), Vector3(0.36, 2.28, -0.18)], post, 2.0)
	fquad([Vector3(-0.40, 0.9, 0.66), Vector3(-0.30, 0.9, 0.74), Vector3(-0.36, 2.28, 0.58), Vector3(-0.46, 2.28, 0.50)], post, 2.0)
	fquad([Vector3(0.30, 0.9, 0.74), Vector3(0.40, 0.9, 0.66), Vector3(0.46, 2.28, 0.50), Vector3(0.36, 2.28, 0.58)], post, 2.0)
	fquad([Vector3(-0.55, 2.26, -0.35), Vector3(0.55, 2.26, -0.35), Vector3(0.5, 2.32, 0.7), Vector3(-0.5, 2.32, 0.7)], cloth, 4.0)
	fquad([Vector3(-0.55, 2.22, -0.35), Vector3(-0.5, 2.22, 0.7), Vector3(0.5, 2.22, 0.7), Vector3(0.55, 2.22, -0.35)], cloth.darkened(0.15), 4.0)
	_outboard(0.34); _outboard(-0.34)
	prism(Vector3(0, 2.3, -0.1), Vector3(0, 3.55, -0.05), 0.008, 0.006, Color(0.7, 0.7, 0.68, 0.4), 2.0)
	cur = 1
	var foam := Color(0.95, 0.96, 0.97, 0.55)
	var mist := Color(0.92, 0.94, 0.96, 0.22)
	fquad([Vector3(0.3, 0.35, 3.3), Vector3(1.3, 0.15, 6.4), Vector3(0.15, 0.1, 6.6), Vector3(0.05, 0.4, 3.4)], foam, 8.0)
	fquad([Vector3(-0.3, 0.35, 3.3), Vector3(-0.05, 0.4, 3.4), Vector3(-0.15, 0.1, 6.6), Vector3(-1.3, 0.15, 6.4)], foam, 8.0)
	fquad([Vector3(-0.2, 0.6, 3.5), Vector3(0.2, 0.6, 3.5), Vector3(0.08, 3.7, 4.3), Vector3(-0.08, 3.7, 4.3)], mist, 8.0)
	fquad([Vector3(-0.15, 1.2, 3.8), Vector3(0.15, 1.2, 3.8), Vector3(0.05, 3.9, 5.0), Vector3(-0.05, 3.9, 5.0)], Color(0.96, 0.97, 0.98, 0.35), 8.0)

func _outboard(x: float) -> void:
	var dark := Color(0.12, 0.12, 0.13, 0.4)
	var low := Color(0.08, 0.08, 0.09, 0.55)
	prism(Vector3(x, 0.15, 3.35), Vector3(x, 0.85, 3.45), 0.11, 0.13, dark, 2.0)
	prism(Vector3(x, 0.15, 3.4), Vector3(x, -0.35, 3.55), 0.06, 0.04, low, 2.0)
	fquad([Vector3(x - 0.08, -0.32, 3.4), Vector3(x + 0.08, -0.32, 3.4), Vector3(x + 0.08, -0.32, 3.7), Vector3(x - 0.08, -0.32, 3.7)], Color(0.2, 0.2, 0.18, 0.35), 2.0)

func _sail() -> void:
	var hull := Color(0.82, 0.78, 0.70, 0.45)
	var boot := Color(0.18, 0.16, 0.14, 0.7)
	var deck := Color(0.55, 0.40, 0.28, 0.75)
	var zs := [-3.2, -1.4, 0.8, 2.6]
	var rings := []
	for i in zs.size():
		var z: float = zs[i]
		var w: float = [0.25, 0.85, 1.05, 0.7][i]
		var k: float = [0.4, -0.15, -0.2, 0.05][i]
		var s: float = [0.55, 0.7, 0.62, 0.5][i]
		rings.append([Vector3(0, k, z), Vector3(w, k + 0.15, z), Vector3(w, s, z), Vector3(-w, s, z), Vector3(-w, k + 0.15, z)])
	loft(rings, [boot, hull, hull, hull, hull], 2.0)
	var bow := vert(Vector3(0, 0.7, -4.3), hull, 2.0)
	var b0: Array = []
	for p in rings[0]: b0.append(vert(p, hull, 2.0))
	for j in b0.size(): tri(bow, b0[(j + 1) % b0.size()], b0[j])
	box(Vector3(0, 1.05, 0.4), Vector3(1.1, 0.7, 1.6), Color(0.86, 0.84, 0.78, 0.5), 2.0)
	fquad([Vector3(-0.4, 1.15, -0.3), Vector3(0.4, 1.15, -0.3), Vector3(0.35, 1.45, 0.2), Vector3(-0.35, 1.45, 0.2)], Color(0.1, 0.14, 0.16, 0.06), 3.0)
	prism(Vector3(0, 0.7, -0.4), Vector3(0, 11.2, -0.35), 0.04, 0.02, Color(0.82, 0.82, 0.8, 0.5), 2.0)
	var sail := Color(0.90, 0.88, 0.80, 0.62)
	var shade := Color(0.72, 0.70, 0.62, 0.7)
	fquad([Vector3(0, 10.6, -0.35), Vector3(0, 1.3, -0.3), Vector3(0.15, 1.35, 2.4), Vector3(0.35, 6.5, 0.4)], sail, 4.0)
	fquad([Vector3(0, 10.6, -0.35), Vector3(0.35, 6.5, 0.4), Vector3(0.15, 1.35, 2.4), Vector3(0, 1.3, -0.3)], shade, 4.0)
	fquad([Vector3(0, 9.4, -0.4), Vector3(0, 1.5, -0.5), Vector3(-1.6, 1.2, -2.6)], sail, 4.0)
	prism(Vector3(0, 1.4, -0.2), Vector3(2.3, 1.45, 2.5), 0.02, 0.015, Color(0.45, 0.32, 0.18, 0.7), 2.0)

func _yacht() -> void:
	var white := Color(0.92, 0.91, 0.88, 0.28)
	var boot := Color(0.10, 0.12, 0.14, 0.65)
	var win := Color(0.10, 0.14, 0.18, 0.08)
	var zs := [-6.5, -3.0, 1.5, 5.5]
	var rings := []
	for i in zs.size():
		var z: float = zs[i]
		var w: float = [0.6, 1.7, 2.05, 1.7][i]
		var k: float = [0.4, -0.55, -0.7, -0.2][i]
		var s: float = [0.9, 1.35, 1.25, 1.05][i]
		rings.append([Vector3(0, k, z), Vector3(w, k + 0.25, z), Vector3(w, s, z), Vector3(-w, s, z), Vector3(-w, k + 0.25, z)])
	loft(rings, [boot, white, white, white, white], 2.0)
	var bow := vert(Vector3(0, 1.3, -8.4), white, 2.0)
	var b0: Array = []
	for p in rings[0]: b0.append(vert(p, white, 2.0))
	for j in b0.size(): tri(bow, b0[(j + 1) % b0.size()], b0[j])
	box(Vector3(0, 2.15, 0.2), Vector3(3.2, 1.5, 7.5), white, 2.0)
	fquad([Vector3(-1.5, 2.3, -3.2), Vector3(1.5, 2.3, -3.2), Vector3(1.45, 2.85, 2.8), Vector3(-1.45, 2.85, 2.8)], win, 3.0)
	box(Vector3(0, 3.35, -0.6), Vector3(2.4, 0.9, 3.2), white, 2.0)
	fquad([Vector3(-1.0, 3.5, -2.0), Vector3(1.0, 3.5, -2.0), Vector3(0.9, 3.85, -0.2), Vector3(-0.9, 3.85, -0.2)], win, 3.0)
	box(Vector3(0, 4.15, -0.8), Vector3(2.6, 0.12, 3.6), Color(0.75, 0.75, 0.72, 0.5), 2.0)
	prism(Vector3(0, 4.2, -0.4), Vector3(0, 5.6, -0.4), 0.03, 0.02, Color(0.7, 0.7, 0.68, 0.45), 2.0)

func _taxi() -> void:
	var white := Color(0.88, 0.88, 0.84, 0.35)
	var band := Color(0.15, 0.38, 0.42, 0.4)
	var win := Color(0.12, 0.16, 0.18, 0.07)
	var zs := [-4.2, -1.5, 1.8, 4.0]
	var rings := []
	for i in zs.size():
		var z: float = zs[i]
		var w: float = [0.5, 1.35, 1.5, 1.25][i]
		var k: float = [0.35, -0.25, -0.3, 0.05][i]
		var s: float = [0.7, 0.95, 0.9, 0.75][i]
		rings.append([Vector3(0, k, z), Vector3(w, (k + s) * 0.5, z), Vector3(w, s, z), Vector3(-w, s, z), Vector3(-w, (k + s) * 0.5, z)])
	loft(rings, [Color(0.2, 0.12, 0.1, 0.7), band, white, white, band], 2.0)
	var bow := vert(Vector3(0, 0.85, -5.3), white, 2.0)
	var b0: Array = []
	for p in rings[0]: b0.append(vert(p, white, 2.0))
	for j in b0.size(): tri(bow, b0[(j + 1) % b0.size()], b0[j])
	box(Vector3(0, 1.85, 0.2), Vector3(2.5, 1.35, 5.2), white, 2.0)
	fquad([Vector3(-1.2, 1.7, -2.2), Vector3(1.2, 1.7, -2.2), Vector3(1.15, 2.35, 2.2), Vector3(-1.15, 2.35, 2.2)], win, 3.0)
	fquad([Vector3(-1.35, 2.55, -2.0), Vector3(1.35, 2.55, -2.0), Vector3(1.3, 2.62, 2.4), Vector3(-1.3, 2.62, 2.4)], Color(0.45, 0.48, 0.46, 0.6), 4.0)
	## The cabin roof sits under the causeway sightline. A short whip is what the chase camera can clear.
	prism(Vector3(0, 2.62, -0.3), Vector3(0, 4.15, -0.22), 0.02, 0.012, Color(0.72, 0.72, 0.7, 0.45), 2.0)

func _ski() -> void:
	var body := Color(0.18, 0.45, 0.52, 0.32)
	var dark := Color(0.08, 0.1, 0.12, 0.55)
	var rings := [
		[Vector3(0, 0.18, -1.15), Vector3(0.12, 0.16, -1.15), Vector3(0, 0.05, -1.15), Vector3(-0.12, 0.16, -1.15)],
		[Vector3(0, 0.32, -0.2), Vector3(0.32, 0.22, -0.2), Vector3(0, 0.02, -0.2), Vector3(-0.32, 0.22, -0.2)],
		[Vector3(0, 0.28, 0.7), Vector3(0.22, 0.18, 0.7), Vector3(0, 0.06, 0.7), Vector3(-0.22, 0.18, 0.7)]]
	loft(rings, [body, body, dark, body], 2.0)
	var nose := vert(Vector3(0, 0.28, -1.45), body, 2.0)
	var b0: Array = []
	for p in rings[0]: b0.append(vert(p, body, 2.0))
	for j in b0.size(): tri(nose, b0[(j + 1) % b0.size()], b0[j])
	prism(Vector3(0, 0.55, -0.15), Vector3(0, 0.85, -0.45), 0.02, 0.015, dark, 2.0)
	fquad([Vector3(-0.22, 0.84, -0.5), Vector3(0.22, 0.84, -0.5), Vector3(0.18, 0.86, -0.15), Vector3(-0.18, 0.86, -0.15)], dark, 2.0)
	_rider(Vector3(0, 0.42, 0.05), "ski")
	cur = 1
	fquad([Vector3(-0.05, 0.3, 0.6), Vector3(0.05, 0.3, 0.6), Vector3(0.04, 3.65, 1.6), Vector3(-0.04, 3.65, 1.6)], Color(0.95, 0.96, 0.97, 0.4), 8.0)
	fquad([Vector3(-0.2, 0.15, 0.5), Vector3(0.2, 0.15, 0.5), Vector3(0.55, 0.08, 2.4), Vector3(-0.55, 0.08, 2.4)], Color(0.94, 0.95, 0.96, 0.28), 8.0)

func _cruise() -> void:
	## About 240 m. A raked bow and stepped decks, so the distance silhouette is a ship and not a slab.
	var hull := Color(0.16, 0.18, 0.22, 0.55)
	var white := Color(0.90, 0.89, 0.86, 0.4)
	var boot := Color(0.28, 0.08, 0.07, 0.7)
	var win := Color(0.95, 0.85, 0.55, 0.3)
	var zs := [-90.0, -40.0, 20.0, 90.0, 115.0]
	var rings := []
	for i in zs.size():
		var z: float = zs[i]
		var w: float = [4.0, 16.0, 18.0, 16.0, 14.0][i]
		var k: float = [6.0, -2.0, -4.0, -1.0, 2.0][i]
		var s: float = [12.0, 16.0, 16.5, 15.0, 13.0][i]
		rings.append([Vector3(0, k, z), Vector3(w, (k + s) * 0.35, z), Vector3(w, s, z), Vector3(-w, s, z), Vector3(-w, (k + s) * 0.35, z)])
	loft(rings, [boot, hull, white, white, hull], 2.0)
	var bow := vert(Vector3(0, 14.0, -120.0), white, 2.0)
	var b0: Array = []
	for p in rings[0]: b0.append(vert(p, white, 2.0))
	for j in b0.size(): tri(bow, b0[(j + 1) % b0.size()], b0[j])
	box(Vector3(0, 24.0, 10.0), Vector3(28.0, 10.0, 130.0), white, 2.0)
	box(Vector3(0, 32.0, 5.0), Vector3(22.0, 8.0, 90.0), white, 2.0)
	box(Vector3(0, 39.0, -5.0), Vector3(16.0, 6.0, 40.0), white, 2.0)
	fquad([Vector3(-13.5, 20.5, -50.0), Vector3(13.5, 20.5, -50.0), Vector3(13.0, 27.5, 70.0), Vector3(-13.0, 27.5, 70.0)], win, 7.0)
	fquad([Vector3(-10.5, 29.5, -35.0), Vector3(10.5, 29.5, -35.0), Vector3(10.0, 35.0, 45.0), Vector3(-10.0, 35.0, 45.0)], win, 7.0)
	prism(Vector3(6.0, 42.0, 25.0), Vector3(6.0, 56.0, 28.0), 3.2, 2.4, Color(0.72, 0.22, 0.16, 0.5), 2.0)
	fquad([Vector3(3.2, 54.0, 26.0), Vector3(8.8, 54.0, 26.0), Vector3(8.2, 52.0, 36.0), Vector3(3.6, 52.0, 36.0)], Color(0.15, 0.15, 0.16, 0.8), 2.0)

func _plane() -> void:
	## Narrow-body on approach: gear down, nose up is applied by the row, lights at the wing roots.
	var white := Color(0.90, 0.90, 0.88, 0.35)
	var belly := Color(0.75, 0.76, 0.78, 0.4)
	var metal := Color(0.62, 0.64, 0.66, 0.32)
	var rings := []
	var zs := [-16.0, -5.0, 8.0, 16.5]
	var rs := [0.9, 2.05, 1.95, 0.75]
	for i in zs.size():
		var z: float = zs[i]; var r: float = rs[i]
		rings.append([Vector3(0, r, z), Vector3(r, 0.15 * r, z), Vector3(0, -r * 0.9, z), Vector3(-r, 0.15 * r, z)])
	loft(rings, [white, white, belly, white], 2.0)
	var nose := vert(Vector3(0, 0.1, -19.5), white, 2.0)
	var b0: Array = []
	for p in rings[0]: b0.append(vert(p, white, 2.0))
	for j in b0.size(): tri(nose, b0[(j + 1) % b0.size()], b0[j])
	fquad([Vector3(-0.7, 0.55, -17.5), Vector3(0.7, 0.55, -17.5), Vector3(0.55, 1.15, -15.2), Vector3(-0.55, 1.15, -15.2)], Color(0.08, 0.1, 0.12, 0.05), 3.0)
	var st := [[1.6, 0.15, -1.2, 2.4], [6.0, 0.35, -3.4, 1.2], [12.0, 0.55, -2.2, 0.4], [17.2, 0.85, -0.4, 0.5]]
	wing(1.0, st, metal, metal, 0.0, 2.0)
	wing(-1.0, st, metal, metal, 0.0, 2.0)
	fquad([Vector3(0, 1.7, 15.5), Vector3(0, 6.4, 14.2), Vector3(0, 1.9, 12.8)], metal, 2.0)
	fquad([Vector3(0, 1.6, 16.2), Vector3(5.2, 1.7, 15.0), Vector3(0, 1.55, 14.6)], metal, 2.0)
	fquad([Vector3(0, 1.6, 16.2), Vector3(0, 1.55, 14.6), Vector3(-5.2, 1.7, 15.0)], metal, 2.0)
	_engine(6.2); _engine(-6.2)
	var gear := Color(0.18, 0.18, 0.18, 0.7)
	fquad([Vector3(-0.05, -1.4, -16.2), Vector3(0.05, -1.4, -16.2), Vector3(0.06, -3.05, -15.6), Vector3(-0.06, -3.05, -15.6)], gear, 5.0)
	fquad([Vector3(2.3, -1.5, 0.9), Vector3(2.5, -1.5, 0.9), Vector3(2.55, -3.25, 1.25), Vector3(2.25, -3.25, 1.25)], gear, 5.0)
	fquad([Vector3(-2.5, -1.5, 0.9), Vector3(-2.3, -1.5, 0.9), Vector3(-2.25, -3.25, 1.25), Vector3(-2.55, -3.25, 1.25)], gear, 5.0)
	fquad([Vector3(-0.16, -3.05, -15.75), Vector3(0.16, -3.05, -15.75), Vector3(0.14, -3.2, -15.4)], gear, 5.0)
	fquad([Vector3(2.15, -3.2, 1.05), Vector3(2.65, -3.2, 1.05), Vector3(2.6, -3.35, 1.4)], gear, 5.0)
	fquad([Vector3(-2.65, -3.2, 1.05), Vector3(-2.15, -3.2, 1.05), Vector3(-2.2, -3.35, 1.4)], gear, 5.0)
	var lamp := Color(1.0, 0.97, 0.9, 0.2)
	fquad([Vector3(-0.15, -0.2, -19.2), Vector3(0.15, -0.2, -19.2), Vector3(0.12, 0.05, -19.3), Vector3(-0.12, 0.05, -19.3)], lamp, 6.0)
	fquad([Vector3(2.2, -0.3, -1.5), Vector3(3.0, -0.3, -1.5), Vector3(2.9, 0.05, -1.7), Vector3(2.3, 0.05, -1.7)], lamp, 6.0)
	fquad([Vector3(-3.0, -0.3, -1.5), Vector3(-2.2, -0.3, -1.5), Vector3(-2.3, 0.05, -1.7), Vector3(-2.9, 0.05, -1.7)], lamp, 6.0)
	fquad([Vector3(-0.15, 2.2, 17.6), Vector3(0.15, 2.2, 17.6), Vector3(0.1, 2.5, 17.8)], Color(0.95, 0.95, 0.9, 0.2), 6.0)

func _engine(x: float) -> void:
	var nac := Color(0.55, 0.56, 0.58, 0.3)
	var mouth := Color(0.08, 0.08, 0.09, 0.5)
	prism(Vector3(x, -0.55, -1.6), Vector3(x, -0.45, 1.8), 0.55, 0.48, nac, 2.0)
	fquad([Vector3(x - 0.4, -0.95, -1.7), Vector3(x + 0.4, -0.15, -1.7), Vector3(x + 0.35, -0.1, -1.5), Vector3(x - 0.35, -0.9, -1.5)], mouth, 2.0)

func _banner() -> void:
	var cream := Color(0.82, 0.78, 0.68, 0.45)
	var dark := Color(0.25, 0.27, 0.3, 0.4)
	prism(Vector3(0, 0.15, -1.6), Vector3(0, 0.2, 1.3), 0.18, 0.14, cream, 2.0)
	_head(Vector3(0, 0.22, -1.75), 0.12, 0.1, 0.16, cream, dark, 2.0)
	var st := [[0.15, 0.35, -0.15, 0.25], [1.6, 0.4, -0.05, 0.2], [3.6, 0.48, 0.1, 0.22]]
	wing(1.0, st, cream, cream, 0.0, 2.0)
	wing(-1.0, st, cream, cream, 0.0, 2.0)
	fquad([Vector3(0, 0.55, 1.15), Vector3(0, 1.35, 0.85), Vector3(0, 0.4, 0.7)], dark, 2.0)
	prism(Vector3(0, -0.15, -1.2), Vector3(0, -0.7, -1.1), 0.03, 0.04, dark, 5.0)
	prism(Vector3(0, -0.1, 0.4), Vector3(0, -0.65, 0.5), 0.03, 0.04, dark, 5.0)
	var cloth := Color(0.93, 0.9, 0.78, 0.7)
	var red := Color(0.55, 0.16, 0.14, 0.65)
	## Stripes, not letters: a banner reads as cloth, and there is no brand.
	for i in 4:
		var z0 := 1.6 + float(i) * 1.5
		var col := red if i % 2 == 0 else cloth
		fquad([Vector3(-1.3, 0.55, z0), Vector3(1.3, 0.55, z0), Vector3(1.3, -0.35, z0 + 1.45), Vector3(-1.3, -0.35, z0 + 1.45)], col, 4.0, Vector4(1, float(i) / 3.0, 0, 6.4), Vector3(0, 0, z0), Vector3(0, 0, 1))

func _heli() -> void:
	var white := Color(0.9, 0.9, 0.88, 0.35)
	var dark := Color(0.12, 0.14, 0.16, 0.4)
	var win := Color(0.15, 0.2, 0.24, 0.06)
	prism(Vector3(0, 0.4, -1.3), Vector3(0, 0.45, 0.8), 0.55, 0.42, white, 2.0)
	fquad([Vector3(-0.4, 0.55, -1.35), Vector3(0.4, 0.55, -1.35), Vector3(0.25, 0.95, -0.4), Vector3(-0.25, 0.95, -0.4)], win, 3.0)
	prism(Vector3(0, 0.4, 0.7), Vector3(0, 0.42, 4.3), 0.12, 0.06, white, 2.0)
	fquad([Vector3(0, 0.45, 4.1), Vector3(0, 1.15, 3.7), Vector3(0, 0.4, 3.5)], dark, 2.0)
	fquad([Vector3(-0.7, 0.15, 0.1), Vector3(0.7, 0.15, 0.1), Vector3(0.7, -0.35, 0.5), Vector3(-0.7, -0.35, 0.5)], dark, 5.0)
	prism(Vector3(-0.55, 0.15, -0.3), Vector3(-0.7, -0.35, 0.2), 0.02, 0.02, dark, 5.0)
	prism(Vector3(0.55, 0.15, -0.3), Vector3(0.7, -0.35, 0.2), 0.02, 0.02, dark, 5.0)
	var hub := Vector3(0, 1.15, -0.3)
	for i in 4:
		var a := float(i) * TAU / 4.0
		var dir := Vector3(cos(a), 0, sin(a))
		var side := Vector3(-sin(a), 0, cos(a))
		fquad([hub + side * 0.06, hub - side * 0.06, hub + dir * 5.1 - side * 0.04, hub + dir * 5.1 + side * 0.04], Color(0.25, 0.25, 0.26, 0.45), 2.0, Vector4(1, 1, 0, 5.0), hub, Vector3.UP)
	fquad([Vector3(-0.35, 0.42, 4.25), Vector3(0.35, 0.42, 4.25), Vector3(0.3, 0.42, 4.7), Vector3(-0.3, 0.42, 4.7)], dark, 2.0, Vector4(1, 1, 0, 5.0), Vector3(0, 0.42, 4.45), Vector3(1, 0, 0))

func _kite() -> void:
	var red := Color(0.62, 0.16, 0.14, 0.62)
	var cream := Color(0.9, 0.82, 0.55, 0.6)
	fquad([Vector3(0, 0.7, 0), Vector3(0.55, 0, 0), Vector3(0, -0.7, 0), Vector3(-0.55, 0, 0)], red, 4.0, Vector4(1, 0.5, 0, 6.0))
	fquad([Vector3(0, 0.15, 0.01), Vector3(0.12, -0.05, 0.01), Vector3(0, -0.2, 0.01)], cream, 4.0, Vector4(1, 0.2, 0, 6.0))
	for i in 3:
		var y0 := -0.7 - float(i) * 0.45
		fquad([Vector3(-0.06, y0, 0), Vector3(0.06, y0, 0), Vector3(0.03, y0 - 0.42, 0.02), Vector3(-0.03, y0 - 0.42, 0.02)], cream if i % 2 == 0 else red, 4.0, Vector4(1, float(i) / 3.0, 0, 6.0))

func _scooter() -> void:
	var body := Color(0.16, 0.32, 0.34, 0.4)
	var dark := Color(0.1, 0.1, 0.11, 0.55)
	box(Vector3(0, 0.22, 0.05), Vector3(0.16, 0.06, 0.85), body, 2.0)
	prism(Vector3(0, 0.24, -0.28), Vector3(0, 1.05, -0.38), 0.018, 0.016, dark, 2.0)
	fquad([Vector3(-0.18, 1.04, -0.42), Vector3(0.18, 1.04, -0.42), Vector3(0.16, 1.08, -0.28), Vector3(-0.16, 1.08, -0.28)], dark, 2.0)
	wheel(Vector3(0, 0.16, -0.42), 0.16, Vector3.RIGHT, Color(0.08, 0.08, 0.08, 0.9))
	wheel(Vector3(0, 0.16, 0.42), 0.16, Vector3.RIGHT, Color(0.08, 0.08, 0.08, 0.9))
	_rider(Vector3(0, 0.28, 0.02), "scooter")

func _bike() -> void:
	var frame := Color(0.45, 0.18, 0.14, 0.4)
	var dark := Color(0.1, 0.1, 0.11, 0.6)
	prism(Vector3(0, 0.55, -0.15), Vector3(0, 0.32, 0.45), 0.016, 0.016, frame, 2.0)
	prism(Vector3(0, 0.32, 0.45), Vector3(0, 0.78, 0.05), 0.016, 0.016, frame, 2.0)
	prism(Vector3(0, 0.78, 0.05), Vector3(0, 0.55, -0.15), 0.015, 0.015, frame, 2.0)
	prism(Vector3(0, 0.32, 0.45), Vector3(0, 0.32, -0.42), 0.014, 0.014, frame, 2.0)
	prism(Vector3(0, 0.55, -0.15), Vector3(0, 0.95, -0.32), 0.014, 0.012, dark, 2.0)
	fquad([Vector3(-0.16, 0.96, -0.38), Vector3(0.16, 0.96, -0.38), Vector3(0.14, 1.0, -0.22)], dark, 2.0)
	fquad([Vector3(-0.06, 0.8, 0.08), Vector3(0.06, 0.8, 0.08), Vector3(0.05, 0.84, 0.2), Vector3(-0.05, 0.84, 0.2)], dark, 2.0)
	wheel(Vector3(0, 0.34, -0.55), 0.34, Vector3.RIGHT, Color(0.07, 0.07, 0.07, 0.9))
	wheel(Vector3(0, 0.34, 0.5), 0.34, Vector3.RIGHT, Color(0.07, 0.07, 0.07, 0.9))
	_rider(Vector3(0, 0.78, 0.02), "bike")

func _jogger() -> void:
	_person_jog(Vector3.ZERO, Color(0.55, 0.22, 0.2, 0.75), Color(0.16, 0.18, 0.28, 0.8))

func _police() -> void:
	## Steady red and blue. No department name, and the bar does not strobe.
	var white := Color(0.84, 0.84, 0.80, 0.42)
	var glass := Color(0.08, 0.10, 0.12, 0.06)
	var dark := Color(0.1, 0.1, 0.11, 0.7)
	box(Vector3(0, 0.48, 0.05), Vector3(1.65, 0.52, 4.15), white, 2.0)
	box(Vector3(0, 1.02, -0.2), Vector3(1.48, 0.48, 1.85), white, 2.0)
	fquad([Vector3(-0.7, 0.82, -1.05), Vector3(0.7, 0.82, -1.05), Vector3(0.66, 1.22, 0.65), Vector3(-0.66, 1.22, 0.65)], glass, 3.0)
	fquad([Vector3(-0.32, 1.3, -0.2), Vector3(-0.1, 1.3, -0.2), Vector3(-0.1, 1.4, 0.12), Vector3(-0.32, 1.4, 0.12)], Color(0.75, 0.1, 0.08, 0.2), 6.0)
	fquad([Vector3(0.1, 1.3, -0.2), Vector3(0.32, 1.3, -0.2), Vector3(0.32, 1.4, 0.12), Vector3(0.1, 1.4, 0.12)], Color(0.12, 0.24, 0.82, 0.2), 6.0)
	wheel(Vector3(-0.7, 0.28, -1.3), 0.28, Vector3.RIGHT, dark, 6)
	wheel(Vector3(0.7, 0.28, -1.3), 0.28, Vector3.RIGHT, dark, 6)
	wheel(Vector3(-0.7, 0.28, 1.25), 0.28, Vector3.RIGHT, dark, 6)
	wheel(Vector3(0.7, 0.28, 1.25), 0.28, Vector3.RIGHT, dark, 6)

func _performer() -> void:
	_person_stand(Vector3.ZERO, Color(0.48, 0.16, 0.22, 0.7), Color(0.12, 0.1, 0.1, 0.8), true)

## No shipped person mesh (no glb or res in this project). Riders are sculpted here, one warm skin tone.
func _rider(at: Vector3, pose: String) -> void:
	var skin := Color(0.55, 0.38, 0.28, 0.62)
	var shirt := Color(0.2, 0.28, 0.38, 0.7)
	var vest := Color(0.85, 0.62, 0.12, 0.55)
	if pose == "bike":
		bone(at + Vector3(0, 0.0, 0), at + Vector3(0, 0.28, -0.02), 0.09, 0.1, shirt, 4.0)
		bone(at + Vector3(0, 0.28, -0.02), at + Vector3(0, 0.48, -0.04), 0.1, 0.08, shirt, 4.0)
		_head(at + Vector3(0, 0.60, -0.05), 0.09, 0.11, 0.1, skin, Color(0.15, 0.12, 0.1, 0.7), 2.0)
		bone(at + Vector3(0.08, 0.0, 0.02), at + Vector3(0.1, -0.22, 0.16), 0.045, 0.04, skin, 4.0)
		bone(at + Vector3(0.1, -0.22, 0.16), at + Vector3(0.08, -0.42, 0.28), 0.04, 0.035, skin, 4.0)
		bone(at + Vector3(-0.08, 0.0, 0.0), at + Vector3(-0.1, -0.2, -0.12), 0.045, 0.04, skin, 4.0)
		bone(at + Vector3(-0.1, -0.2, -0.12), at + Vector3(-0.06, -0.4, -0.02), 0.04, 0.035, skin, 4.0)
		bone(at + Vector3(0.1, 0.4, -0.02), at + Vector3(0.14, 0.22, -0.22), 0.035, 0.03, skin, 4.0)
		bone(at + Vector3(-0.1, 0.4, -0.02), at + Vector3(-0.14, 0.22, -0.22), 0.035, 0.03, skin, 4.0)
	else:
		bone(at + Vector3(0, 0.15, 0), at + Vector3(0, 0.55, -0.02), 0.11, 0.12, vest, 4.0)
		bone(at + Vector3(0, 0.55, -0.02), at + Vector3(0, 0.78, -0.04), 0.1, 0.08, shirt, 4.0)
		_head(at + Vector3(0, 0.92, -0.05), 0.09, 0.11, 0.1, skin, Color(0.12, 0.12, 0.13, 0.6), 2.0)
		bone(at + Vector3(0.08, 0.15, 0), at + Vector3(0.1, -0.15, 0.05), 0.05, 0.045, Color(0.15, 0.16, 0.2, 0.8), 4.0)
		bone(at + Vector3(-0.08, 0.15, 0), at + Vector3(-0.1, -0.15, 0.05), 0.05, 0.045, Color(0.15, 0.16, 0.2, 0.8), 4.0)
		bone(at + Vector3(0.12, 0.62, -0.02), at + Vector3(0.16, 0.85, -0.28), 0.035, 0.03, skin, 4.0)
		bone(at + Vector3(-0.12, 0.62, -0.02), at + Vector3(-0.16, 0.85, -0.28), 0.035, 0.03, skin, 4.0)

func _person_jog(at: Vector3, shirt: Color, pants: Color) -> void:
	var skin := Color(0.48, 0.32, 0.24, 0.6)
	bone(at + Vector3(0, 0.85, 0), at + Vector3(0, 1.25, -0.08), 0.1, 0.12, shirt, 4.0)
	bone(at + Vector3(0, 1.25, -0.08), at + Vector3(0, 1.48, -0.1), 0.08, 0.07, shirt, 4.0)
	_head(at + Vector3(0, 1.62, -0.1), 0.09, 0.11, 0.1, skin, Color(0.18, 0.12, 0.1, 0.75), 2.0)
	bone(at + Vector3(0.06, 0.82, 0), at + Vector3(0.08, 0.45, -0.22), 0.055, 0.045, pants, 4.0)
	bone(at + Vector3(0.08, 0.45, -0.22), at + Vector3(0.06, 0.02, -0.34), 0.045, 0.035, skin, 4.0)
	bone(at + Vector3(-0.06, 0.82, 0), at + Vector3(-0.07, 0.48, 0.16), 0.055, 0.045, pants, 4.0)
	bone(at + Vector3(-0.07, 0.48, 0.16), at + Vector3(-0.04, 0.02, 0.32), 0.045, 0.035, skin, 4.0)
	bone(at + Vector3(0.12, 1.35, -0.08), at + Vector3(0.16, 1.05, 0.08), 0.035, 0.03, skin, 4.0)
	bone(at + Vector3(-0.12, 1.35, -0.08), at + Vector3(-0.18, 1.08, -0.22), 0.035, 0.03, skin, 4.0)

func _person_stand(at: Vector3, shirt: Color, pants: Color, guitar: bool) -> void:
	var skin := Color(0.62, 0.44, 0.32, 0.58)
	bone(at + Vector3(0, 0.85, 0), at + Vector3(0, 1.28, 0), 0.11, 0.13, shirt, 4.0)
	bone(at + Vector3(0, 1.28, 0), at + Vector3(0, 1.5, 0), 0.08, 0.07, shirt, 4.0)
	_head(at + Vector3(0, 1.66, 0), 0.095, 0.12, 0.1, skin, Color(0.2, 0.14, 0.1, 0.7), 2.0)
	bone(at + Vector3(0.07, 0.85, 0), at + Vector3(0.08, 0.42, 0.02), 0.055, 0.045, pants, 4.0)
	bone(at + Vector3(0.08, 0.42, 0.02), at + Vector3(0.07, 0.02, 0.04), 0.04, 0.035, skin, 4.0)
	bone(at + Vector3(-0.07, 0.85, 0), at + Vector3(-0.08, 0.42, -0.02), 0.055, 0.045, pants, 4.0)
	bone(at + Vector3(-0.08, 0.42, -0.02), at + Vector3(-0.07, 0.02, 0.0), 0.04, 0.035, skin, 4.0)
	bone(at + Vector3(-0.14, 1.3, 0), at + Vector3(-0.28, 1.05, 0.1), 0.035, 0.03, skin, 4.0)
	bone(at + Vector3(0.14, 1.3, 0), at + Vector3(0.22, 1.0, 0.16), 0.035, 0.03, skin, 4.0)
	if guitar:
		var wood := Color(0.42, 0.26, 0.14, 0.55)
		fquad([Vector3(0.05, 0.85, 0.12), Vector3(0.22, 0.7, 0.18), Vector3(0.16, 1.05, 0.2), Vector3(-0.02, 1.15, 0.14)], wood, 2.0)
		prism(Vector3(0.02, 1.12, 0.14), Vector3(-0.08, 1.55, 0.1), 0.015, 0.012, Color(0.3, 0.22, 0.14, 0.5), 2.0)

func _flamingo() -> void:
	var pink := Color(0.82, 0.45, 0.5, 0.6)
	var pale := Color(0.9, 0.7, 0.68, 0.58)
	var beak := Color(0.85, 0.75, 0.7, 0.5)
	bone(Vector3(0, 0.02, 0.05), Vector3(0.02, 0.55, -0.02), 0.012, 0.014, pink, 4.0)
	bone(Vector3(0.02, 0.55, -0.02), Vector3(0, 0.85, 0.02), 0.02, 0.045, pink, 4.0)
	## An S: up, forward, then the head drops.
	bone(Vector3(0, 0.88, 0.04), Vector3(0.0, 1.15, -0.06), 0.02, 0.018, pale, 4.0)
	bone(Vector3(0, 1.15, -0.06), Vector3(0, 1.28, 0.02), 0.016, 0.018, pale, 4.0)
	_head(Vector3(0, 1.32, 0.04), 0.03, 0.028, 0.04, pale, pale)
	fquad([Vector3(0, 1.33, 0.07), Vector3(0.012, 1.3, 0.08), Vector3(0, 1.22, 0.16)], beak, 2.0)
	fquad([Vector3(0, 1.24, 0.14), Vector3(0.008, 1.22, 0.15), Vector3(0, 1.2, 0.2)], Color(0.08, 0.08, 0.08, 0.6), 2.0)
	fquad([Vector3(-0.04, 0.9, -0.02), Vector3(0.08, 0.95, -0.08), Vector3(0.02, 0.8, 0.12)], pink.darkened(0.15), 0.0)

func _umbrella() -> void:
	var a := Color(0.55, 0.16, 0.14, 0.75)
	var b := Color(0.78, 0.72, 0.58, 0.7)
	var pole := Color(0.7, 0.7, 0.66, 0.45)
	for i in 8:
		var t0 := float(i) / 8.0 * TAU
		var t1 := float(i + 1) / 8.0 * TAU
		var col := a if i % 2 == 0 else b
		fquad([Vector3(0, 1.15, 0), Vector3(cos(t0) * 0.95, 0.92, sin(t0) * 0.95), Vector3(cos(t1) * 0.95, 0.92, sin(t1) * 0.95)], col, 4.0)
	prism(Vector3(0, 0.02, 0), Vector3(0, 1.12, 0), 0.02, 0.018, pole, 2.0)

func _bolt() -> void:
	var c := Color(0.82, 0.88, 1.0, 0.15)
	var pts := [Vector2(0, 70), Vector2(6, 40), Vector2(-4, 18), Vector2(8, -10), Vector2(-2, -35), Vector2(3, -70)]
	for i in pts.size() - 1:
		var p: Vector2 = pts[i]; var q: Vector2 = pts[i + 1]
		fquad([Vector3(p.x - 1.5, p.y, 0), Vector3(p.x + 1.5, p.y, 0), Vector3(q.x + 1.2, q.y, 0), Vector3(q.x - 1.2, q.y, 0)], c, 6.0)
	fquad([Vector3(6, 40, 0), Vector3(8, 38, 0), Vector3(22, 8, 4), Vector3(16, 4, 3)], c, 6.0)

func _leaf() -> void:
	cur = 1
	var dry := Color(0.36, 0.34, 0.16, 0.92)
	var tip := Color(0.42, 0.28, 0.12, 0.85)
	var ax := Vector3(0.15, 1.0, 0.2).normalized()
	for i in 5:
		var s := float(i) / 4.0
		var x := (float(i) - 2.0) * 0.07
		fquad([Vector3(x, 0, 0), Vector3(x + 0.05, 0.01, 0.12 + s * 0.15), Vector3(x - 0.01, 0, 0.28 + s * 0.12)], dry.lerp(tip, s), 8.0, Vector4(1, s, 0, 7.0), Vector3.ZERO, ax)

func _paper() -> void:
	cur = 1
	var ax := Vector3(1, 0.4, 0.2).normalized()
	fquad([Vector3(-0.08, 0, -0.06), Vector3(0.08, 0.01, -0.05), Vector3(0.07, 0, 0.06), Vector3(-0.06, -0.01, 0.05)], Color(0.82, 0.8, 0.72, 0.9), 8.0, Vector4(1, 0.4, 0, 7.0), Vector3.ZERO, ax)
	fquad([Vector3(-0.02, 0.005, -0.04), Vector3(0.05, 0.01, -0.02), Vector3(0.04, 0.005, 0.04)], Color(0.55, 0.54, 0.5, 0.85), 8.0, Vector4(1, 0.7, 0, 7.0), Vector3.ZERO, ax)

func _steam() -> void:
	cur = 1
	var c := Color(0.85, 0.86, 0.88, 0.35)
	for i in 3:
		var a := float(i) * TAU / 3.0
		var x := cos(a); var z := sin(a)
		fquad([Vector3(-0.18 * z, 0, -0.18 * x), Vector3(0.18 * z, 0, 0.18 * x), Vector3(0.28 * z, 0.7, 0.28 * x), Vector3(-0.28 * z, 0.7, -0.28 * x)], c, 8.0, Vector4(0, float(i) * 0.33, 0, 8.0))

func _moth() -> void:
	var dust := Color(0.72, 0.68, 0.52, 0.7)
	fquad([Vector3(-0.03, 0, 0), Vector3(0, 0.02, 0), Vector3(0.03, 0, 0), Vector3(0, -0.015, 0)], dust, 4.0, Vector4(1, 0.5, 0, 9.0))

func _head(c: Vector3, rx: float, ry: float, rz: float, col: Color, eye: Color, kind := 0.0) -> void:
	var u := c + Vector3(0, ry, 0); var d := c + Vector3(0, -ry * 0.6, 0)
	var r := c + Vector3(rx, 0, 0); var l := c + Vector3(-rx, 0, 0)
	var f := c + Vector3(0, 0, -rz); var b := c + Vector3(0, 0, rz * 0.7)
	var iu := vert(u, col, kind); var id := vert(d, col, kind)
	var ir := vert(r, eye, kind); var il := vert(l, eye, kind)
	var ifr := vert(f, col, kind); var ib := vert(b, col, kind)
	tri(iu, ifr, ir); tri(iu, ir, ib); tri(iu, ib, il); tri(iu, il, ifr)
	tri(id, ir, ifr); tri(id, ib, ir); tri(id, il, ib); tri(id, ifr, il)

static func make_mesh(d: Dictionary, soft: bool) -> ArrayMesh:
	var k := "soft" if soft else "solid"
	var p: PackedVector3Array = d[k + "_p"]
	if p.is_empty(): return null
	var arrays: Array = []
	arrays.resize(Mesh.ARRAY_MAX)
	arrays[Mesh.ARRAY_VERTEX] = p
	arrays[Mesh.ARRAY_NORMAL] = d[k + "_n"]
	arrays[Mesh.ARRAY_COLOR] = d[k + "_c"]
	arrays[Mesh.ARRAY_TEX_UV] = d[k + "_uv"]
	arrays[Mesh.ARRAY_CUSTOM0] = d[k + "_w"]
	arrays[Mesh.ARRAY_CUSTOM1] = d[k + "_h"]
	arrays[Mesh.ARRAY_CUSTOM2] = d[k + "_a"]
	arrays[Mesh.ARRAY_INDEX] = d[k + "_i"]
	var fl := (Mesh.ARRAY_CUSTOM_RGBA_FLOAT << Mesh.ARRAY_FORMAT_CUSTOM0_SHIFT) | (Mesh.ARRAY_CUSTOM_RGBA_FLOAT << Mesh.ARRAY_FORMAT_CUSTOM1_SHIFT) | (Mesh.ARRAY_CUSTOM_RGBA_FLOAT << Mesh.ARRAY_FORMAT_CUSTOM2_SHIFT)
	var m := ArrayMesh.new()
	m.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays, [], {}, fl)
	var box := m.get_aabb().grow(5.0)
	m.custom_aabb = box
	return m

static func compose(items: Array, protos: Dictionary) -> Array:
	var outp: Array = [PackedVector3Array(), PackedVector3Array(), PackedVector3Array()]
	var outn: Array = [PackedVector3Array(), PackedVector3Array(), PackedVector3Array()]
	var outc: Array = [PackedColorArray(), PackedColorArray(), PackedColorArray()]
	var outu: Array = [PackedVector2Array(), PackedVector2Array(), PackedVector2Array()]
	var outw: Array = [PackedFloat32Array(), PackedFloat32Array(), PackedFloat32Array()]
	var outh: Array = [PackedFloat32Array(), PackedFloat32Array(), PackedFloat32Array()]
	var outa: Array = [PackedFloat32Array(), PackedFloat32Array(), PackedFloat32Array()]
	var outi: Array = [PackedInt32Array(), PackedInt32Array(), PackedInt32Array()]
	for item in items:
		var row: Dictionary = item.row
		var xf: Transform3D = item.xf
		var src: Dictionary = protos[row.kind]
		var flap := float(row.get("flap", -1.0))
		var phase := float(row.get("phase", 0.0))
		for soft_i in 2:
			var key := "soft" if soft_i == 1 else "solid"
			var p: PackedVector3Array = src[key + "_p"]
			var count := p.size()
			if count == 0: continue
			var bucket := 2 if soft_i == 1 else (1 if AIR.has(String(row.kind)) else 0)
			var base: int = outp[bucket].size()
			var n: PackedVector3Array = src[key + "_n"]
			var uv: PackedVector2Array = src[key + "_uv"]
			var w: PackedFloat32Array = src[key + "_w"]
			var h: PackedFloat32Array = src[key + "_h"]
			var a: PackedFloat32Array = src[key + "_a"]
			var ix: PackedInt32Array = src[key + "_i"]
			var cols: PackedColorArray = src[key + "_c"]
			for i in count:
				outp[bucket].append(xf * p[i])
				var nn: Vector3 = xf.basis * n[i]
				outn[bucket].append(nn.normalized() if nn.length_squared() > 1e-8 else Vector3.UP)
				outc[bucket].append(cols[i])
				outu[bucket].append(Vector2(uv[i].x, phase))
				var anim := w[i * 4 + 3]
				if flap >= 0.0 and anim > 0.5 and anim < 5.0: anim = flap
				outw[bucket].append(w[i * 4]); outw[bucket].append(w[i * 4 + 1]); outw[bucket].append(w[i * 4 + 2]); outw[bucket].append(anim)
				var hinge: Vector3 = xf * Vector3(h[i * 4], h[i * 4 + 1], h[i * 4 + 2])
				outh[bucket].append(hinge.x); outh[bucket].append(hinge.y); outh[bucket].append(hinge.z); outh[bucket].append(0.0)
				var axis: Vector3 = xf.basis * Vector3(a[i * 4], a[i * 4 + 1], a[i * 4 + 2])
				outa[bucket].append(axis.x); outa[bucket].append(axis.y); outa[bucket].append(axis.z); outa[bucket].append(0.0)
			for t in ix.size():
				outi[bucket].append(base + int(ix[t]))
	var meshes: Array = []
	for b in 3:
		if outp[b].is_empty():
			meshes.append(null)
			continue
		var d := {"solid_p": outp[b], "solid_n": outn[b], "solid_c": outc[b], "solid_uv": outu[b], "solid_w": outw[b], "solid_h": outh[b], "solid_a": outa[b], "solid_i": outi[b]}
		meshes.append(make_mesh(d, false))
	return meshes
