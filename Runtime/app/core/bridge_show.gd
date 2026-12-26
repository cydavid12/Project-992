class_name BridgeShow extends Node3D
## Bascule bridges in the picture: turns the leaves (nodes "bridge_leaf_<id>_a" and "_b" of the tiles, wg_bridge.py) about their pivots, moves the
## gates and flashes the red lamps, as director/bascule.gd says. Nothing is drawn or touched while no bridge is near.
## Cost near a bridge: 3 draw calls, 1,500 triangles. A closed bridge: none per frame.
const REACH := 420.0
const FLASH := 0.55
var _leaves := {}          # leaf node -> [bridge id, 0 or 1, corner of its tile]
var _open := {}            # bridge id -> degrees shown
var _of: Object            # the bridges the gates were made for
var _sets := {}            # bridge id -> {node, arms: MultiMesh, lamps: MultiMesh, rows, gate}
var _t := 0.0

func enter(tile: Node3D, t: Vector2i) -> void:
	for n: Node in tile.find_children("bridge_leaf_*", "MeshInstance3D", true, false):
		var s := String(n.name).split("_"); var id := int(s[2])
		_leaves[n] = [id, 0 if s[3] == "a" else 1, Vector3(t.x * 256.0, 0.0, t.y * 256.0)]
		n.tree_exiting.connect(func() -> void: _leaves.erase(n))
		if _open.get(id, 0.0) > 0.0 and _of: for b: Dictionary in _of.list: if b.id == id: _turn(n, b, _open[id])

func update(director: Node, origin: PackedFloat64Array, car: Vector3, delta: float) -> void:
	var core: Variant = director.get("core"); var b: Object = core.get("bascule") if core else null
	if b != _of: _reset(b)
	if b == null: return
	_t += delta
	var rows: Array = b.shown()
	for i in rows.size():
		var r: Dictionary = rows[i]; var q: Dictionary = b.list[i]; var id: int = r.id
		if not is_equal_approx(_open.get(id, 0.0), r.open):
			_open[id] = r.open
			for n: Node3D in _leaves: if _leaves[n][0] == id: _turn(n, q, r.open)
		var at := Vector3(q.at.x - origin[0], q.deck, q.at.y - origin[2]); var near := Vector2(at.x - car.x, at.z - car.z).length() < REACH
		if not near and not _sets.has(id): continue
		if not _sets.has(id): _sets[id] = _build(q)
		var s: Dictionary = _sets[id]; s.node.visible = near
		if not near: continue
		s.node.position = at
		if s.gate != r.gate: s.gate = r.gate; _place(s, r.gate)
		var on := -1 if not r.lamps else int(_t / FLASH) % 2
		if s.on != on:
			s.on = on
			for k in s.lamps.instance_count: s.lamps.set_instance_color(k, Color(1.0 if on >= 0 and k % 2 == on else 0.0, 0.0, 0.0))

func _reset(b: Object) -> void:
	for id: int in _sets: _sets[id].node.queue_free()
	_sets.clear(); _of = b
	for n: Node3D in _leaves: n.transform = Transform3D.IDENTITY
	_open.clear()

## A leaf about the level line through its pivot; both rise towards the middle.
static func leaf(pivot: Vector3, axis: Vector2, end: int, degrees: float) -> Transform3D:
	var inward := Vector3(axis.x, 0.0, axis.y) * (1.0 if end == 0 else -1.0)
	var b := Basis(inward.cross(Vector3.UP).normalized(), deg_to_rad(degrees)); return Transform3D(b, pivot - b * pivot)

func _turn(n: Node3D, b: Dictionary, degrees: float) -> void:
	var p: Array = b.pivots[_leaves[n][1]]
	n.transform = leaf(Vector3(p[0], p[1], p[2]) - _leaves[n][2], b.axis, _leaves[n][1], degrees) if degrees > 0.0 else Transform3D.IDENTITY

func _build(b: Dictionary) -> Dictionary:
	var node := Node3D.new(); add_child(node); var rows := []; var long := 4.0
	var across := Vector3(b.axis.y, 0.0, -b.axis.x); var along := Vector3(b.axis.x, 0.0, b.axis.y)
	for g: Array in b.gates:
		long = maxf(long, (float(g[2]) - float(g[1])) * 0.5 - 0.25)
		for u: Array in [[g[1], 1.0], [g[2], -1.0]]: rows.append([along * (float(g[0]) * (float(b.stop) - 3.0)) + across * float(u[0]) + Vector3(0.0, float(g[3]) - float(b.deck), 0.0), across * float(u[1]), along * float(g[0])])
	var paint := StandardMaterial3D.new(); paint.vertex_color_use_as_albedo = true; paint.roughness = 0.45
	var glow := ShaderMaterial.new(); glow.shader = preload("res://shaders/gate_lamp.gdshader")
	var posts := _many(node, _post(), paint, rows.size(), false); var arms := _many(node, _arm(long), paint, rows.size(), false)
	var bulb := CylinderMesh.new(); bulb.top_radius = 0.1; bulb.bottom_radius = 0.1; bulb.height = 0.03; bulb.radial_segments = 14; bulb.rings = 1
	var lamps := _many(node, bulb, glow, rows.size() * 2, true)
	for i in rows.size():
		var p: Vector3 = rows[i][0]; var away: Vector3 = rows[i][2]; var side := away.cross(Vector3.UP)
		posts.set_instance_transform(i, Transform3D(Basis(side, Vector3.UP, -away), p))
		for k in 2: lamps.set_instance_transform(i * 2 + k, Transform3D(Basis(side, away, side.cross(away)), p + Vector3.UP * 2.55 + side * (k * 0.64 - 0.32) + away * 0.13))
	return {"node": node, "arms": arms, "lamps": lamps, "rows": rows, "gate": -1.0, "on": -2}

func _many(node: Node3D, mesh: Mesh, mat: Material, n: int, colours: bool) -> MultiMesh:
	var m := MultiMesh.new(); m.transform_format = MultiMesh.TRANSFORM_3D; m.use_colors = colours; m.mesh = mesh; m.instance_count = n
	var i := MultiMeshInstance3D.new(); i.multimesh = m; i.material_override = mat; i.custom_aabb = AABB(Vector3(-50, -5, -50), Vector3(100, 30, 100)); node.add_child(i); return m

## gate 0: arms upright, 1: across the road.
func _place(s: Dictionary, gate: float) -> void:
	for i in s.rows.size():
		var a := deg_to_rad(88.0) * (1.0 - gate); var inward: Vector3 = s.rows[i][1]; var x := inward * cos(a) + Vector3.UP * sin(a); var y := -inward * sin(a) + Vector3.UP * cos(a)
		s.arms.set_instance_transform(i, Transform3D(Basis(x, y, x.cross(y)), s.rows[i][0] + Vector3.UP * 1.12))

static func _box(t: SurfaceTool, a: Vector3, b: Vector3, c: Color) -> void:
	for q: Array in [[Vector3.RIGHT, Vector3.UP, Vector3.BACK], [Vector3.LEFT, Vector3.BACK, Vector3.UP], [Vector3.UP, Vector3.BACK, Vector3.RIGHT], [Vector3.DOWN, Vector3.RIGHT, Vector3.BACK], [Vector3.BACK, Vector3.RIGHT, Vector3.UP], [Vector3.FORWARD, Vector3.UP, Vector3.RIGHT]]:
		var m := (a + b) * 0.5; var h := (b - a) * 0.5; var n: Vector3 = q[0]; var o := m + n * h; var u: Vector3 = q[1] * h; var v: Vector3 = q[2] * h
		for p: Vector3 in [o - u - v, o + u + v, o + u - v, o - u - v, o - u + v, o + u + v]: t.set_color(c); t.set_normal(n); t.add_vertex(p)

## Red and white bar that gets thinner, 0.41 m stripes, with its counterweight.
static func _arm(long: float) -> ArrayMesh:
	var t := SurfaceTool.new(); t.begin(Mesh.PRIMITIVE_TRIANGLES); var n := maxi(int(long / 0.41), 2)
	for i in n: var h := lerpf(0.10, 0.045, float(i) / n); _box(t, Vector3(0.25 + i * long / n, -h, -0.03), Vector3(0.25 + (i + 1) * long / n, h, 0.03), Color(0.42, 0.018, 0.014) if i % 2 == 0 else Color(0.68, 0.67, 0.64))
	for z: float in [-0.29, 0.21]: _box(t, Vector3(-0.95, -0.14, z), Vector3(0.3, 0.1, z + 0.08), Color(0.33, 0.34, 0.34))
	return t.commit()

## Cabinet, mast and the plate behind the two red lamps, which look away from the bridge (-Z).
static func _post() -> ArrayMesh:
	var t := SurfaceTool.new(); t.begin(Mesh.PRIMITIVE_TRIANGLES); var grey := Color(0.36, 0.37, 0.37); var black := Color(0.012, 0.012, 0.013)
	_box(t, Vector3(-0.2, 0.0, -0.2), Vector3(0.2, 1.28, 0.2), grey); _box(t, Vector3(-0.27, -0.15, -0.27), Vector3(0.27, 0.06, 0.27), Color(0.30, 0.29, 0.26)); _box(t, Vector3(-0.05, 1.28, -0.05), Vector3(0.05, 2.9, 0.05), grey)
	_box(t, Vector3(-0.52, 2.35, -0.09), Vector3(0.52, 2.75, -0.05), black); _box(t, Vector3(-0.45, 1.72, -0.08), Vector3(0.45, 2.22, -0.05), Color(0.68, 0.67, 0.64))
	return t.commit()
