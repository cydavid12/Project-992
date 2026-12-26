class_name CastKit extends RefCounted
## Builds things for events out of rounded boxes, tubes, turned shapes and cloth: everything of one thing ends in ONE mesh with one material (shaders/street.gdshader), so it is one draw and one shadow draw.
## Colours are linear. pen: colour, roughness, metal, own light in cd/m2, light only at night, wind.
var _p := PackedVector3Array(); var _n := PackedVector3Array(); var _c := PackedColorArray(); var _u := PackedVector2Array(); var _w := PackedVector2Array(); var _i := PackedInt32Array()
var at := Transform3D.IDENTITY            # where the next parts go
var _col := Color(0.5, 0.5, 0.5, 0.0); var _uv := Vector2(0.7, 0.0); var _lit := Vector2.ZERO
static var _mat: ShaderMaterial

func pen(c: Color, rough := 0.7, metal := 0.0, nits := 0.0, night := true, wind := 0.0) -> CastKit:
	_col = Color(sqrt(maxf(c.r, 0.0)), sqrt(maxf(c.g, 0.0)), sqrt(maxf(c.b, 0.0)), wind); _uv = Vector2(rough, metal); _lit = Vector2(nits, 1.0 if night else 0.0); return self

func _v(p: Vector3, n: Vector3) -> int:
	_p.append(at * p); _n.append((at.basis * n).normalized()); _c.append(_col); _u.append(_uv); _w.append(_lit); return _p.size() - 1
func _quad(a: int, b: int, c: int, d: int) -> void: _i.append_array([a, c, b, a, d, c])      # corners counter-clockwise seen from outside

## Box with edges broken by b metres: the edge catches the light as real edges do.
func box(size: Vector3, p: Vector3, b := 0.008, turn := Vector3.ZERO) -> CastKit:
	var keep := at; at = at * Transform3D(Basis.from_euler(turn), p); var h := size * 0.5; b = minf(b, minf(h.x, minf(h.y, h.z)) * 0.9); var id := {}
	for x: float in [-1.0, 1.0]:
		for y: float in [-1.0, 1.0]:
			for z: float in [-1.0, 1.0]:
				var s := Vector3(x, y, z)
				for a in 3: var q := s * (h - Vector3.ONE * b); q[a] = s[a] * h[a]; var n := Vector3.ZERO; n[a] = s[a]; id[[x, y, z, a]] = _v(q, n)
	var f := func(l: Array) -> void:
		var o: Vector3 = Vector3.ZERO; for k: int in l: o += _n[k]
		var g := (_p[l[1]] - _p[l[0]]).cross(_p[l[2]] - _p[l[0]])
		if g.dot(o) < 0.0: l.reverse()
		for k in range(1, l.size() - 1): _i.append_array([l[0], l[k + 1], l[k]])
	for a in 3:
		var u := (a + 1) % 3; var v := (a + 2) % 3
		for s: float in [-1.0, 1.0]:
			var l := []
			for q: Vector2 in [Vector2(-1, -1), Vector2(1, -1), Vector2(1, 1), Vector2(-1, 1)]: var k := [0.0, 0.0, 0.0, a]; k[a] = s; k[u] = q.x; k[v] = q.y; l.append(id[k])
			f.call(l)
			for t: float in [-1.0, 1.0]:                                      # the edge between the faces a and u
				var k0 := [0.0, 0.0, 0.0, a]; k0[a] = s; k0[u] = t; var e := []
				for q: Array in [[-1.0, a], [1.0, a], [1.0, u], [-1.0, u]]: var k := k0.duplicate(); k[v] = q[0]; k[3] = q[1]; e.append(id[k])
				f.call(e)
	for x: float in [-1.0, 1.0]:
		for y: float in [-1.0, 1.0]:
			for z: float in [-1.0, 1.0]: f.call([id[[x, y, z, 0]], id[[x, y, z, 1]], id[[x, y, z, 2]]])
	at = keep; return self

static func _side(d: Vector3) -> Vector3: return d.cross(Vector3.UP if absf(d.y) < 0.9 else Vector3.RIGHT).normalized()

## Rod from a to b.
func rod(a: Vector3, b: Vector3, r0: float, r1 := -1.0, seg := 8, caps := true) -> CastKit: return tube([a, b], [r0, r0 if r1 < 0.0 else r1], seg, caps)
func tube(l: Array, r: Array, seg := 8, caps := true) -> CastKit:
	var first := _p.size(); var s := Vector3.ZERO
	for k in l.size():
		var d: Vector3 = ((l[mini(k + 1, l.size() - 1)] as Vector3) - (l[maxi(k - 1, 0)] as Vector3)).normalized(); s = _side(d) if k == 0 else (s - d * s.dot(d)).normalized(); var t := d.cross(s)
		for j in seg: var a := TAU * j / seg; var n := s * cos(a) + t * sin(a); _v((l[k] as Vector3) + n * float(r[k]), n)
	for k in l.size() - 1:
		for j in seg: var q := first + k * seg; _quad(q + j, q + (j + 1) % seg, q + seg + (j + 1) % seg, q + seg + j)
	if caps:
		for e in 2:
			var k := 0 if e == 0 else l.size() - 1; var d: Vector3 = ((l[1] as Vector3) - (l[0] as Vector3)).normalized() * -1.0 if e == 0 else ((l[-1] as Vector3) - (l[-2] as Vector3)).normalized(); var c := _v(l[k], d); var ring := []
			for j in seg: ring.append(_p.size()); _p.append(_p[first + k * seg + j]); _n.append((at.basis * d).normalized()); _c.append(_col); _u.append(_uv); _w.append(_lit)
			for j in seg: _i.append_array([c, ring[(j + 1) % seg], ring[j]] if e == 1 else [c, ring[j], ring[(j + 1) % seg]])
	return self

## Turned shape: profile of [radius, height] pairs about the local Y axis, from below upward on the outside.
func turned(prof: Array, p := Vector3.ZERO, seg := 14, turn := Vector3.ZERO, squash := 1.0) -> CastKit:
	var keep := at; at = at * Transform3D(Basis.from_euler(turn), p); var first := _p.size()
	for k in prof.size():
		var a: Array = prof[maxi(k - 1, 0)]; var b: Array = prof[mini(k + 1, prof.size() - 1)]; var d := Vector2(b[0] - a[0], b[1] - a[1]).normalized()
		for j in seg: var u := TAU * j / seg; _v(Vector3(cos(u) * prof[k][0], prof[k][1], sin(u) * prof[k][0] * squash), Vector3(cos(u) * d.y, -d.x, sin(u) * d.y))
	for k in prof.size() - 1:
		for j in seg: var q := first + k * seg; _quad(q + (j + 1) % seg, q + j, q + seg + j, q + seg + (j + 1) % seg)
	at = keep; return self
func ball(p: Vector3, r: float, seg := 10, tall := 1.0) -> CastKit:
	var l := []; var m := maxi(seg / 2, 3)
	for k in m + 1: var a := PI * k / m - PI * 0.5; l.append([cos(a) * r, sin(a) * r * tall])
	return turned(l, p, seg)

## Cloth: f(u, v) -> point for u, v in 0..1; the wind reaches it by `wind` of the pen times loose(u, v).
func cloth(f: Callable, nu: int, nv: int, loose := Callable()) -> CastKit:
	var first := _p.size(); var w := _col.a
	for j in nv + 1:
		for i in nu + 1:
			var u := float(i) / nu; var v := float(j) / nv; var e := 0.01; var du: Vector3 = f.call(u + e, v) - f.call(u - e, v); var dv: Vector3 = f.call(u, v + e) - f.call(u, v - e); var n := du.cross(dv)
			if loose.is_valid(): _col.a = w * float(loose.call(u, v))
			_v(f.call(u, v), n.normalized() if n.length() > 1e-9 else Vector3.UP)
	_col.a = w
	for j in nv:
		for i in nu: var q := first + j * (nu + 1) + i; _quad(q, q + 1, q + nu + 2, q + nu + 1)
	return self

func triangles() -> int: return _i.size() / 3
func mesh() -> ArrayMesh:
	var a := []; a.resize(Mesh.ARRAY_MAX); a[Mesh.ARRAY_VERTEX] = _p; a[Mesh.ARRAY_NORMAL] = _n; a[Mesh.ARRAY_COLOR] = _c; a[Mesh.ARRAY_TEX_UV] = _u; a[Mesh.ARRAY_TEX_UV2] = _w; a[Mesh.ARRAY_INDEX] = _i
	var m := ArrayMesh.new(); m.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, a); return m
func node(reach := 190.0, shadow := true) -> MeshInstance3D:
	if _mat == null: _mat = ShaderMaterial.new(); _mat.shader = load("res://cast/shaders/street.gdshader")
	var m := MeshInstance3D.new(); m.mesh = mesh(); m.material_override = _mat; m.gi_mode = GeometryInstance3D.GI_MODE_DISABLED; m.visibility_range_end = reach
	m.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON if shadow else GeometryInstance3D.SHADOW_CASTING_SETTING_OFF; return m
