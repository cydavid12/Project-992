extends SceneTree
## Facade pack: cache/facades/<slug>/*.glb + *.json -> <out>/<slug>/facades/*.scn, and each building added to worldgen's packed tile scenes
## as child "fx_<id8>" at every level of detail. Run after worldgen's pack; safe to run again.
##   godot --headless --path Runtime/app --script <abs>/pack.gd -- <slug> [cache/facades] [out, default user://worlds] [--mats: shaders and materials alone, half a minute]
var slug := ""; var src := ""; var out := ""; var here := ""; var scans := ""; var mats := {}; var objs := {}; var obj_bytes := {}; var _png := {}

func _init() -> void:
	var a := OS.get_cmdline_user_args(); var only := a.has("--mats"); if only: a.remove_at(a.find("--mats"))
	slug = a[0]; here = (get_script() as Script).resource_path.get_base_dir()
	var top := here.path_join("../../..").simplify_path()
	src = (a[1] if a.size() > 1 else top.path_join("cache/facades")).path_join(slug); out = (a[2] if a.size() > 2 else "user://worlds").path_join(slug)
	scans = top.path_join("cache/scans/out"); DirAccess.make_dir_recursive_absolute(out.path_join("facades"))
	_materials()
	if only: print("facades: materials alone packed"); quit(); return
	var wj := out.path_join("world.json"); var world: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(wj)); var n := 0; var infos: Array = []
	for f in DirAccess.get_files_at(src):
		if not f.ends_with(".json"): continue
		var info: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(src.path_join(f)))
		infos.append([info, _building(info)]); n += 1
	_inject_all(infos, world); _neon_light()
	var w := FileAccess.open(wj, FileAccess.WRITE); w.store_string(JSON.stringify(world)); w.close()
	print("facades packed: ", n, " buildings, ", objs.size(), " kinds of scanned objects")
	quit()

## What the signs throw on the ground (fx/neon.py bake): the pictures go beside the fronts, neon_city.gd reads them.
func _neon_light() -> void:
	var to := out.path_join("facades/neon"); DirAccess.make_dir_recursive_absolute(to)
	for f in DirAccess.get_files_at(to): DirAccess.remove_absolute(to.path_join(f))
	for f in DirAccess.get_files_at(src.path_join("neon")): DirAccess.copy_absolute(src.path_join("neon").path_join(f), to.path_join(f))

## The three strongest signs and the tubes under the eyebrows, for the wall (stucco.gdshader).
func _lit(mi: MeshInstance3D, info: Dictionary) -> void:
	var q: Array = info.get("wall_lamps", []); var e: Array = info.get("edges", [])
	for i in 7: if q.size() >= 28: mi.set_instance_shader_parameter("sign_%d" % i, Vector4(q[i * 4], q[i * 4 + 1], q[i * 4 + 2], q[i * 4 + 3]))
	for i in 2: if e.size() >= 8: mi.set_instance_shader_parameter("edge_%d" % i, Vector4(e[i * 4], e[i * 4 + 1], e[i * 4 + 2], e[i * 4 + 3]))

## A shader with its includes written into it: the packed city lies outside res://.
func _text(f: String) -> String:
	var t := FileAccess.get_file_as_string(here.path_join(f))
	for i: String in ["neon_on", "sign_light"]: t = t.replace("#include \"%s.gdshaderinc\"" % i, FileAccess.get_file_as_string(here.path_join("shaders/%s.gdshaderinc" % i)))
	return t.replace("#include \"neon_light.gdshaderinc\"", FileAccess.get_file_as_string(here.path_join("neon/neon_light.gdshaderinc")))

func _keep(r: Resource, n: String) -> void:
	var p := out.path_join("facades/%s.res" % n); ResourceSaver.save(r, p, ResourceSaver.FLAG_COMPRESS); r.take_over_path(p)

func _materials() -> void:
	var sh := {}
	for n in ["stucco", "window", "solid", "terrazzo", "cloth", "leaf", "neon", "tube", "glow", "lamp", "shade", "bulb", "tower_face", "tower_rail", "tower_solid", "coast", "vitrine", "rail"]:
		var s := Shader.new(); s.code = _text("shaders/%s.gdshader" % n); _keep(s, "s_" + n); sh[n] = s
	var tex := func(n: String) -> Texture2D: return load(out.path_join("shared/%s.res" % n))
	var noise: Texture2D = tex.call("noise_a")
	var im := Image.load_from_file(src.path_join("signs.png")); im.convert(Image.FORMAT_RG8); im.generate_mipmaps(); im.compress(Image.COMPRESS_S3TC, Image.COMPRESS_SOURCE_GENERIC); var signs := ImageTexture.create_from_image(im); _keep(signs, "t_signs")
	var skins: Texture2DArray = load(out.path_join("shared/walls_p.res"))
	var defs := {"stucco": ["stucco", {"p_t": skins, "g_t": tex.call("grime_a")}], "window": ["window", {}],
		"metal": ["solid", {"rough": 0.5, "metal": 0.0}], "chrome": ["solid", {"rough": 0.2, "metal": 1.0, "dirt": 0.1}], "solid_matt": ["solid", {"rough": 0.85, "metal": 0.0}],
		"roofing": ["solid", {"rough": 0.95, "metal": 0.0, "dirt": 0.9}], "terrazzo": ["terrazzo", {}], "cloth": ["cloth", {}], "leaf": ["leaf", {}],
		"neon": ["neon", {"sign_t": signs, "v_scale": 8192.0 / float(im.get_height())}], "tube": ["tube", {}], "bulb": ["bulb", {}], "glow": ["glow", {}], "lamp": ["lamp", {}], "shade": ["shade", {}],
		"tower_face": ["tower_face", {"p_t": skins}], "tower_rail": ["tower_rail", {}], "tower_solid": ["tower_solid", {"p_t": skins}],
		"coast": ["coast", {"p_t": skins}], "vitrine": ["vitrine", {}], "rail": ["rail", {}]}      # Mid-Beach (fx/coast.py)
	if FileAccess.file_exists(src.path_join("tower_rows.bin")):      # downtown's kinds of walls: 8 texels a row, 8 rows side by side (places/tower.py)
		var rb := FileAccess.get_file_as_bytes(src.path_join("tower_rows.bin")); var rt := ImageTexture.create_from_image(Image.create_from_data(64, rb.size() / 1024, false, Image.FORMAT_RGBAF, rb)); _keep(rt, "t_tower_rows"); defs["tower_face"][1]["row_t"] = rt
	for n: String in defs:
		var m := ShaderMaterial.new(); m.shader = sh[defs[n][0]]; m.resource_name = n
		if not defs[n][0] in ["neon", "tube", "glow", "lamp", "shade", "bulb", "tower_rail", "rail"]: m.set_shader_parameter("noise_t", noise)
		for k: String in defs[n][1]: m.set_shader_parameter(k, defs[n][1][k])
		if n == "glow": m.render_priority = 2
		if n == "neon": m.render_priority = 3
		if n == "tube": m.render_priority = 4
		if n == "bulb": m.render_priority = 3
		if n == "shade": m.render_priority = 1
		_keep(m, "m_" + n); mats[n] = m

func _glb(path: String) -> Array:
	var d := GLTFDocument.new(); var st := GLTFState.new(); var r: Array = []
	if d.append_from_file(path, st) != OK: push_error("cannot read " + path); return r
	var root := d.generate_scene(st)
	for n: Node in root.find_children("*", "MeshInstance3D", true, false): r.append([String(n.name), (n as MeshInstance3D).mesh, (n as Node3D).transform])
	for n: Node in root.find_children("*", "ImporterMeshInstance3D", true, false): r.append([String(n.name), n.get("mesh").get_mesh(), (n as Node3D).transform])
	root.free(); return r

func _object(n: String) -> PackedScene:
	if objs.has(n): return objs[n]
	var p := scans.path_join(n).path_join(n + ".glb"); objs[n] = null
	if not FileAccess.file_exists(p): push_warning("scan missing, left out: " + n); return null
	var root := Node3D.new(); root.name = n; var far := [12.0, 30.0, 70.0, 150.0]; var size := 1.0; var bytes := 0
	for g: Array in _glb(p):
		var nm: String = g[0]
		if not nm.begins_with("LOD"): continue
		var k := int(nm.substr(3, 1)); var mesh: Mesh = g[1]
		if k == 0: size = maxf(mesh.get_aabb().get_longest_axis_size(), 0.7)
		var mi := MeshInstance3D.new(); mi.name = nm; mi.mesh = mesh; mi.transform = g[2]
		mi.visibility_range_begin = 0.0 if k == 0 else far[k - 1] * size; mi.visibility_range_end = far[k] * size
		if n.begins_with("palm"):      # scanned fronds come out near black beside white stucco: let light through them and lift them a little
			for i in mesh.get_surface_count():
				var bm := mesh.surface_get_material(i) as BaseMaterial3D
				if bm != null and bm.transparency != BaseMaterial3D.TRANSPARENCY_DISABLED:
					bm.albedo_color = Color(1.5, 1.5, 1.4); bm.backlight_enabled = true; bm.backlight = Color(0.38, 0.45, 0.16); bm.cull_mode = BaseMaterial3D.CULL_DISABLED
		var png := scans.path_join(n).path_join("t_albedo_far.png" if k >= 2 else "t_albedo.png")      # KTX2 colour comes out of Godot 4.8 decoded twice (too dark): take the PNG
		if FileAccess.file_exists(png):
			if not _png.has(png):
				var im := Image.load_from_file(png); im.generate_mipmaps(); im.compress(Image.COMPRESS_BPTC, Image.COMPRESS_SOURCE_SRGB); _png[png] = ImageTexture.create_from_image(im)
			for i in mesh.get_surface_count():
				var sm := mesh.surface_get_material(i) as BaseMaterial3D
				if sm != null: sm.albedo_texture = _png[png]
		mi.gi_mode = GeometryInstance3D.GI_MODE_DYNAMIC; root.add_child(mi); mi.owner = root; bytes += mesh.get_faces().size() * 16
	var ps := PackedScene.new(); ps.pack(root); var f := out.path_join("facades/o_%s.scn" % n); ResourceSaver.save(ps, f, ResourceSaver.FLAG_COMPRESS); root.free()
	objs[n] = load(f); obj_bytes[n] = bytes + 6000000; return objs[n]

func _building(info: Dictionary) -> Array:
	var bytes: Array = []; var id: String = info.id
	for lod in 4:
		var root := Node3D.new(); root.name = "fx_" + id.left(8); var b := 0
		for g: Array in _glb(src.path_join("%s_lod%d.glb" % [id, lod])):
			var mesh: ArrayMesh = g[1]
			for i in mesh.get_surface_count():
				var nm := mesh.surface_get_material(i).resource_name
				if mats.has(nm): mesh.surface_set_material(i, mats[nm])
				else: push_error("no material " + nm)
				b += mesh.surface_get_array_len(i) * 56 + mesh.surface_get_array_index_len(i) * 4
			var mi := MeshInstance3D.new(); mi.name = "b"; mi.mesh = mesh; mi.gi_mode = GeometryInstance3D.GI_MODE_STATIC
			var fl: Array = info.flood; var fg: Array = info.flood_geo
			mi.set_instance_shader_parameter("flood", Vector4(fl[0], fl[1], fl[2], fl[3])); mi.set_instance_shader_parameter("flood_geo", Vector4(fg[0], fg[1], fg[2], fg[3]))
			var cv: Array = info.get("cover", [0, 0, 0, 0]); mi.set_instance_shader_parameter("cover", Vector4(cv[0], cv[1], cv[2], cv[3])); _lit(mi, info)
			root.add_child(mi); mi.owner = root
			if lod == 0 and mi.name == "b" and root.get_child_count() == 1:      # small parts: drawn only near the car (contract: full detail to 30 m, detailed to 100 m)
				pass
		if lod == 0 and int(info.get("near", 1)) > 0: _near(root, info)
		if lod <= 1:
			for o: Array in info.objects:
				if lod == 1 and not String(o[0]).begins_with("palm"): continue      # only trees are kept past the first level
				var ps := _object(o[0])
				if ps == null: continue
				var n: Node3D = ps.instantiate(); n.position = Vector3(o[1], o[2], o[3]); n.rotation.y = o[4]; n.scale = Vector3.ONE * float(o[5]); root.add_child(n); n.owner = root
		var sc := PackedScene.new(); sc.pack(root); ResourceSaver.save(sc, out.path_join("facades/%s_lod%d.scn" % [id, lod]), ResourceSaver.FLAG_COMPRESS); root.free(); bytes.append(b)
	return bytes

func _near(root: Node3D, info: Dictionary) -> void:
	for g: Array in _glb(src.path_join(String(info.id) + "_near.glb")):
		var mesh: ArrayMesh = g[1]
		for i in mesh.get_surface_count():
			var nm := mesh.surface_get_material(i).resource_name
			if mats.has(nm): mesh.surface_set_material(i, mats[nm])
		var mi := MeshInstance3D.new(); mi.name = "near"; mi.mesh = mesh; mi.gi_mode = GeometryInstance3D.GI_MODE_STATIC
		mi.visibility_range_end = 85.0; mi.visibility_range_end_margin = 12.0; mi.visibility_range_fade_mode = GeometryInstance3D.VISIBILITY_RANGE_FADE_SELF
		var fl: Array = info.flood; var fg: Array = info.flood_geo; var cv: Array = info.get("cover", [0, 0, 0, 0])
		mi.set_instance_shader_parameter("flood", Vector4(fl[0], fl[1], fl[2], fl[3])); mi.set_instance_shader_parameter("flood_geo", Vector4(fg[0], fg[1], fg[2], fg[3])); mi.set_instance_shader_parameter("cover", Vector4(cv[0], cv[1], cv[2], cv[3])); _lit(mi, info)
		root.add_child(mi); mi.owner = root

func _inject_all(infos: Array, world: Dictionary) -> void:
	var by := {}; var ts := float(world.tile_size)
	for e: Array in infos:
		var k := Vector2i(int(e[0].tile[0]), int(e[0].tile[1]))
		if not by.has(k): by[k] = []
		by[k].append(e)
	for w: Dictionary in world.tiles:      # tiles that hold only fronts of an earlier build: cleared as well
		var k := Vector2i(int(w.x), int(w.y))
		for l: Dictionary in w.lods:
			if not by.has(k) and not (l.get("fx", {}) as Dictionary).is_empty(): by[k] = []
	for k: Vector2i in by:
		for lod in 4:
			var f := out.path_join("tile_%d_%d_lod%d.scn" % [k.x, k.y, lod])
			if not FileAccess.file_exists(f): continue
			var t: Node3D = (ResourceLoader.load(f, "", ResourceLoader.CACHE_MODE_IGNORE) as PackedScene).instantiate(); var fx := {}
			for c in t.get_children():
				if String(c.name).begins_with("fx_"): t.remove_child(c); c.free()
			for e: Array in by[k]:
				var info: Dictionary = e[0]; var id: String = info.id
				var b: Node3D = (ResourceLoader.load(out.path_join("facades/%s_lod%d.scn" % [id, lod]), "", ResourceLoader.CACHE_MODE_IGNORE) as PackedScene).instantiate()
				b.position = Vector3(info.origin[0] - k.x * ts, info.origin[1], info.origin[2] - k.y * ts); b.rotation.y = info.yaw; t.add_child(b); b.owner = t; fx["fx_" + id.left(8)] = int(e[1][lod])
			var ps := PackedScene.new(); ps.pack(t); ResourceSaver.save(ps, f, ResourceSaver.FLAG_COMPRESS); t.free()
			for w: Dictionary in world.tiles:
				if int(w.x) == k.x and int(w.y) == k.y:
					for l: Dictionary in w.lods:
						if l.file == f.get_file():
							var old := 0; var add := 0
							for v in (l.get("fx", {}) as Dictionary).values(): old += int(v)
							for v in fx.values(): add += int(v)
							l.bytes = int(l.bytes) - old + add; l["fx"] = fx
