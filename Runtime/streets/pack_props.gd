extends RefCounted
## Hook for rt/worldgen's pack.gd: street materials and furniture as shared resources. Called as materials(pack) after the factory's own materials.
## Reads res files made by Runtime/streets/prepare.sh; writes <out>/shared/st_*.res, prop_st_<asset>_<lod>.res and replaces asphalt, paint, pavement, kerb, gutter.
var src := ""; var pack
func materials(p) -> void:
	pack = p; src = OS.get_environment("P992_STREETS"); if src == "": src = (get_script() as Script).resource_path.get_base_dir().path_join("godot/streets")
	var cfg: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(src.path_join("regions.json"))); var R: Dictionary = cfg.get(p.slug, cfg["miami"]); var tex := {}
	for t in ["road_ah", "road_nra", "pave_ah", "pave_nra", "macro_ah", "wear", "signs"]:
		var q: String = p.out.path_join("shared/st_%s.res" % t); DirAccess.copy_absolute(ProjectSettings.globalize_path(src.path_join("gen/%s.res" % t)), ProjectSettings.globalize_path(q)); var r: Texture = load(q) # copied, never re-saved: --headless would write empty arrays
		tex[t + ("_tex" if t in ["wear", "signs"] else "")] = r
	var old := {}
	for n in ["asphalt", "paint", "pavement", "kerb", "gutter"]: old[n] = p.mats.get(n)
	_mat("asphalt", "road_wg", tex, R.road, {}); _mat("paint", "paint_wg", tex, R.road, {}); p.mats.paint.render_priority = 1; p._keep("paint", p.mats.paint)
	_mat("pavement", "pave_wg", tex, R.pave, {"surface": 1}); _mat("kerb", "pave_wg", tex, R.pave, {"surface": 0}); _mat("gutter", "pave_wg", tex, R.pave, {"surface": 4, "kerb_albedo": R.road.concrete})
	var rects: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(src.path_join("gen/signs.json"))); var b: Array[Vector4] = []
	for i in 16: var u: Array = rects["blade_%02d" % i]["uv"]; b.append(Vector4(u[0], u[1], u[2], u[3]))
	_mat("st_furniture", "furniture", tex, {}, {"blades": b}); _mat("st_pane", "pane", tex, {}, {})
	var info: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(src.path_join("gen/furniture.json"))); var n := 0
	for a: String in info:
		var d := GLTFDocument.new(); var st := GLTFState.new(); if d.append_from_file(src.path_join("gen/furniture/%s.glb" % a), st) != OK: continue
		var root := d.generate_scene(st); var L := [ArrayMesh.new(), ArrayMesh.new(), ArrayMesh.new()]
		for m in root.get_children():
			var im = m.mesh; if im is ImporterMesh: im = im.get_mesh()
			var nm := String(m.name); var lod := int(nm.get_slice("_LOD", 1).left(1)); var t: ArrayMesh = L[lod]
			var arr: Array = im.surface_get_arrays(0); for k in [Mesh.ARRAY_TANGENT, Mesh.ARRAY_CUSTOM0, Mesh.ARRAY_CUSTOM1]: arr[k] = null
			t.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arr); t.surface_set_material(t.get_surface_count() - 1, p.mats["st_pane" if nm.ends_with("_pane") else "st_furniture"])
		for i in 3: ResourceSaver.save(L[i], p.out.path_join("shared/prop_st_%s_%d.res" % [a, i]), ResourceSaver.FLAG_COMPRESS)
		root.free(); n += 1
	print("streets: materials for ", p.slug, ", ", n, " furniture assets")
func _code(f: String) -> String:
	var s := FileAccess.get_file_as_string(src.path_join(f))
	while "#include \"" in s: var i := s.find("#include \""); var e := s.find("\"", i + 10); s = s.left(i) + FileAccess.get_file_as_string(src.path_join(s.substr(i + 10, e - i - 10).get_file())) + s.substr(e + 1)
	return s
func _mat(name: String, shader: String, tex: Dictionary, a: Dictionary, b: Dictionary) -> void:
	var sh := Shader.new(); sh.code = _code(shader + ".gdshader"); var q: String = pack.out.path_join("shared/st_%s_shader.res" % shader); ResourceSaver.save(sh, q); sh.take_over_path(q)
	var m := ShaderMaterial.new(); m.shader = sh; var u := {}; for x in sh.get_shader_uniform_list(): u[x.name] = x.type
	for t in tex: if u.has(t): m.set_shader_parameter(t, tex[t])
	for d in [a, b]:
		for k in d:
			if not u.has(k): continue
			var v = d[k]
			if v is Array and not v[0] is Vector4: v = Color(v[0], v[1], v[2]) if u[k] == TYPE_COLOR else Vector3i(v[0], v[1], v[2]) if u[k] == TYPE_VECTOR3I else Vector2(v[0], v[1]) if v.size() == 2 else Vector3(v[0], v[1], v[2]) if v.size() == 3 else Vector4(v[0], v[1], v[2], v[3])
			m.set_shader_parameter(k, v)
	pack._keep(name, m)

const CELL := 64.0
## One tile's rows of one asset. Level 0 tiles: 64 m cells with three detail levels by distance; level 1 and 2 tiles: one batch at the lowest level.
func instances(p, root: Node3D, k: String, rows: Array, level: int) -> int:
	var a := k.substr(3).left(-2); var L := []
	for i in 3: L.append(load(p.out.path_join("shared/prop_st_%s_%d.res" % [a, i])))
	if L[0] == null: return 0
	if info.is_empty(): info = JSON.parse_string(FileAccess.get_file_as_string((get_script() as Script).resource_path.get_base_dir().path_join("furniture.json")))
	if level < 2 and info[a].get("lamps", []).size() > 0: _lamps(root, a, rows)
	if level > 0: _batch(root, k, L[2], rows, 0.0, 0.0, false); return rows.size() * 64
	var bins := {}
	for r: Array in rows:
		var c := Vector2i(int(r[0] / CELL), int(r[2] / CELL))
		if not bins.has(c): bins[c] = []
		bins[c].append(r)
	var size: float = Vector3(info[a].max[0] - info[a].min[0], info[a].max[1] - info[a].min[1], info[a].max[2] - info[a].min[2]).length()
	var e := [clampf(size * 8.0, 14.0, 34.0) + CELL * 0.7, clampf(size * 22.0, 40.0, 110.0) + CELL * 0.7, 0.0]; var small := size < 0.4
	for c: Vector2i in bins:
		var tag := "%s_%d_%d_" % [a, c.x, c.y]
		_batch(root, tag + "0", L[0], bins[c], 0.0, e[0], true); if small: continue
		_batch(root, tag + "1", L[1], bins[c], e[0], e[1], true); _batch(root, tag + "2", L[2], bins[c], e[1], 0.0 if size > 1.5 else 200.0, size > 3.0)
	return rows.size() * 64 * 3
var info := {}
func _batch(root: Node3D, n: String, mesh: Mesh, rows: Array, from: float, to: float, shadow: bool) -> void:
	var mm := MultiMesh.new(); mm.transform_format = MultiMesh.TRANSFORM_3D; mm.use_custom_data = true; mm.mesh = mesh; mm.instance_count = rows.size(); var mid := Vector3.ZERO
	for r: Array in rows: mid += Vector3(r[0], r[1], r[2]) / rows.size()
	for i in rows.size():
		var r: Array = rows[i]; mm.set_instance_transform(i, Transform3D(Basis.from_euler(Vector3(r[9], r[3], r[10])).scaled(Vector3.ONE * float(r[4])), Vector3(r[0], r[1], r[2]) - mid)); mm.set_instance_custom_data(i, Color(r[5], r[6], r[7], r[8]))
	var m := MultiMeshInstance3D.new(); m.name = n; m.multimesh = mm; m.position = mid; m.visibility_range_begin = from; m.visibility_range_end = to
	m.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON if shadow else GeometryInstance3D.SHADOW_CASTING_SETTING_OFF; root.add_child(m); m.owner = root

## Lamp heads for the light track: group p992_lamps, meta lamps = Array[Transform3D] (-Y down), meta kind.
func _lamps(root: Node3D, a: String, rows: Array) -> void:
	var L: Array[Transform3D] = []
	for r: Array in rows:
		var t := Transform3D(Basis.from_euler(Vector3(r[9], r[3], r[10])), Vector3(r[0], r[1], r[2]))
		for h: Array in info[a].lamps: L.append(Transform3D(t.basis, t * Vector3(h[0], h[2], -h[1])))
	var n := Node3D.new(); n.name = a + "_heads"; n.set_meta("lamps", L); n.set_meta("kind", "led_warm" if a in ["lamp_acorn", "lamp_lantern"] else "led"); n.add_to_group("p992_lamps", true); root.add_child(n); n.owner = root
