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
