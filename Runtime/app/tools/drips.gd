extends SceneTree
## Finds every loose lower edge of an awning or umbrella in a packed city, so that rain can drip from it (core/fall.gd). Reading meshes back while driving would stop the picture; so it is done once:
##   godot --headless --path Runtime/app -s tools/drips.gd -- [user://worlds/miami [out file]]         after every pack; writes drips.bin beside world.json (about 50 bytes an edge). Without that file nothing drips.
const SURFACES := ["awning", "cloth"]
func _init() -> void:
	var a := OS.get_cmdline_user_args(); var dir: String = a[0] if a.size() else "user://worlds/miami"; var j: Variant = JSON.parse_string(FileAccess.get_file_as_string(dir.path_join("world.json")))
	if not j is Dictionary: print("drips: no world in ", dir); quit(2); return
	var all := PackedFloat32Array(); var tiles := 0
	for t: Dictionary in j.tiles:
		var file: String = dir.path_join(t.lods[0].file); var p := load(file) as PackedScene
		if p == null: print("drips: cannot read ", file); continue
		var n := p.instantiate(); var got := of(n); n.free(); tiles += 1; var o := Vector3(float(t.x) * float(j.tile_size), 0, float(t.y) * float(j.tile_size))
		for e: Array in got: var q: Vector3 = e[0] + o; var r: Vector3 = e[1] + o; all.append_array([q.x, q.y, q.z, r.x, r.y, r.z])
	var f := FileAccess.open(a[1] if a.size() > 1 else dir.path_join("drips.bin"), FileAccess.WRITE); f.store_32(0x31445039); f.store_32(all.size() / 6); f.store_buffer(all.to_byte_array()); f.close()
	print("drips: %d edges in %d tiles" % [all.size() / 6, tiles]); quit(0)

## Edges [from, to] in the space of the tile.
static func of(tile: Node) -> Array:
	var out := []; var todo := [[tile, Transform3D.IDENTITY]]
	while not todo.is_empty():
		var q: Array = todo.pop_back(); var n: Node = q[0]; var at: Transform3D = q[1]
		if n is Node3D and n != tile: at = at * (n as Node3D).transform
		for c in n.get_children(): todo.append([c, at])
		var m: Mesh = (n as MeshInstance3D).mesh if n is MeshInstance3D else null
		if m == null: continue
		for i in m.get_surface_count():
			var mat: Material = (n as MeshInstance3D).get_active_material(i); var tag := String(n.name).to_lower() + " " + (mat.resource_path.get_file().to_lower() + " " + mat.resource_name.to_lower() if mat else "") + (" " + (mat as ShaderMaterial).shader.resource_path.get_file().to_lower() if mat is ShaderMaterial and (mat as ShaderMaterial).shader else "")
			if SURFACES.any(func(s: String) -> bool: return s in tag): for e: Array in rims(m.surface_get_arrays(i)): out.append([at * (e[0] as Vector3), at * (e[1] as Vector3)])
	return out

## The rims water runs to: sides of only one triangle that lie about level, with their triangle above them. Short ones (scallops) are joined to straight runs.
static func rims(a: Array) -> Array:
	var v: PackedVector3Array = a[Mesh.ARRAY_VERTEX]; var ix: PackedInt32Array = a[Mesh.ARRAY_INDEX] if a[Mesh.ARRAY_INDEX] else PackedInt32Array(range(v.size())); var sides := {}
	var key := func(p: Vector3) -> Vector3i: return Vector3i((p * 200.0).round())
	for t in range(0, ix.size() - 2, 3):
		for k in 3:
			var p := v[ix[t + k]]; var q := v[ix[t + (k + 1) % 3]]; var r := v[ix[t + (k + 2) % 3]]; var ka: Vector3i = key.call(p); var kb: Vector3i = key.call(q); if ka == kb: continue
			var id := [ka, kb] if ka < kb else [kb, ka]
			if sides.has(id): sides[id] = null
			else: sides[id] = [p, q] if absf(p.y - q.y) < 0.09 and r.y > maxf(p.y, q.y) + 0.04 and absf(p.y - q.y) < 0.6 * p.distance_to(q) else null
	var next := {}; var runs := []
	for s: Variant in sides.values():
		if s == null: continue
		for k in 2: next.get_or_add(key.call(s[k]), []).append(s)
	var used := {}
	for s: Variant in sides.values():
		if s == null or used.has(s): continue
		used[s] = true; var ends: Array[Vector3] = [s[0], s[1]]; var d: Vector3 = ((ends[1] - ends[0]) * Vector3(1, 0, 1)).normalized()
		for k in 2:
			var going := true
			while going:
				going = false
				for o: Array in next.get(key.call(ends[k]), []):
					if used.has(o): continue
					var far: Vector3 = o[1] if (o[0] as Vector3).distance_to(ends[k]) < 0.011 else o[0]; var w: Vector3 = ((far - ends[k]) * Vector3(1, 0, 1)).normalized()
					if w.dot(d if k == 1 else -d) > 0.97 and (far - ends[1 - k]).length() < 9.0: ends[k] = far; used[o] = true; going = true; break
		if ends[0].distance_to(ends[1]) > 0.45: runs.append(ends)
	return runs
