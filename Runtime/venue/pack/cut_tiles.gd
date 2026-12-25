extends SceneTree
## Opens house walls where hero shops stand, in packed tiles (user://worlds/<slug>), and installs shops.json there.
##   godot --headless --path Runtime/app -s <abs>/cut_tiles.gd -- <slug> <cache/venue>
## Original tiles are kept once as *.uncut; run again after every pack of the world. Works on level 0 and 1 (to 620 m).
var cat := {}
func _init() -> void: _run.call_deferred()
func _run() -> void:
	var a := OS.get_cmdline_user_args(); var slug := a[0]; var dir := "user://worlds/" + slug + "/"; cat = JSON.parse_string(FileAccess.get_file_as_string(a[1] + "/build/stores/catalogue.json")).shops
	var plan: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(a[1] + "/shops/" + slug + ".json")); var world: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(dir + "world.json")); var size := float(world.tile_size)
	var by := {}
	for s: Dictionary in plan.shops:
		var c: Dictionary = cat[s.kind]; s.x = s.at[0]; s.y = s.at[1]; s.z = s.at[2]; var r := maxf(c.width, c.depth) + 2.0
		for j in range(floori((s.z - r) / size), floori((s.z + r) / size) + 1): for i in range(floori((s.x - r) / size), floori((s.x + r) / size) + 1): by.get_or_add(Vector2i(i, j), []).append(s)
	var cut := 0; var tris := 0; var open := {}
	for t: Dictionary in world.tiles:
		var k := Vector2i(int(t.x), int(t.y)); if not by.has(k): continue
		for l in mini(2, t.lods.size()):
			var p: String = dir + t.lods[l].file; var keep := p + ".uncut"; var mark := p + ".cut"; var stamp := str(FileAccess.get_modified_time(p))
			if not FileAccess.file_exists(mark) or FileAccess.get_file_as_string(mark) != stamp: DirAccess.copy_absolute(p, keep)       # a fresh tile
			DirAccess.copy_absolute(keep, p + ".tmp.scn"); var root: Node = (ResourceLoader.load(p + ".tmp.scn", "", ResourceLoader.CACHE_MODE_IGNORE) as PackedScene).instantiate()
			for m: Node in root.find_children("*", "MeshInstance3D", true, false):
				if m.name == "ground": continue
				var n := _open(m, by[k], Vector3(k.x * size, 0, k.y * size)); tris += n
				if n > 0 and l == 0: for s: Dictionary in by[k]: open[s.house] = true
			for n: Node in root.find_children("*", "", true, false): n.owner = root
			var ps := PackedScene.new(); ps.pack(root); ResourceSaver.save(ps, p, ResourceSaver.FLAG_COMPRESS); root.free(); DirAccess.remove_absolute(p + ".tmp.scn"); cut += 1
			var f := FileAccess.open(mark, FileAccess.WRITE); f.store_string(str(FileAccess.get_modified_time(p))); f.close()
	var g := FileAccess.open(dir + "shops.json", FileAccess.WRITE); g.store_string(JSON.stringify({"schema": plan.schema, "shops": plan.shops.filter(func(s: Dictionary) -> bool: return open.has(s.house)).map(func(s: Dictionary) -> Dictionary: return {"kind": s.kind, "x": s.x, "y": s.y, "z": s.z, "yaw": s.yaw, "storey": s.storey, "street": s.street})})); g.close()
	print("opened ", open.size(), " of ", plan.shops.size(), " fronts in ", cut, " tile files, ", tris, " triangles cut"); quit()

## Takes out what lies in the box of each shop: from 1.7 m before the front (awnings, sills) to the back of the room. Returns the triangles touched.
func _open(m: MeshInstance3D, shops: Array, corner: Vector3) -> int:
	var src: ArrayMesh = m.mesh; var out := ArrayMesh.new(); var touched := 0; var boxes := []
	for s: Dictionary in shops:
		var c: Dictionary = cat[s.kind]; var x := Transform3D(Basis(Vector3.UP, s.yaw), Vector3(s.x, s.y, s.z) - corner - m.position).affine_inverse()
		boxes.append([x, Vector3(-c.width * 0.5 + 0.01, -0.35, -c.depth - 0.1), Vector3(c.width * 0.5 - 0.01, c.top - 0.03, 1.7)])
	for i in src.get_surface_count():
		var a := src.surface_get_arrays(i); var v: PackedVector3Array = a[Mesh.ARRAY_VERTEX]; var idx: PackedInt32Array = a[Mesh.ARRAY_INDEX]; var fmt := src.surface_get_format(i); var hit := false
		if idx.is_empty(): idx = PackedInt32Array(range(v.size()))
		for b: Array in boxes:
			var q: PackedVector3Array = (b[0] as Transform3D) * v; var lo: Vector3 = b[1]; var hi: Vector3 = b[2]; var side := PackedByteArray(); side.resize(q.size())
			for k in q.size():
				var p := q[k]; side[k] = (1 if p.x < lo.x else 0) | (2 if p.x > hi.x else 0) | (4 if p.y < lo.y else 0) | (8 if p.y > hi.y else 0) | (16 if p.z < lo.z else 0) | (32 if p.z > hi.z else 0)
			var keep := PackedInt32Array(); var n := idx.size()
			for t in range(0, n, 3):
				var i0 := idx[t]; var i1 := idx[t + 1]; var i2 := idx[t + 2]
				if side[i0] & side[i1] & side[i2]: keep.append(i0); keep.append(i1); keep.append(i2); continue
				touched += 1; hit = true
				# the triangle minus the box: cut off what lies outside each of its six planes, one after the other
				var poly := [i0, i1, i2]
				for pl in 6:
					if poly.size() < 3: break
					var axis := pl / 2; var up := pl % 2 == 1; var lim: float = hi[axis] if up else lo[axis]; var outer := []; var inner := []; var z := poly.size()
					for e in z:
						var g: int = poly[e]; var h: int = poly[(e + 1) % z]; var dg: float = (q[g][axis] - lim) * (1.0 if up else -1.0); var dh: float = (q[h][axis] - lim) * (1.0 if up else -1.0)
						if dg >= 0.0: outer.append(g)
						if dg <= 0.0: inner.append(g)
						if dg * dh < 0.0: var w := _mix(a, g, h, dg / (dg - dh)); q.append(q[g].lerp(q[h], dg / (dg - dh))); outer.append(w); inner.append(w)
					for e in range(1, outer.size() - 1): keep.append(outer[0]); keep.append(outer[e]); keep.append(outer[e + 1])
					poly = inner
			idx = keep; v = a[Mesh.ARRAY_VERTEX]
		if hit: a[Mesh.ARRAY_INDEX] = idx
		if idx.is_empty(): continue
		out.add_surface_from_arrays(src.surface_get_primitive_type(i), a, [], {}, fmt & ~((1 << Mesh.ARRAY_FORMAT_CUSTOM_BASE) - 1) & ~Mesh.ARRAY_FLAG_COMPRESS_ATTRIBUTES | _custom(fmt)) if hit else out.add_surface_from_arrays(src.surface_get_primitive_type(i), a, [], _lods(src, i), _custom(fmt))
		out.surface_set_material(out.get_surface_count() - 1, src.surface_get_material(i))
	if touched > 0: m.mesh = out
	return touched

func _custom(fmt: int) -> int: return fmt & (0xFFF << Mesh.ARRAY_FORMAT_CUSTOM_BASE)
func _lods(_m: ArrayMesh, _i: int) -> Dictionary: return {}

## New vertex on the edge g-h in every array of the surface.
func _mix(a: Array, g: int, h: int, f: float) -> int:
	var n: int = a[Mesh.ARRAY_VERTEX].size()
	for k in Mesh.ARRAY_INDEX:
		var x: Variant = a[k]; if x == null: continue
		var w: int = x.size() / n
		for e in w: x.append(lerp(x[g * w + e], x[h * w + e], f) if not x is PackedByteArray else int(lerpf(x[g * w + e], x[h * w + e], f)))
		a[k] = x
	return n
