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
	var e0 := clampf(size * 8.0, 14.0, 34.0) + CELL * 0.7; var e1 := clampf(size * 22.0, 40.0, 110.0) + CELL * 0.7
	for c: Vector2i in bins:
		for m: Array in meshes:
			var l: int = m[2]; var from := [0.0, e0, e1]; var to := [e0, e1, 0.0 if size > 1.5 else 200.0]
			if level > 0:
				if l == 2: _batch(root, a, m[0], bins[c], 0.0, 0.0, false, pane if m[1] else mat); bytes += bins[c].size() * 64
				continue
			if size < 0.4 and l > 0: continue
			var near_shadow: bool = l == 0 and tall and not m[1] and plain != null      # beside the car the simpler second level throws the shadow: same outline, about half the triangles; not named after a lamp, or rt/light would light it
			_batch(root, "%s_%d_%d_%d" % [a, c.x, c.y, l], m[0], bins[c], from[l], to[l], not m[1] and tall and not near_shadow and (l == 0 or l == 1 and size > 2.0 or size > 3.0), pane if m[1] else mat); bytes += bins[c].size() * 64
			if near_shadow: _batch(root, "%s_%d_%d_s" % [a.replace("lamp_", "post-"), c.x, c.y], plain, bins[c], from[0], to[0], true, mat); (root.get_child(-1) as GeometryInstance3D).cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_SHADOWS_ONLY; bytes += bins[c].size() * 64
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

## Runtime, not pack time: the tile is already in the tree. Rows were baked into f_* MultiMeshes. Collision stays Blender z-up (parts.py).
static var _booked := false
static var stood: Array = []             # posts a hit can hide: {x, z, n, i, tile}
static func book() -> Dictionary:
	if not info.is_empty(): return info
	if _booked: return info
	_booked = true
	var paths: Array = ["res://streets/gen/furniture.json", "res://streets/furniture.json"]
	if ResourceLoader.exists("res://streets/street_tile.gd"):
		paths.append(ProjectSettings.globalize_path(load("res://streets/street_tile.gd").resource_path).get_base_dir().path_join("../../furniture.json"))
	for p in paths:
		if not FileAccess.file_exists(p): continue
		var d = JSON.parse_string(FileAccess.get_file_as_string(p))
		if d is Dictionary: info = d; return info
	return info
static func solid_key(tile) -> String:
	return "s:%s" % str(tile)                    # nature tiles use the same Vector2i; the prefix keeps the two hashes apart
static func claim(root: Node, tile, origin: Vector3, solids) -> int:
	if solids == null or root == null: return 0
	var key := solid_key(tile)
	solids.remove(key)                           # a lod swap frees the old node only after this claim; drop its solids now
	release(tile)
	var bk := book(); var n := 0
	for c in root.find_children("f_*", "MultiMeshInstance3D", true, false):
		var asset := _asset(String(c.name))
		if asset == "": continue
		n += _one(c, asset, tile, key, origin, solids, bk)
	return n + _bridges(root, key, origin, solids)
static func release(tile) -> void:
	var w := []
	for s in stood:
		if s.tile != tile: w.append(s)
	stood = w
static func conceal_near(x: float, z: float) -> bool:     # the bent stand-in replaces the straight post
	var best := 0.85; var pick = null
	for s in stood:
		if not is_instance_valid(s.n): continue
		var d := Vector2(s.x - x, s.z - z).length()
		if d < best: best = d; pick = s
	if pick == null: return false
	var mm: MultiMesh = pick.n.multimesh
	if mm == null: return false
	var t := mm.get_instance_transform(pick.i); t.basis = Basis().scaled(Vector3.ZERO); mm.set_instance_transform(pick.i, t); return true
static func _asset(nm: String) -> String:
	var s := nm.trim_prefix("f_")
	if s.begins_with("scan_") or s.ends_with("_s") or s.begins_with("post-"): return ""
	var p := s.split("_"); var n := p.size()
	if n >= 4 and p[n - 1].is_valid_int() and p[n - 2].is_valid_int() and p[n - 3].is_valid_int():
		if int(p[n - 1]) != 0: return ""          # other detail levels are the same posts again
		p.resize(n - 3)
	return "_".join(p)
static func _class(a: String) -> String:
	var n := a.to_lower()
	if n.begins_with("lamp_") or n.begins_with("bollard") or n.begins_with("signal_") or n.begins_with("hydrant") or n.begins_with("bin_"): return "post"
	if n.begins_with("guard_") or n.begins_with("fence_") or n == "balustrade" or n.begins_with("wbeam") or n.find("handrail") >= 0: return "rail"
	if n.find("jersey") >= 0 or n.find("parapet") >= 0 or n.find("barrier") >= 0 or n.begins_with("planter"): return "wall"
	return ""
static func _one(mi: MultiMeshInstance3D, asset: String, tile, key: String, origin: Vector3, solids, bk: Dictionary) -> int:
	if not bk.has(asset): return 0
	var col: Array = bk[asset].get("collision", [])
	if col.is_empty(): return 0
	var mm := mi.multimesh
	if mm == null or mm.instance_count == 0: return 0
	var kind := _class(asset); var n := 0
	for i in mm.instance_count:
		var scene: Transform3D = mi.global_transform * mm.get_instance_transform(i)
		scene.origin += origin
		var sc: float = absf(scene.basis.get_scale().x)
		if sc < 1e-4: continue
		var b := scene.basis.orthonormalized(); var worst: Dictionary = {}
		for h in col:
			var v: Dictionary = _shape(kind, h, scene, b, sc, solids, key)
			if v.is_empty(): continue
			n += 1
			if worst.is_empty() or v.get("dropped", false): worst = v
			if kind == "post" or String(v.get("kind", "")) == "post":
				stood.append({x = float(v.x), z = float(v.z), n = mi, i = i, tile = tile})
		if not worst.is_empty(): _apply(mi, i, worst)
	return n
static func _apply(mi: MultiMeshInstance3D, i: int, v: Dictionary) -> void:
	var mm := mi.multimesh; var t := mm.get_instance_transform(i)
	if v.get("dropped", false):
		t.basis = Basis().scaled(Vector3.ZERO); mm.set_instance_transform(i, t); return
	if not v.get("moved", false): return
	var delta := Vector3(float(v.x) - float(v.ox), 0.0, float(v.z) - float(v.oz))
	t.origin += mi.global_transform.basis.inverse() * delta
	mm.set_instance_transform(i, t)
static func _shape(kind: String, h: Dictionary, scene: Transform3D, b: Basis, sc: float, solids, tile) -> Dictionary:
	var a: Array = h.get("a", [])
	if h.get("shape", "") == "cyl" and a.size() >= 5:
		var rad := absf(float(a[4])) * sc
		if rad < 0.02: return {}
		var bottom: Vector3 = scene * Vector3(float(a[0]), float(a[2]), -float(a[1]))
		var top: Vector3 = scene * Vector3(float(a[0]), float(a[3]), -float(a[1]))
		var up := top - bottom; var height := up.length()
		if height < 0.25: return {}
		var xf := Transform3D(Basis(), bottom)
		if up.x * up.x + up.z * up.z >= 0.0009:
			var bb := Basis(); bb.y = up / height; bb.x = bb.y.cross(Vector3.FORWARD)
			if bb.x.length_squared() < 1e-6: bb.x = Vector3.RIGHT
			bb.x = bb.x.normalized(); bb.z = bb.x.cross(bb.y); xf = Transform3D(bb, bottom)
		return solids.later("post", xf, Vector3(rad, height, 0.0), tile)   # a cylinder is a circle of its radius; a wall solid is a segment and would turn a planter into a short bar
	if h.get("shape", "") != "box" or a.size() < 6: return {}
	var sx := absf(float(a[3])) * sc; var sy := absf(float(a[4])) * sc; var sz := absf(float(a[5])) * sc
	if sz < 0.25: return {}                        # blender Z is up; a flat mark is not a wall
	var centre: Vector3 = scene * Vector3(float(a[0]), float(a[2]), -float(a[1]))
	var k := kind if kind != "" else ("wall" if maxf(sx, sy) > sz * 1.4 else "post")
	if k == "post":
		var rad2 := maxf(sx, sy) * 0.5
		if rad2 < 0.02: return {}
		return solids.later("post", Transform3D(Basis(), centre - b.y * sz * 0.5), Vector3(rad2, sz, 0.0), tile)
	var along_x := sx >= sy
	var axis := (b.x if along_x else -b.z)
	var flat := Vector3(axis.x, 0.0, axis.z)
	if flat.length_squared() < 1e-8: flat = Vector3.RIGHT
	flat = flat.normalized()
	var bb2 := Basis(); bb2.x = flat; bb2.y = Vector3.UP; bb2.z = flat.cross(Vector3.UP)
	return solids.later("wall" if k == "wall" else "rail", Transform3D(bb2, centre), Vector3(sx if along_x else sy, sz, sy if along_x else sx), tile)
## Baked causeway parapet: one mesh, not instances. Only the high rim, and never a tight pier cluster. A deck that fills a cell is skipped.
static func _bridges(root: Node, tile, origin: Vector3, solids) -> int:
	var n := 0
	for mi in root.find_children("bridges", "MeshInstance3D", true, false): n += _bridge_mesh(mi, tile, origin, solids)
	return n
static func _bridge_mesh(mi: MeshInstance3D, tile, origin: Vector3, solids) -> int:
	var mesh: Mesh = mi.mesh
	if mesh == null: return 0
	var xf := mi.global_transform; xf.origin += origin
	var raw: Array = []; var maxy := -1e20
	for s in mesh.get_surface_count():
		var arr: Array = mesh.surface_get_arrays(s)
		if arr.is_empty() or not (arr[0] is PackedVector3Array): continue
		var v: PackedVector3Array = arr[0]; var step := maxi(1, int(ceil(float(v.size()) / 800.0)))
		for i in range(0, v.size(), step):
			var w: Vector3 = xf * v[i]; maxy = maxf(maxy, w.y); raw.append(w)
			if raw.size() > 2400: break
	if raw.size() < 8: return 0
	var bins := {}; var minx := 1e20; var maxx := -1e20; var minz := 1e20; var maxz := -1e20
	for p: Vector3 in raw:
		if p.y < maxy - 1.05: continue
		minx = minf(minx, p.x); maxx = maxf(maxx, p.x); minz = minf(minz, p.z); maxz = maxf(maxz, p.z)
		var k := Vector2i(floori(p.x / 3.0), floori(p.z / 3.0)); var b = bins.get(k)
		if b == null: bins[k] = [p, 1]
		else: b[0] += p; b[1] += 1
	if bins.size() < 2 or (maxx - minx < 8.0 and maxz - minz < 8.0): return 0
	var cents := {}
	for k in bins: cents[k] = (bins[k][0] as Vector3) / float(bins[k][1])
	var n := 0
	for k in cents:
		if n >= 80: break
		var cell := k as Vector2i
		var nbr := 0
		for ox in [-1, 0, 1]:
			for oz in [-1, 0, 1]:
				if not (ox == 0 and oz == 0) and cents.has(cell + Vector2i(ox, oz)): nbr += 1
		if nbr > 3: continue
		var p: Vector3 = cents[k]
		for ox in [0, 1]:
			for oz in [-1, 0, 1]:
				if ox == 0 and oz <= 0: continue
				var k2 := cell + Vector2i(ox, oz)
				if not cents.has(k2): continue
				var q: Vector3 = cents[k2]
				if absf(p.y - q.y) > 0.5: continue
				var d := Vector2(q.x - p.x, q.z - p.z); var L := d.length()
				if L < 0.6 or L > 4.2: continue
				var flat := Vector3(d.x, 0.0, d.y) / L
				var bb := Basis(); bb.x = flat; bb.y = Vector3.UP; bb.z = flat.cross(Vector3.UP)
				solids.later("wall", Transform3D(bb, (p + q) * 0.5), Vector3(L, 1.0, 0.4), tile)
				n += 1
				if n >= 80: return n
	return n
