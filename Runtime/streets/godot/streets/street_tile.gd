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
	var tall: bool = f.max[2] > 0.3 and not a.begins_with("wbeam")   # studs, glue rounds, leaves, humps and the thin steel rail throw no shadow that can be seen
	var plain: Mesh = null
	for m: Array in meshes: if m[2] == 1 and not m[1]: plain = m[0]
	var bins := {}
	if level > 0: bins[Vector2i.ZERO] = rows
	else:
		for r: Array in rows:
			var c := Vector2i(int(r[0] / CELL), int(r[2] / CELL))
			if not bins.has(c): bins[c] = []
			bins[c].append(r)
	if level == 0: _stand(root, a, a, f, bins, 0.0)
	var e0 := clampf(size * 8.0, 14.0, 34.0) + CELL * 0.7; var e1 := clampf(size * 22.0, 40.0, 110.0) + CELL * 0.7
	for c: Vector2i in bins:
		for m: Array in meshes:
			var l: int = m[2]; var from := [0.0, e0, e1]; var to := [e0, e1, 0.0 if size > 1.5 else 200.0]
			if level > 0:
				if l == 2: _batch(root, a, a, m[0], bins[c], 0.0, 0.0, false, pane if m[1] else mat); bytes += bins[c].size() * 64
				continue
			if size < 0.4 and l > 0: continue
			var near_shadow: bool = l == 0 and tall and not m[1] and plain != null      # beside the car the simpler second level throws the shadow: same outline, about half the triangles; not named after a lamp, or rt/light would light it
			_batch(root, "%s_%d_%d_%d" % [a, c.x, c.y, l], "%s %d %d" % [a, c.x, c.y], m[0], bins[c], from[l], to[l], not m[1] and tall and not near_shadow and (l == 0 or l == 1 and size > 2.0 or size > 3.0), pane if m[1] else mat); bytes += bins[c].size() * 64
			if near_shadow: _batch(root, "%s_%d_%d_s" % [a.replace("lamp_", "post-"), c.x, c.y], "%s %d %d" % [a, c.x, c.y], plain, bins[c], from[0], to[0], true, mat); (root.get_child(-1) as GeometryInstance3D).cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_SHADOWS_ONLY; bytes += bins[c].size() * 64
	return bytes
## Names start with f_ so that rt/light does not adopt these lamps a second time: it gets them from the group.
static func _batch(root: Node3D, n: String, key: String, mesh: Mesh, rows: Array, from: float, to: float, shadow: bool, mat: Material) -> void:
	var mm := MultiMesh.new(); mm.transform_format = MultiMesh.TRANSFORM_3D; mm.use_custom_data = true; mm.mesh = mesh; mm.instance_count = rows.size(); var mid := Vector3.ZERO
	for r: Array in rows: mid += Vector3(r[0], r[1], r[2]) / rows.size()
	for i in rows.size():
		var r: Array = rows[i]; mm.set_instance_transform(i, Transform3D(Basis.from_euler(Vector3(r[9], r[3], r[10])).scaled(Vector3.ONE * float(r[4])), Vector3(r[0], r[1], r[2]) - mid)); mm.set_instance_custom_data(i, Color(r[5], r[6], r[7], r[8]))
	var m := MultiMeshInstance3D.new(); m.name = "f_" + n; m.set_meta("batch", key); m.multimesh = mm; m.material_override = mat; m.position = mid; m.visibility_range_begin = from; m.visibility_range_end = to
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
	var use: Dictionary = JSON.parse_string(FileAccess.get_file_as_string("res://streets/gen/scans.json")).get(id, {}) if FileAccess.file_exists("res://streets/gen/scans.json") else {}
	if use.has("for") and info.has(use["for"][0]): _stand(root, use["for"][0], id, info[use["for"][0]], bins, deg_to_rad(float(use.get("turn", 0.0))))
	var D := [0.0, 58.0, 78.0, 110.0, 240.0]
	for c: Vector2i in bins:
		for l: int in scans[id]: _batch(root, "scan_%s_%d_%d_%d" % [id, c.x, c.y, l], "%s %d %d" % [id, c.x, c.y], scans[id][l], bins[c], D[l], D[l + 1], l < 2, null)
	return rows.size() * 64

# ---------------------------------------------------------------- what stops a car
## Written into the tile when it is packed, so that nothing has to be read back from the graphics chip while driving. Meta "solids": 9 numbers each, as Runtime/app/director/solids.gd wants them:
## kind (0 tree, 1 post, 2 rail, 3 wall, 4 house), foot x, y, z from the tile's corner, direction x, z, length (0: round), half thickness, height.
## Meta "solid_batch" and "solid_of": the drawing of each: number of its batch (-1: part of a mesh) and place in it. A batch's nodes (levels, glass, shadow) carry its name as meta "batch".
const ROW := 9
static func _kind(a: String) -> int:
	if a.begins_with("jersey") or a.begins_with("parapet") or a.begins_with("planter"): return 3
	return 2 if a.begins_with("wbeam") or a.begins_with("guard_") or a.begins_with("fence_") or a.begins_with("balustrade") else 1
static func _stand(root: Node3D, a: String, key: String, f: Dictionary, bins: Dictionary, turned: float) -> void:
	var col: Array = f.get("collision", []); if col.is_empty(): return
	var w: PackedFloat32Array = root.get_meta("solids", PackedFloat32Array()); var names: PackedStringArray = root.get_meta("solid_batch", PackedStringArray()); var of: PackedInt32Array = root.get_meta("solid_of", PackedInt32Array()); var kind := _kind(a)
	for c: Vector2i in bins:
		names.append("%s %d %d" % [key, c.x, c.y])
		for i in bins[c].size():
			var r: Array = bins[c][i]; var k := float(r[4]); var t := Transform3D(Basis(Vector3.UP, float(r[3]) - turned).scaled(Vector3.ONE * k), Vector3(r[0], r[1], r[2]))
			for h: Dictionary in col:
				var q: Array = h.a; var round_: bool = h.shape == "cyl"; var tall := (float(q[3]) - float(q[2]) if round_ else float(q[5])) * k; if tall < 0.25: continue
				var foot: Vector3 = t * (Vector3(q[0], q[2], -q[1]) if round_ else Vector3(q[0], float(q[2]) - float(q[5]) * 0.5, -q[1]))
				if round_: w.append_array([kind, foot.x, foot.y, foot.z, 1.0, 0.0, 0.0, float(q[4]) * k, tall])
				else:
					var sx := float(q[3]) * k; var sz := float(q[4]) * k; var d := (t.basis * (Vector3.RIGHT if sx >= sz else Vector3.FORWARD)).normalized(); var thick := minf(sx, sz) * 0.5; var l := maxf(maxf(sx, sz) - thick * 2.0, 0.0)
					w.append_array([kind, foot.x - d.x * l * 0.5, foot.y, foot.z - d.z * l * 0.5, d.x, d.z, l, thick, tall])
				of.append_array([names.size() - 1, i])
	root.set_meta("solids", w); root.set_meta("solid_batch", names); root.set_meta("solid_of", of)

## pack.gd calls this before the tile is saved: parapets and barriers, sea walls, and house walls within some 20 m of a road. Straight runs become one long piece.
static func walls(root: Node3D) -> int:
	var road := {}; var low := {}; var runs := {}
	for m: MeshInstance3D in root.find_children("ground", "MeshInstance3D", false, false):
		for s in m.mesh.get_surface_count():
			var arr := m.mesh.surface_get_arrays(s); var P: PackedVector3Array = arr[Mesh.ARRAY_VERTEX]; var ix := _index(arr); var is_road: bool = _name(m.mesh, s) in ["asphalt", "road_concrete"]
			for i in range(0, ix.size(), 3):
				var a := P[ix[i]]; var b := P[ix[i + 1]]; var c := P[ix[i + 2]]
				for z in range(floori(minf(a.z, minf(b.z, c.z)) / 8.0), floori(maxf(a.z, maxf(b.z, c.z)) / 8.0) + 1): for x in range(floori(minf(a.x, minf(b.x, c.x)) / 8.0), floori(maxf(a.x, maxf(b.x, c.x)) / 8.0) + 1):
					var k := Vector2i(x, z); low[k] = minf(low.get(k, 1e9), minf(a.y, minf(b.y, c.y)))
					if is_road: for dz in range(-2, 3): for dx in range(-2, 3): road[k + Vector2i(dx, dz)] = true
	for m: MeshInstance3D in root.find_children("*", "MeshInstance3D", false, false):
		if m.mesh == null: continue
		var house := String(m.name) == "houses"
		for s in m.mesh.get_surface_count():
			if not house and not _name(m.mesh, s) in ["barrier", "seawall"]: continue
			var arr := m.mesh.surface_get_arrays(s); var P: PackedVector3Array = arr[Mesh.ARRAY_VERTEX]; var ix := _index(arr)
			for i in range(0, ix.size(), 3): _foot(m.transform * P[ix[i]], m.transform * P[ix[i + 1]], m.transform * P[ix[i + 2]], house, road, low, runs)
	var w: PackedFloat32Array = root.get_meta("solids", PackedFloat32Array()); var of: PackedInt32Array = root.get_meta("solid_of", PackedInt32Array()); var had := w.size()
	for k: Array in runs:
		var L: Array = runs[k]; L.sort(); var n := L.size(); var at := 0; var d := Vector2.from_angle(float(k[0]) * PI / 90.0); var o := Vector2(-d.y, d.x) * (float(k[1]) * 0.2)
		while at < n:
			var u0: float = L[at][0]; var u1: float = L[at][1]; var y: float = L[at][2]; at += 1
			while at < n and L[at][0] < u1 + 1.2: u1 = maxf(u1, L[at][1]); y = minf(y, L[at][2]); at += 1       # a door or a shop window between two pieces is closed too
			if u1 - u0 < 0.5: continue
			var p: Vector2 = o + d * (u0 + 0.1); w.append_array([4.0 if k[2] else 3.0, p.x, y, p.y, d.x, d.y, maxf(u1 - u0 - 0.2, 0.0), 0.1, 3.0 if k[2] else 1.1]); of.append_array([-1, 0])
	root.set_meta("solids", w); root.set_meta("solid_of", of); if not root.has_meta("solid_batch"): root.set_meta("solid_batch", PackedStringArray())
	return (w.size() - had) / ROW
static func _name(m: Mesh, s: int) -> String: return (m as ArrayMesh).surface_get_name(s) if m is ArrayMesh else ""
static func _index(arr: Array) -> PackedInt32Array: return arr[Mesh.ARRAY_INDEX] if arr[Mesh.ARRAY_INDEX] != null else PackedInt32Array(range((arr[Mesh.ARRAY_VERTEX] as PackedVector3Array).size()))
## The bottom edge of an upright triangle at street level, kept by its line: direction in 2 degrees, distance from the corner in 20 cm.
static func _foot(a: Vector3, b: Vector3, c: Vector3, house: bool, road: Dictionary, low: Dictionary, runs: Dictionary) -> void:
	var n := (b - a).cross(c - a); if n.length_squared() < 1e-6 or absf(n.normalized().y) > 0.5: return
	var v := [a, b, c]; v.sort_custom(func(p: Vector3, q: Vector3) -> bool: return p.y < q.y)
	var p: Vector3 = v[0]; var q: Vector3 = v[1]; var mid := (p + q) * 0.5; if q.y - p.y > 0.5 or v[2].y - q.y < 0.25: return
	var k := Vector2i(floori(mid.x / 8.0), floori(mid.z / 8.0))
	if house and (not road.has(k) or p.y > float(low.get(k, p.y)) + 1.3): return                                 # upper floors, awnings, houses far from any road
	var e := Vector2(q.x - p.x, q.z - p.z); if e.length() < 0.05: return
	var g := posmod(roundi(e.angle() * 90.0 / PI), 90); var d := Vector2.from_angle(g * PI / 90.0); var u0 := d.dot(Vector2(p.x, p.z)); var u1 := d.dot(Vector2(q.x, q.z))
	(runs.get_or_add([g, roundi(Vector2(-d.y, d.x).dot(Vector2(mid.x, mid.z)) / 0.2), house], []) as Array).append([minf(u0, u1), maxf(u0, u1), p.y])

## Everything that draws solid number `row` of a tile: [[MultiMesh, place in it], ...]. Empty for a wall.
static func drawn(root: Node, row: int) -> Array:
	var of: PackedInt32Array = root.get_meta("solid_of", PackedInt32Array()); var out := []; if row * 2 + 1 >= of.size() or of[row * 2] < 0: return out
	var key: String = root.get_meta("solid_batch")[of[row * 2]]
	for m in root.get_children(): if m is MultiMeshInstance3D and m.get_meta("batch", "") == key: out.append([m.multimesh, of[row * 2 + 1]])
	return out
## A piece that stood in a lane: moved with its solid, or not drawn.
static func lost(row: int, shift: Vector2, gone: bool, root: Node) -> void:
	for d: Array in drawn(root, row): var t: Transform3D = d[0].get_instance_transform(d[1]); d[0].set_instance_transform(d[1], Transform3D(Basis.from_scale(Vector3.ZERO), t.origin) if gone else t.translated(Vector3(shift.x, 0.0, shift.y)))
## The standing piece of furniture nearest to a hit, -1 if none: x, z from the tile's corner.
static func nearest(root: Node, x: float, z: float) -> int:
	var w: PackedFloat32Array = root.get_meta("solids", PackedFloat32Array()); var best := 1.6; var at := -1
	for i in range(0, w.size(), ROW): if w[i] == 1.0: var l := w[i + 6] * 0.5; var d := Vector2(w[i + 1] + w[i + 4] * l - x, w[i + 3] + w[i + 5] * l - z).length(); if d < best: best = d; at = i / ROW
	return at
