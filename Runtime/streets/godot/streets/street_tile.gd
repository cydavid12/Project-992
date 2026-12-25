class_name StreetTile extends RefCounted
## Furniture of one city tile, for rt/worldgen's pack.gd: 64 m cells with three detail levels by distance, and lamp heads for rt/light.
## rows [x, y, z, yaw, scale, state, seed, blade, wear, pitch, roll] from the tile corner; meshes [[mesh, is_pane, lod], ...]; level = the tile's own level.
const CELL := 64.0
static var info := {}
static func add(root: Node3D, a: String, rows: Array, level: int, meshes: Array, mat: Material, pane: Material) -> int:
	if info.is_empty(): info = JSON.parse_string(FileAccess.get_file_as_string("res://streets/gen/furniture.json"))
	if a.begins_with("scan_"): return _scan(root, a.substr(5), rows)
	var f: Dictionary = info[a]; var size: float = Vector3(f.max[0] - f.min[0], f.max[1] - f.min[1], f.max[2] - f.min[2]).length(); var bytes := 0
	if level < 2 and f.get("lamps", []).size() > 0: _lamps(root, a, rows)
	var tall: bool = f.max[2] > 0.3 and not a.begins_with("wire")   # studs, glue rounds, leaves, humps and wires throw no shadow that can be seen
	var low: bool = f.max[2] < 1.2 and size > 3.0                    # rails and barriers: shadow only from the nearest cells, where it is wider than a few pixels
	var plain: Mesh = null
	for m: Array in meshes: if m[2] == 1 and not m[1]: plain = m[0]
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
			var near_shadow: bool = l == 0 and tall and not m[1] and plain != null      # beside the car the simpler second level throws the shadow: same outline, about half the triangles; not named after a lamp, or rt/light would light it
			_batch(root, "%s_%d_%d_%d" % [a, c.x, c.y, l], m[0], bins[c], from[l], to[l], not m[1] and tall and not low and not near_shadow and (l == 0 or l == 1 and size > 2.0 or size > 3.0), pane if m[1] else mat); bytes += bins[c].size() * 64
			if near_shadow: _batch(root, "%s_%d_%d_s" % [a.replace("lamp_", "post-"), c.x, c.y], plain, bins[c], from[0], to[0], true, mat); (root.get_child(-1) as GeometryInstance3D).cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_SHADOWS_ONLY; bytes += bins[c].size() * 64
	return bytes
## Names start with f_ so that rt/light does not adopt these lamps a second time: it gets them from the group.
static func _batch(root: Node3D, n: String, mesh: Mesh, rows: Array, from: float, to: float, shadow: bool, mat: Material) -> void:
	var mm := MultiMesh.new(); mm.transform_format = MultiMesh.TRANSFORM_3D; mm.use_custom_data = true; mm.mesh = mesh; mm.instance_count = rows.size(); var mid := Vector3.ZERO; var span := n.begins_with("wire")      # a wire's scale is the distance between its poles
	for r: Array in rows: mid += Vector3(r[0], r[1], r[2]) / rows.size()
	for i in rows.size():
		var r: Array = rows[i]; mm.set_instance_transform(i, Transform3D(Basis.from_euler(Vector3(r[9], r[3], r[10])) * Basis.from_scale(Vector3(r[4], 1.0, 1.0) if span else Vector3.ONE * float(r[4])), Vector3(r[0], r[1], r[2]) - mid)); mm.set_instance_custom_data(i, Color(r[5], r[6], r[7], r[8]))
	var m := MultiMeshInstance3D.new(); m.name = "f_" + n; m.multimesh = mm; m.material_override = mat; m.position = mid; m.visibility_range_begin = from; m.visibility_range_end = to
	m.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON if shadow else GeometryInstance3D.SHADOW_CASTING_SETTING_OFF; root.add_child(m); m.owner = root

## Lamp heads for the light track: group p992_lamps, meta lamps = Array[Transform3D] (-Y down), meta kind.
static func _lamps(root: Node3D, a: String, rows: Array) -> void:
	var L: Array[Transform3D] = []
	for r: Array in rows:
		var t := Transform3D(Basis.from_euler(Vector3(r[9], r[3], r[10])), Vector3(r[0], r[1], r[2]))
		for h: Array in info[a].lamps: L.append(Transform3D(t.basis, t * Vector3(h[0], h[2], -h[1])))
	var n := Node3D.new(); n.name = a + "_heads"; n.set_meta("lamps", L); n.set_meta("kind", "led_warm" if a in ["lamp_acorn", "lamp_lantern"] else "led"); n.add_to_group("p992_lamps", true); root.add_child(n); n.owner = root

## Scanned objects of rt/scans: own textures, four detail levels. Meshes are saved once beside the tiles' shared files.
static var scans := {}
## Godot 4.8 hands KTX2 colour out already decoded to linear and the material decodes it again: far too dark. The colour is taken from the scan's PNG instead.
static func _colour(q: BaseMaterial3D, id: String) -> void:
	for f: String in ["", "_far"]:
		var p := "res://streets/gen/scans/%s_albedo%s.png" % [id, f]; var im := Image.load_from_file(ProjectSettings.globalize_path(p))
		if im and q.albedo_texture and im.get_width() == q.albedo_texture.get_width(): im.generate_mipmaps(); im.compress(Image.COMPRESS_BPTC, Image.COMPRESS_SOURCE_SRGB); q.albedo_texture = ImageTexture.create_from_image(im); return
	push_error("no colour picture for scan " + id)
static func _scan(root: Node3D, id: String, rows: Array) -> int:
	if not scans.has(id):
		var d := GLTFDocument.new(); var st := GLTFState.new(); var L := {}
		if d.append_from_file("res://streets/gen/scans/%s.glb" % id, st) != OK: push_error("no scan " + id); return 0
		var r := d.generate_scene(st); var dir := OS.get_cmdline_user_args()[2].path_join(OS.get_cmdline_user_args()[0]).path_join("shared"); var mats := {}
		for n in r.find_children("LOD*", "MeshInstance3D", true, false):
			var m: Mesh = n.mesh
			for i in m.get_surface_count():
				var q := m.surface_get_material(i)
				if q and not mats.has(q): _colour(q, id); var mp := dir.path_join("scan_%s_m%d.res" % [id, mats.size()]); ResourceSaver.save(q, mp, ResourceSaver.FLAG_COMPRESS); q.take_over_path(mp); mats[q] = true
			var p := dir.path_join("scan_%s_%s.res" % [id, n.name]); ResourceSaver.save(m, p, ResourceSaver.FLAG_COMPRESS); m.take_over_path(p); L[int(String(n.name).substr(3))] = m
		r.free(); scans[id] = L
	var bins := {}
	for r: Array in rows:
		var c := Vector2i(int(r[0] / CELL), int(r[2] / CELL))
		if not bins.has(c): bins[c] = []
		bins[c].append(r)
	var D := [0.0, 58.0, 78.0, 110.0, 240.0]
	for c: Vector2i in bins:
		for l: int in scans[id]: _batch(root, "scan_%s_%d_%d_%d" % [id, c.x, c.y, l], scans[id][l], bins[c], D[l], D[l + 1], l < 2, null)
	return rows.size() * 64
