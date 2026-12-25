class_name StreetTile extends RefCounted
## Furniture of one city tile, for rt/worldgen's pack.gd: 64 m cells with three detail levels by distance, and lamp heads for rt/light.
## rows [x, y, z, yaw, scale, state, seed, blade, wear, pitch, roll] from the tile corner; meshes [[mesh, is_pane, lod], ...]; level = the tile's own level.
const CELL := 64.0
static var info := {}
static func add(root: Node3D, a: String, rows: Array, level: int, meshes: Array, mat: Material, pane: Material) -> int:
	if info.is_empty(): info = JSON.parse_string(FileAccess.get_file_as_string("res://streets/gen/furniture.json"))
	var f: Dictionary = info[a]; var size: float = Vector3(f.max[0] - f.min[0], f.max[1] - f.min[1], f.max[2] - f.min[2]).length(); var bytes := 0
	if level < 2 and f.get("lamps", []).size() > 0: _lamps(root, a, rows)
	var bins := {}
	if level > 0: bins[Vector2i.ZERO] = rows
	else:
		for r: Array in rows:
			var c := Vector2i(int(r[0] / CELL), int(r[2] / CELL))
			if not bins.has(c): bins[c] = []
			bins[c].append(r)
	var e0 := clampf(size * 8.0, 14.0, 34.0) + CELL * 0.7; var e1 := clampf(size * 22.0, 40.0, 110.0) + CELL * 0.7
	for c: Vector2i in bins:
		for m: Array in meshes:
			var l: int = m[2]; var from := [0.0, e0, e1]; var to := [e0, e1, 0.0 if size > 1.5 else 200.0]
			if level > 0:
				if l == 2: _batch(root, a, m[0], bins[c], 0.0, 0.0, false, pane if m[1] else mat); bytes += bins[c].size() * 64
				continue
			if size < 0.4 and l > 0: continue
			_batch(root, "%s_%d_%d_%d" % [a, c.x, c.y, l], m[0], bins[c], from[l], to[l], not m[1] and (l < 2 or size > 3.0), pane if m[1] else mat); bytes += bins[c].size() * 64
	return bytes
## Names start with f_ so that rt/light does not adopt these lamps a second time: it gets them from the group.
static func _batch(root: Node3D, n: String, mesh: Mesh, rows: Array, from: float, to: float, shadow: bool, mat: Material) -> void:
	var mm := MultiMesh.new(); mm.transform_format = MultiMesh.TRANSFORM_3D; mm.use_custom_data = true; mm.mesh = mesh; mm.instance_count = rows.size(); var mid := Vector3.ZERO
	for r: Array in rows: mid += Vector3(r[0], r[1], r[2]) / rows.size()
	for i in rows.size():
		var r: Array = rows[i]; mm.set_instance_transform(i, Transform3D(Basis.from_euler(Vector3(r[9], r[3], r[10])).scaled(Vector3.ONE * float(r[4])), Vector3(r[0], r[1], r[2]) - mid)); mm.set_instance_custom_data(i, Color(r[5], r[6], r[7], r[8]))
	var m := MultiMeshInstance3D.new(); m.name = "f_" + n; m.multimesh = mm; m.material_override = mat; m.position = mid; m.visibility_range_begin = from; m.visibility_range_end = to
	m.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON if shadow else GeometryInstance3D.SHADOW_CASTING_SETTING_OFF; root.add_child(m); m.owner = root

## Lamp heads for the light track: group p992_lamps, meta lamps = Array[Transform3D] (-Y down), meta kind.
static func _lamps(root: Node3D, a: String, rows: Array) -> void:
	var L: Array[Transform3D] = []
	for r: Array in rows:
		var t := Transform3D(Basis.from_euler(Vector3(r[9], r[3], r[10])), Vector3(r[0], r[1], r[2]))
		for h: Array in info[a].lamps: L.append(Transform3D(t.basis, t * Vector3(h[0], h[2], -h[1])))
	var n := Node3D.new(); n.name = a + "_heads"; n.set_meta("lamps", L); n.set_meta("kind", "led_warm" if a in ["lamp_acorn", "lamp_lantern"] else "led"); n.add_to_group("p992_lamps", true); root.add_child(n); n.owner = root
