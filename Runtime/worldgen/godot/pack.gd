extends SceneTree
## Engine pack: cache/worldgen/<slug>/tiles/*.glb -> <out>/<slug>/world.json, tile scenes and shared materials (binary, ready for the streamer).
## Files name each other by full path, so <out> must be the place they are used from: user://worlds (default of the app) or res://world.
## Not with --headless: that renderer drops the positions of all instances.
##   godot --path Runtime/app --script <abs>/pack.gd -- <slug> <cache/worldgen> <out> [x0,y0,x1,y1] [--mats]
const FAR := [170.0, 620.0, 1500.0, 9000.0]
const CHEAP := true # false: one material per surface, no party-wall cull, no shadow shell, no draw merge. Facades and furniture also need P992_CHEAP 0 (CHEAP.md).
var slug := ""; var src := ""; var out := ""; var here := ""
var mats := {}; var tex_bytes := 0; var info_tile := 256.0; var _tile_script: GDScript

func _init() -> void: _run.call_deferred()
func _run() -> void:
	var a := OS.get_cmdline_user_args()
	if a.size() > 0 and str(a[0]) == "--cheap-selftest": _cheap_selftest(); return
	if DisplayServer.get_name() == "headless": push_error("pack.gd needs a renderer, not --headless"); quit(1); return
	slug = a[0]; src = a[1]; out = a[2].path_join(a[0]); here = (get_script() as Script).resource_path.get_base_dir()
	DirAccess.make_dir_recursive_absolute(out.path_join("shared"))
	var part: Array = []
	for s in a.slice(3):
		if "," in s: part = Array(s.split(",")).map(func(v: String) -> int: return int(v))
	var fresh := "--mats" in a or not FileAccess.file_exists(out.path_join("shared/wall.res"))
	_materials(fresh)
	var tp := out.path_join("shared/tile.gd"); DirAccess.copy_absolute(here.path_join("tile.gd"), tp); _tile_script = load(tp)
	var info: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(src.path_join(slug).path_join("tiles.json")))
	var old := {}
	var wj := out.path_join("world.json")
	var net: String = info.get("network_md5", ""); var kept := false
	if FileAccess.file_exists(wj):
		var oj: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(wj)); kept = oj.get("network_md5", "") != net
		for t: Dictionary in oj.tiles: old[Vector2i(int(t.x), int(t.y))] = t
	var tiles: Array = []; var total := 0
	for t: Dictionary in info.tiles:
		var k := Vector2i(int(t.x), int(t.y))
		if not part.is_empty() and (k.x < part[0] or k.y < part[1] or k.x > part[2] or k.y > part[3]):
			if old.has(k):
				tiles.append(old[k])
				if kept: net = "mixed"
			continue
		var lods: Array = []
		for l: Dictionary in t.lods:
			var b := _tile(t, l)
			if b > 0: lods.append({"file": l.file + ".scn", "max_distance": FAR[int(l.level)], "bytes": b, "triangles": int(l.triangles)}); total += b
		if not lods.is_empty(): tiles.append({"x": k.x, "y": k.y, "lods": lods} if int(t.lods[0].level) == 0 else {"x": k.x, "y": k.y, "lods": lods, "scenery": true})
	var w := {"schema": 1, "slug": slug, "lat": info.origin[0], "lon": info.origin[1], "utc_offset_hours": info.get("utc", -5), "tile_size": info.tile, "sea_level": 0.0, "credits": info.credits, "network_md5": net, "tiles": tiles}
	var f := FileAccess.open(wj, FileAccess.WRITE); f.store_string(JSON.stringify(w)); f.close()
	print("packed ", tiles.size(), " tiles, this run ", total / 1048576, " MB in memory, shared textures ", tex_bytes / 1048576, " MB")
	quit()

## File of the place's own folder, Runtime/places/<slug>/.
func _place(f: String) -> String: return here.get_base_dir().get_base_dir().path_join("places").path_join(slug).path_join(f)

## Defines go in after shader_type, before the inlined includes, so a far variant can drop whole functions. Default is the near picture.
func _defs(lod: int, kind: int) -> String:
	return "#define P992_CHEAP %d\n#define P992_LOD %d\n#define P992_KIND %d\n" % [1 if CHEAP else 0, lod, kind]
func _shader(n: String, defs := "", tag := "") -> Shader:
	var dir := here.path_join("shaders")
	if FileAccess.file_exists(_place("shaders/%s.gdshader" % n)): dir = _place("shaders")
	var s := FileAccess.get_file_as_string(dir.path_join(n + ".gdshader"))
	for i in ["common", "wallfn", "roomfn", "bounce", "cheap"]: s = s.replace("#include " + i, FileAccess.get_file_as_string(here.path_join("shaders").path_join(i + ".inc")))
	var head := defs if defs != "" else _defs(0, -1)
	var nl := s.find("\n"); s = s.substr(0, nl + 1) + head + s.substr(nl + 1)   # shader_type stays the first line; Godot rejects it anywhere else
	var sh := Shader.new(); sh.code = s
	var p := out.path_join("shared/%s%s_shader.res" % [n, tag])
	ResourceSaver.save(sh, p); sh.take_over_path(p); return sh

func _texture(n: String) -> Texture2D:
	var p := out.path_join("shared/%s.res" % n)
	var own := src.path_join(slug).path_join("tex").path_join(n + ".png")
	var im := Image.load_from_file(own if FileAccess.file_exists(own) else src.path_join("shared/tex").path_join(n + ".png"))
	var normal := n.ends_with("_n")
	im.generate_mipmaps(normal)
	# BC7 for colour with roughness, BC5 for normals: both are read directly by Apple silicon and by desktop graphics.
	if normal: im.compress(Image.COMPRESS_S3TC, Image.COMPRESS_SOURCE_NORMAL)
	elif im.get_width() >= 8192 and im.detect_alpha() == Image.ALPHA_NONE: im.compress(Image.COMPRESS_S3TC, Image.COMPRESS_SOURCE_SRGB)      # large opaque sign atlas: half the memory
	else: im.compress(Image.COMPRESS_BPTC, Image.COMPRESS_SOURCE_SRGB if not n.begins_with("noise") else Image.COMPRESS_SOURCE_GENERIC)
	tex_bytes += im.get_data_size()
	var t := ImageTexture.create_from_image(im); ResourceSaver.save(t, p, ResourceSaver.FLAG_COMPRESS); t.take_over_path(p); return t

func _materials(fresh: bool) -> void:
	var ground := {   # material: [texture set, metres, kind, albedo, second albedo, relief, roughness shift, slab]
		"asphalt": ["asphalt", 2.6, 1, Color(0.128, 0.126, 0.122), null, 0.9, 0.0, 1.5], "asphalt_lot": ["asphalt", 2.6, 0, Color(0.115, 0.113, 0.11), null, 0.9, 0.05, 1.5],
		"pavement": ["concrete", 2.8, 2, Color(0.40, 0.375, 0.335), null, 0.5, 0.1, 1.52], "plaza": ["concrete", 2.4, 2, Color(0.44, 0.40, 0.35), null, 0.4, 0.1, 0.61],
		"kerb": ["cwall", 1.8, 0, Color(0.36, 0.345, 0.31), null, 0.6, 0.1, 1.5], "gutter": ["cwall", 1.8, 0, Color(0.27, 0.26, 0.24), null, 0.6, 0.1, 1.5],
		"road_concrete": ["concrete", 3.6, 1, Color(0.46, 0.44, 0.385), null, 0.6, 0.0, 4.6], "concrete": ["cwall", 2.6, 0, Color(0.38, 0.365, 0.33), null, 0.6, 0.1, 1.5], "concrete_lot": ["concrete", 3.6, 2, Color(0.31, 0.30, 0.275), null, 0.6, 0.1, 4.6],
		"seawall": ["cwall", 2.6, 0, Color(0.33, 0.315, 0.28), null, 0.8, 0.1, 1.5], "grass": ["grass", 2.2, 3, Color(0.118, 0.150, 0.045), Color(0.200, 0.185, 0.080), 1.2, 0.0, 1.5],
		"pitch": ["grass", 1.8, 3, Color(0.085, 0.155, 0.045), Color(0.12, 0.17, 0.06), 0.8, 0.0, 1.5], "dune": ["grass", 3.1, 3, Color(0.16, 0.18, 0.07), Color(0.42, 0.38, 0.27), 1.4, 0.0, 1.5],
		"sand": ["sand", 2.4, 4, Color(0.56, 0.50, 0.39), null, 1.0, 0.1, 1.5]}
	var plain := {"paint": ["paint", "asphalt"], "wall": ["wall", "plaster"], "barrier": ["wall", "cwall"], "facade": ["facade", "plaster"], "pane": ["pane", ""], "trim": ["trim", ""], "rail_glass": ["glass", ""], "awning": ["awning", ""],
		"sign": ["sign", "signs"], "corrugated": ["sheet", ""], "roller": ["sheet", ""], "deck_inside": ["deck_inside", ""], "pool": ["pool", ""], "roof": ["ground", "gravel"], "roof_tile": ["wall", "tiles"], "roof_unit": ["trim", ""]}
	var extra: Dictionary = {}
	if FileAccess.file_exists(_place("materials.json")): extra = JSON.parse_string(FileAccess.get_file_as_string(_place("materials.json"))).get("materials", {})
	var names := ground.keys() + plain.keys() + ["furniture", "furniture_pane"] + extra.keys()
	if not fresh:
		for n: String in names: if FileAccess.file_exists(out.path_join("shared/%s.res" % n)): mats[n] = load(out.path_join("shared/%s.res" % n))
		return
	var sh := {}; var tx := {}
	for n in ["ground", "paint", "wall", "facade", "pane", "trim", "glass", "awning", "sign", "sheet", "deck_inside", "pool"]: sh[n] = _shader(n)
	if CHEAP:
		for k in 5: sh["g%d" % k] = _shader("ground", _defs(0, k), "_k%d" % k)   # one kind per program: the others were dead weight in the register file
		for n2 in ["wall", "facade", "pane", "trim"]:
			sh[n2 + "2"] = _shader(n2, _defs(2, -1), "_l2"); sh[n2 + "3"] = _shader(n2, _defs(3, -1), "_l3")
	var noise := _texture("noise_a")
	var get_t := func(s: String) -> Texture2D:
		if not tx.has(s): tx[s] = _texture(s)
		return tx[s]
	for n: String in ground:
		var g: Array = ground[n]; var m := ShaderMaterial.new(); m.shader = (sh["g%d" % int(g[2])] if CHEAP else sh.ground)
		for kv: Array in [["noise_t", noise], ["a_t", get_t.call(g[0] + "_a")], ["n_t", get_t.call(g[0] + "_n")], ["size", g[1]], ["kind", g[2]], ["tint", (g[3] as Color).linear_to_srgb()], ["tint2", ((g[4] if g[4] != null else g[3]) as Color).linear_to_srgb()], ["bumpiness", g[5]], ["rough", g[6]], ["slab", g[7]]]: m.set_shader_parameter(kv[0], kv[1])
		_keep(n, m)
	for n: String in plain:
		var g: Array = plain[n]; var m := ShaderMaterial.new(); m.shader = sh[g[0]]
		m.set_shader_parameter("noise_t", noise)
		if g[1] != "":
			m.set_shader_parameter("a_t", get_t.call(g[1] + "_a"))
			if g[1] != "signs": m.set_shader_parameter("n_t", get_t.call(g[1] + "_n"))
		if g[0] in ["pane", "facade"]: m.set_shader_parameter("shops_t", get_t.call("shops_a"))
		if g[0] in ["wall", "facade"]: m.set_shader_parameter("g_t", get_t.call("grime_a"))
		if n == "roof_tile": m.set_shader_parameter("size", 2.0); m.set_shader_parameter("bumpiness", 1.4)
		if n == "roller": m.set_shader_parameter("kind", 1)
		if n == "roof": m.set_shader_parameter("size", 3.2); m.set_shader_parameter("tint", Color(0.42, 0.41, 0.385).linear_to_srgb()); m.set_shader_parameter("kind", 0)
		if n == "paint": m.render_priority = 1
		_keep(n, m)
	for n: String in extra:                                        # {shader, tex (colour + normal set), maps {uniform: texture}, params {uniform: number, or [r, g, b] in sRGB}}
		var g: Dictionary = extra[n]; var m := ShaderMaterial.new()
		if not sh.has(g.shader): sh[g.shader] = _shader(g.shader)
		m.shader = sh[g.shader]; m.set_shader_parameter("noise_t", noise); m.set_shader_parameter("g_t", get_t.call("grime_a"))
		if g.has("tex"): m.set_shader_parameter("a_t", get_t.call(g.tex + "_a")); m.set_shader_parameter("n_t", get_t.call(g.tex + "_n"))
		for u: String in g.get("maps", {}): m.set_shader_parameter(u, get_t.call(g.maps[u]))
		for u: String in g.get("params", {}):
			var v: Variant = g.params[u]; m.set_shader_parameter(u, Color(v[0], v[1], v[2]) if v is Array else v)
		_keep(n, m)
	_streets(); _far_clones(sh)

## Surfaces and furniture of rt/streets, used straight from res://streets when that part is plugged in. Without it the plain ones above stay.
func _streets() -> void:
	if not ResourceLoader.exists("res://streets/gen/road_ah.res"): push_warning("rt/streets is not plugged in: plain road surfaces"); return
	var cfg: Dictionary = JSON.parse_string(FileAccess.get_file_as_string("res://streets/regions.json")).get(slug, {})
	var kit: GDScript = load("res://streets/street_kit.gd")
	for row: Array in [["asphalt", "road_wg", "road", {}], ["asphalt_lot", "road_wg", "road", {"traffic": 0.45}], ["road_concrete", "road_wg", "road", {"albedo": [0.66, 0.645, 0.595], "polish": -0.6, "lane_tone": 0.1, "oil_line": 1.3, "spots": 0.4, "tar": 0.05, "age": 0.2}], ["paint", "paint_wg", "road", {}], ["pavement", "pave_wg", "pave", {"surface": 1}], ["kerb", "pave_wg", "pave", {"surface": 0}],
			["gutter", "pave_wg", "pave", {"surface": 4}], ["concrete", "pave_wg", "pave", {"surface": 4}], ["seawall", "pave_wg", "pave", {"surface": 4}]]:
		var m := ShaderMaterial.new(); m.shader = load("res://streets/%s.gdshader" % row[1])
		var names := m.shader.get_shader_uniform_list().map(func(u: Dictionary) -> String: return u.name)
		for t in ["road_ah", "road_nra", "pave_ah", "pave_nra", "macro_ah", "decal_ah", "decal_nra", "wear"]:
			var k: String = t + ("_tex" if t == "wear" else "")
			if k in names: m.set_shader_parameter(k, load("res://streets/gen/%s.res" % t))
		var p: Dictionary = cfg.get(row[2], {}).duplicate(); p.merge(row[3], true)
		if row[2] == "pave" and slug == "miami": p.merge({"main_a": [0.72, 0.60, 0.53], "main_b": [0.77, 0.67, 0.60], "band_a": [0.76, 0.66, 0.60]}, true)     # FACTS_miami.md: pale pink-beige, not red
		for k: String in p:
			if k in names: m.set_shader_parameter(k, kit.conv(k, p[k], m.shader))
		for q: Array in [["road_ah", ["layer_a", "layer_b", "layer_old"]], ["pave_ah", ["layer"]]]:      # a scan that is not in the texture set would silently become the last one: brown concrete on every road
			if not q[0] in names: continue
			var have := (m.get_shader_parameter(q[0]) as Texture2DArray).get_layers()
			for u: String in q[1]:
				var v: Variant = m.get_shader_parameter(u); var top := maxi(maxi(v.x, v.y), v.z) if v is Vector3i else int(v) if v != null else -1
				if top >= have: printerr("SCRIPT ERROR: %s asks for scan %d of %s, which holds only %d: the textures of rt/streets are older than their settings (Runtime/streets/fetch.py, then prepare.sh bptc 2048)" % [row[0], top, q[0], have])
		if row[0] == "paint": m.render_priority = 1
		_keep(row[0], m)
	var sk: Object = kit.new(slug)
	if FileAccess.file_exists(_place("materials.json")):            # changes of a place to the common materials: {"change": {material: {uniform: number or [r, g, b] in sRGB}}}
		var ch: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(_place("materials.json"))).get("change", {})
		for n: String in ch:
			for u: String in ch[n]: mats[n].set_shader_parameter(u, kit.conv(u, ch[n][u], mats[n].shader))
			ResourceSaver.save(mats[n], mats[n].resource_path)
	_keep("furniture", sk.mats.furniture); _keep("furniture_pane", sk.mats.pane)

func _keep(n: String, m: Material) -> void:
	var p := out.path_join("shared/%s.res" % n); m.resource_name = n
	ResourceSaver.save(m, p); m.take_over_path(p); mats[n] = m

## Bridge decks are not in the wear map of their tile. A black map would read as "right beside the kerb": dirt everywhere. This one says: far from any kerb.
var _deck_m: ShaderMaterial
func _deck() -> Material:
	if _deck_m == null:
		var im := Image.create(4, 4, false, Image.FORMAT_RGBA8); im.fill(Color(0.35, 0.1, 1.0, 0.0))
		_deck_m = (mats.road_concrete as ShaderMaterial).duplicate(); _deck_m.set_shader_parameter("wear_t", ImageTexture.create_from_image(im)); _keep("road_deck", _deck_m)
	return _deck_m

## Meshes of a .glb by node name, with the shared materials. Positions keep full precision for the ground, half size for the rest.
func read_glb(path: String, own := {}, level := 0) -> Dictionary:
	var d := GLTFDocument.new(); var st := GLTFState.new(); var r := {}
	if d.append_from_file(path, st) != OK: push_error("cannot read " + path); return r
	var root := d.generate_scene(st)
	if root == null: return r
	for n: Node in root.find_children("*", "ImporterMeshInstance3D", true, false) + root.find_children("*", "MeshInstance3D", true, false):
		var im: Resource = n.mesh; if im is ImporterMesh: im = (im as ImporterMesh).get_mesh()
		var m := ArrayMesh.new(); var bytes := 0
		for i in im.get_surface_count():
			var arr := (im as ArrayMesh).surface_get_arrays(i); var name := (im as ArrayMesh).surface_get_name(i); var mat := (im as ArrayMesh).surface_get_material(i)
			if mat and mat.resource_name != "": name = mat.resource_name
			var tan: Variant = arr[Mesh.ARRAY_TANGENT]; if tan != null and name in mats: arr[Mesh.ARRAY_TANGENT] = null
			var fl := 0
			if arr[Mesh.ARRAY_CUSTOM0] != null:
				fl = Mesh.ARRAY_CUSTOM_RGBA_FLOAT << Mesh.ARRAY_FORMAT_CUSTOM0_SHIFT
				if (arr[Mesh.ARRAY_CUSTOM0] as PackedFloat32Array).size() < (arr[Mesh.ARRAY_VERTEX] as PackedVector3Array).size() * 4: fl = Mesh.ARRAY_CUSTOM_RG_FLOAT << Mesh.ARRAY_FORMAT_CUSTOM0_SHIFT
			if n.name == "houses": fl |= Mesh.ARRAY_FLAG_COMPRESS_ATTRIBUTES       # 4 mm steps are fine on houses, not between paint and road
			if CHEAP and String(n.name) == "houses" and name in _CULL_WALLS and arr[Mesh.ARRAY_NORMAL] != null:
				var kept := _cull_indices(arr[Mesh.ARRAY_VERTEX], arr[Mesh.ARRAY_NORMAL], arr[Mesh.ARRAY_INDEX] if arr[Mesh.ARRAY_INDEX] != null else PackedInt32Array())
				if kept.size() < 3: continue   # the whole face was a party wall
				arr[Mesh.ARRAY_INDEX] = kept
			m.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arr, [], {}, fl)
			var k := m.get_surface_count() - 1
			m.surface_set_name(k, name)
			var use: Variant = own.get(name, _mat_for(name, level)) if not (n.name == "bridges" and name == "road_concrete") else _deck()
			if use == null: push_error("no material " + name + " in " + path)
			else: m.surface_set_material(k, use)
			var vf := RenderingServer.mesh_surface_get_format_vertex_stride(m.surface_get_format(k), 1) + RenderingServer.mesh_surface_get_format_normal_tangent_stride(m.surface_get_format(k), 1) + RenderingServer.mesh_surface_get_format_attribute_stride(m.surface_get_format(k), 1)
			var nv := m.surface_get_array_len(k); bytes += nv * vf + m.surface_get_array_index_len(k) * (4 if nv > 65535 else 2)
		r[String(n.name)] = [m, bytes]
	root.free(); return r

func _tile(t: Dictionary, l: Dictionary) -> int:
	var root := Node3D.new(); root.name = l.file; var bytes := 0; var own := {}; var level := int(l.level)
	var d := src.path_join(slug).path_join("tiles")
	var wp := d.path_join("wear_%d_%d.png" % [int(t.x), int(t.y)])
	if t.has("wear") and level <= 1:
		var im := Image.load_from_file(wp); im.generate_mipmaps(); im.compress(Image.COMPRESS_BPTC, Image.COMPRESS_SOURCE_GENERIC)
		var m: ShaderMaterial = (mats.asphalt as ShaderMaterial).duplicate(); m.set_shader_parameter("wear_t", ImageTexture.create_from_image(im)); m.resource_path = ""
		if t.has("tone"): m.set_shader_parameter("lane_tone", float(t.tone))      # rt/streets: worn downtown streets
		var m2: ShaderMaterial = (mats.road_concrete as ShaderMaterial).duplicate(); m2.set_shader_parameter("wear_t", m.get_shader_parameter("wear_t")); m2.resource_path = ""; own["road_concrete"] = m2
		own["asphalt"] = m; bytes += im.get_data_size()
	var g := read_glb(d.path_join(l.file + ".glb"), own, level)
	for n: String in g:
		var mi := MeshInstance3D.new(); mi.name = n; mi.mesh = g[n][0]; bytes += g[n][1]
		mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF if n == "ground" and level > 0 else GeometryInstance3D.SHADOW_CASTING_SETTING_ON
		mi.gi_mode = GeometryInstance3D.GI_MODE_STATIC
		root.add_child(mi); mi.owner = root
		if CHEAP and n == "houses": _split_shadow(root, mi)   # shadow pass was running the plaster shader; a flat shell does not
	var ij := FileAccess.get_file_as_string(d.path_join(l.file + ".json"))
	var inst: Dictionary = JSON.parse_string(ij) if ij != "" else {}
	root.set_meta("wg_level", level)                               # far materials are already on the mesh; the tile only remembers which lod it is
	if inst.has("plants"):                                         # only places with their own tree data; elsewhere res://nature/nature_world.gd loads the plants
		root.set_script(_tile_script)
		root.set("level", level)
		var pl := {}; var np := 0
		for k: String in inst.plants: pl[k] = PackedFloat32Array(inst.plants[k]); np += pl[k].size()
		root.set("corner", [float(t.x) * info_tile, 0.0, float(t.y) * info_tile]); root.set("plants", pl); inst.erase("plants"); bytes += np * 4
	for k: String in inst: bytes += _instances(root, k, inst[k], level)
	if CHEAP: _merge_draws(root)                                    # same material, one draw. Near furniture stays in its own cell.
	if root.get_child_count() == 0: root.free(); return 0
	var ps := PackedScene.new(); ps.pack(root)
	ResourceSaver.save(ps, out.path_join(l.file + ".scn"), ResourceSaver.FLAG_COMPRESS)
	root.free(); return maxi(bytes, 1)

## rows of x, y, z, yaw, scale, then custom data r g b a, pitch, roll (engine axes, from the tile corner)
var _meshes := {}
func _asset(a: String) -> Array:
	if _meshes.has(a): return _meshes[a]
	var out_l := []; var d := GLTFDocument.new(); var st := GLTFState.new()
	if d.append_from_file("res://streets/gen/furniture/%s.glb" % a, st) == OK:
		var r := d.generate_scene(st)
		for n in r.get_children():
			var pane := String(n.name).ends_with("_pane"); var lod := int(String(n.name).get_slice("_LOD", 1).left(1)); var p := out.path_join("shared/%s_%d%s.res" % [a, lod, "p" if pane else ""])
			var src_m: ArrayMesh = n.mesh; var m := ArrayMesh.new()
			for i in src_m.get_surface_count():
				var arr := src_m.surface_get_arrays(i); var fl := 0
				for c in 4:
					if arr[Mesh.ARRAY_CUSTOM0 + c] != null: fl |= ((src_m.surface_get_format(i) >> (Mesh.ARRAY_FORMAT_CUSTOM0_SHIFT + c * Mesh.ARRAY_FORMAT_CUSTOM_BITS)) & Mesh.ARRAY_FORMAT_CUSTOM_MASK) << (Mesh.ARRAY_FORMAT_CUSTOM0_SHIFT + c * Mesh.ARRAY_FORMAT_CUSTOM_BITS)
				m.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arr, [], {}, fl)
			ResourceSaver.save(m, p, ResourceSaver.FLAG_COMPRESS); m.take_over_path(p); out_l.append([m, pane, lod])
		r.free()
	_meshes[a] = out_l; return out_l

func _instances(root: Node3D, k: String, rows: Array, level: int) -> int:
	if not k.begins_with("st_") or not mats.has("furniture"): return 0     # no rt/streets plugged in: its furniture is left out, not an error per instance
	var a := k.substr(3, k.length() - 5); var bytes := 0
	bytes = (load("res://streets/street_tile.gd") as GDScript).add(root, a, rows, level, [] if a.begins_with("scan_") else _asset(a), mats.furniture, mats.furniture_pane)   # rt/streets: 64 m cells, three detail levels, lamp heads for rt/light
	return bytes

## Walls that face each other across a party gap. Only big, mostly vertical faces: a pole, a coping and a roof must stay.
const _CULL_WALLS := ["wall", "facade", "barrier", "concrete"]
const _SHELL := ["wall", "facade", "trim", "barrier", "concrete", "roof", "roof_tile", "roof_unit"]
func _mat_for(name: String, level: int) -> Material:
	if CHEAP and level >= 2:
		var tag := "_d3" if level >= 3 else "_d2"
		if mats.has(name + tag): return mats[name + tag]
	return mats.get(name)
func _clone_mat(src: ShaderMaterial, shader: Shader, name: String) -> void:
	var m := ShaderMaterial.new(); m.shader = shader; m.render_priority = src.render_priority
	for u in src.shader.get_shader_uniform_list():
		var v = src.get_shader_parameter(u.name)
		if v != null: m.set_shader_parameter(u.name, v)
	_keep(name, m)
func _far_clones(sh: Dictionary) -> void:
	if not CHEAP: return
	var names: Array = mats.keys()
	for n in names:
		if not mats[n] is ShaderMaterial: continue
		var m := mats[n] as ShaderMaterial
		for base in ["wall", "facade", "pane", "trim"]:
			if m.shader == sh[base]:
				_clone_mat(m, sh[base + "2"], str(n) + "_d2"); _clone_mat(m, sh[base + "3"], str(n) + "_d3")
var _shmat: StandardMaterial3D
func _shadow_material() -> Material:
	if _shmat == null:
		_shmat = StandardMaterial3D.new(); _shmat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED; _shmat.cull_mode = BaseMaterial3D.CULL_BACK
	return _shmat
func _shadow_mesh(src: ArrayMesh) -> ArrayMesh:
	var out := ArrayMesh.new()
	for i in src.get_surface_count():
		var name := src.surface_get_name(i)
		if name not in _SHELL: continue   # panes, signs and awnings do not move the shadow a person can see
		out.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, src.surface_get_arrays(i))
		out.surface_set_name(out.get_surface_count() - 1, name); out.surface_set_material(out.get_surface_count() - 1, _shadow_material())
	return out
func _split_shadow(root: Node3D, mi: MeshInstance3D) -> void:
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	var smesh := _shadow_mesh(mi.mesh)
	if smesh.get_surface_count() == 0: return
	var sm := MeshInstance3D.new(); sm.name = "houses_shadow"; sm.mesh = smesh
	sm.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_SHADOWS_ONLY; sm.gi_mode = GeometryInstance3D.GI_MODE_DISABLED
	root.add_child(sm); sm.owner = root
## Centroid of A has to sit inside B, and B has to stand just in front of A's normal. A box's back face is behind, so both sides stay.
func _inside(p: Vector3, a: Vector3, b: Vector3, c: Vector3) -> bool:
	var v0 := b - a; var v1 := c - a; var v2 := p - a
	var d00 := v0.dot(v0); var d01 := v0.dot(v1); var d11 := v1.dot(v1)
	var den := d00 * d11 - d01 * d01
	if absf(den) < 1e-8: return false
	var v := (d11 * v2.dot(v0) - d01 * v2.dot(v1)) / den
	var w := (d00 * v2.dot(v1) - d01 * v2.dot(v0)) / den
	var u := 1.0 - v - w
	var e := 0.05 / maxf(0.5, sqrt(minf(d00, d11)))   # 5 cm inside, so a taller wall whose centre only grazes the shorter one stays
	return u > e and v > e and w > e
func _cull_indices(v: PackedVector3Array, nr: PackedVector3Array, idx: PackedInt32Array) -> PackedInt32Array:
	if v == null or nr == null or v.is_empty(): return idx
	if idx.is_empty():
		idx = PackedInt32Array(); idx.resize(v.size())
		for i in v.size(): idx[i] = i
	var nt := int(idx.size() / 3)
	var cen := PackedVector3Array(); cen.resize(nt)
	var fn := PackedVector3Array(); fn.resize(nt)
	var cand := PackedByteArray(); cand.resize(nt)
	var tri := PackedInt32Array(); tri.resize(nt * 3)
	var grid := {}
	for t in nt:
		var i0 := idx[t * 3]; var i1 := idx[t * 3 + 1]; var i2 := idx[t * 3 + 2]
		tri[t * 3] = i0; tri[t * 3 + 1] = i1; tri[t * 3 + 2] = i2
		var a := v[i0]; var b := v[i1]; var c := v[i2]
		cen[t] = (a + b + c) / 3.0
		var cr := (b - a).cross(c - a); var ar := cr.length() * 0.5
		var nrm: Vector3 = nr[i0] + nr[i1] + nr[i2]
		if nrm.length_squared() < 1e-8: nrm = cr
		fn[t] = nrm.normalized()
		cand[t] = 1 if ar >= 6.0 and absf(fn[t].y) <= 0.45 else 0
		if cand[t] == 0: continue
		var mn := a.min(b).min(c) - Vector3(0.35, 0.35, 0.35); var mx := a.max(b).max(c) + Vector3(0.35, 0.35, 0.35)
		var x0 := int(floor(mn.x)); var x1 := int(floor(mx.x)); var y0 := int(floor(mn.y)); var y1 := int(floor(mx.y)); var z0 := int(floor(mn.z)); var z1 := int(floor(mx.z))
		if x1 - x0 > 48 or y1 - y0 > 96 or z1 - z0 > 48: cand[t] = 0; continue   # one huge face: binning it costs more than drawing it
		for z in range(z0, z1 + 1):
			for y in range(y0, y1 + 1):
				for x in range(x0, x1 + 1):
					var key := Vector3i(x, y, z)
					if not grid.has(key): grid[key] = []
					(grid[key] as Array).append(t)
	var drop := PackedByteArray(); drop.resize(nt)
	for t in nt:
		if cand[t] == 0: continue
		var key := Vector3i(int(floor(cen[t].x)), int(floor(cen[t].y)), int(floor(cen[t].z)))
		if not grid.has(key): continue
		for u in grid[key]:
			if u == t or cand[u] == 0: continue
			if fn[t].dot(fn[u]) > -0.92: continue
			var gap := (cen[u] - cen[t]).dot(fn[t])
			if gap < 0.02 or gap > 0.30: continue   # touching duplicates stay; a street is wider than this
			if _inside(cen[t], v[tri[u * 3]], v[tri[u * 3 + 1]], v[tri[u * 3 + 2]]): drop[t] = 1; break
	var out := PackedInt32Array()
	for t in nt:
		if drop[t] == 1: continue
		out.append(idx[t * 3]); out.append(idx[t * 3 + 1]); out.append(idx[t * 3 + 2])
	return out
func _blank() -> Array:
	var a := []; a.resize(Mesh.ARRAY_MAX); return a
func _quad(o: Vector3, u: Vector3, w: Vector3, n: Vector3) -> Array:
	var a := _blank()
	a[Mesh.ARRAY_VERTEX] = PackedVector3Array([o, o + u, o + u + w, o + w])
	a[Mesh.ARRAY_NORMAL] = PackedVector3Array([n, n, n, n])
	a[Mesh.ARRAY_INDEX] = PackedInt32Array([0, 1, 2, 0, 2, 3])
	return a
func _cat_quads(quads: Array) -> Array:
	var v := PackedVector3Array(); var nr := PackedVector3Array(); var idx := PackedInt32Array()
	for q in quads:
		var b := v.size(); v.append_array(q[Mesh.ARRAY_VERTEX]); nr.append_array(q[Mesh.ARRAY_NORMAL])
		for i in q[Mesh.ARRAY_INDEX]: idx.append(int(i) + b)
	return [v, nr, idx]
func _xform_arr(arr: Array, xf: Transform3D) -> Array:
	var v := (arr[Mesh.ARRAY_VERTEX] as PackedVector3Array).duplicate()
	for i in v.size(): v[i] = xf * v[i]
	arr[Mesh.ARRAY_VERTEX] = v
	if arr[Mesh.ARRAY_NORMAL] != null:
		var n := (arr[Mesh.ARRAY_NORMAL] as PackedVector3Array).duplicate(); var b := xf.basis
		for i in n.size(): n[i] = (b * n[i]).normalized()
		arr[Mesh.ARRAY_NORMAL] = n
	return arr
func _append_pack(dst: Variant, src: Variant) -> Variant:
	if dst is PackedVector3Array: (dst as PackedVector3Array).append_array(src); return dst
	if dst is PackedVector2Array: (dst as PackedVector2Array).append_array(src); return dst
	if dst is PackedColorArray: (dst as PackedColorArray).append_array(src); return dst
	if dst is PackedFloat32Array: (dst as PackedFloat32Array).append_array(src); return dst
	if dst is PackedFloat64Array: (dst as PackedFloat64Array).append_array(src); return dst
	if dst is PackedByteArray: (dst as PackedByteArray).append_array(src); return dst
	if dst is PackedInt32Array: (dst as PackedInt32Array).append_array(src); return dst
	return dst
func _merge_same_material(root: Node3D) -> void:
	var groups := {}
	for c in root.get_children():
		if not (c is MeshInstance3D) or c is MultiMeshInstance3D: continue
		var mi := c as MeshInstance3D
		var mesh := mi.mesh as ArrayMesh
		if mesh == null or mesh.get_surface_count() != 1: continue
		if mi.cast_shadow == GeometryInstance3D.SHADOW_CASTING_SETTING_SHADOWS_ONLY: continue
		var mat: Material = mesh.surface_get_material(0)
		if mat == null: continue
		var key := "%d|%d|%d" % [mat.get_instance_id(), mi.cast_shadow, mi.gi_mode]
		if not groups.has(key): groups[key] = []
		(groups[key] as Array).append(mi)
	for key in groups:
		var nodes: Array = groups[key]
		if nodes.size() < 2: continue
		var acc: Array = _xform_arr((nodes[0].mesh as ArrayMesh).surface_get_arrays(0), nodes[0].transform)
		if acc[Mesh.ARRAY_INDEX] == null:
			var n0 := (acc[Mesh.ARRAY_VERTEX] as PackedVector3Array).size(); var ix := PackedInt32Array(); ix.resize(n0)
			for i in n0: ix[i] = i
			acc[Mesh.ARRAY_INDEX] = ix
		var eaten := [nodes[0]]
		for i in range(1, nodes.size()):
			var part: Array = _xform_arr((nodes[i].mesh as ArrayMesh).surface_get_arrays(0), nodes[i].transform)
			var base := (acc[Mesh.ARRAY_VERTEX] as PackedVector3Array).size()
			var same := true
			for slot in Mesh.ARRAY_MAX:
				if (acc[slot] == null) != (part[slot] == null): same = false
			if not same: continue
			for slot in Mesh.ARRAY_MAX:
				if slot == Mesh.ARRAY_INDEX or acc[slot] == null: continue
				acc[slot] = _append_pack(acc[slot], part[slot])
			var ix: PackedInt32Array = acc[Mesh.ARRAY_INDEX]
			if part[Mesh.ARRAY_INDEX] == null:
				var nv := (part[Mesh.ARRAY_VERTEX] as PackedVector3Array).size()
				for j in nv: ix.append(base + j)
			else:
				var sx: PackedInt32Array = part[Mesh.ARRAY_INDEX]
				for j in sx.size(): ix.append(int(sx[j]) + base)
			acc[Mesh.ARRAY_INDEX] = ix
			eaten.append(nodes[i])
		if eaten.size() < 2: continue
		var out := ArrayMesh.new(); out.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, acc); out.surface_set_material(0, (nodes[0].mesh as ArrayMesh).surface_get_material(0))
		var keep: MeshInstance3D = eaten[0]
		keep.mesh = out; keep.transform = Transform3D.IDENTITY
		for i in range(1, eaten.size()): eaten[i].free()
func _merge_far_furniture(root: Node3D) -> void:
	var groups := {}
	for c in root.get_children():
		if not c is MultiMeshInstance3D: continue
		var mm := c as MultiMeshInstance3D
		if mm.multimesh == null or mm.visibility_range_begin < 36.0: continue   # the near cell stays put; only the far bins join
		if "lamp_" in String(mm.name): continue   # rt/light keys off that word
		var mesh_id := mm.multimesh.mesh.get_instance_id() if mm.multimesh.mesh != null else 0
		var mat_id := mm.material_override.get_instance_id() if mm.material_override != null else 0
		var key := "%d|%d|%d|%.2f|%.2f" % [mesh_id, mat_id, mm.cast_shadow, mm.visibility_range_begin, mm.visibility_range_end]
		if not groups.has(key): groups[key] = []
		(groups[key] as Array).append(mm)
	for key in groups:
		var nodes: Array = groups[key]
		if nodes.size() < 2: continue
		var total := 0
		for n in nodes: total += n.multimesh.instance_count
		if total == 0: continue
		var src0: MultiMesh = nodes[0].multimesh
		var mm := MultiMesh.new(); mm.transform_format = MultiMesh.TRANSFORM_3D; mm.use_custom_data = src0.use_custom_data; mm.mesh = src0.mesh; mm.instance_count = total
		var at := 0
		for n in nodes:
			var xf: Transform3D = n.transform
			for i in n.multimesh.instance_count:
				mm.set_instance_transform(at, xf * n.multimesh.get_instance_transform(i))
				if src0.use_custom_data: mm.set_instance_custom_data(at, n.multimesh.get_instance_custom_data(i))
				at += 1
		var m := MultiMeshInstance3D.new(); m.name = "f_far_%d" % nodes[0].get_instance_id(); m.multimesh = mm
		m.material_override = nodes[0].material_override; m.cast_shadow = nodes[0].cast_shadow
		m.visibility_range_begin = nodes[0].visibility_range_begin; m.visibility_range_end = nodes[0].visibility_range_end
		m.gi_mode = nodes[0].gi_mode
		root.add_child(m); m.owner = root
		for n in nodes: n.free()
func _merge_draws(root: Node3D) -> void:
	_merge_same_material(root); _merge_far_furniture(root)
func _cheap_selftest() -> void:
	var one := _cat_quads([_quad(Vector3.ZERO, Vector3(8, 0, 0), Vector3(0, 6, 0), Vector3(0, 0, 1))])
	if _cull_indices(one[0], one[1], one[2]).size() != 6: push_error("single quad dropped"); quit(1); return
	var party := _cat_quads([_quad(Vector3(0, 0, 0), Vector3(8, 0, 0), Vector3(0, 6, 0), Vector3(0, 0, 1)), _quad(Vector3(0, 0, 0.1), Vector3(8, 0, 0), Vector3(0, 6, 0), Vector3(0, 0, -1))])
	var pn := _cull_indices(party[0], party[1], party[2]).size()
	if pn != 0: push_error("party walls stayed " + str(pn)); quit(1); return
	var kiss := _cat_quads([_quad(Vector3(0, 0, 0), Vector3(8, 0, 0), Vector3(0, 6, 0), Vector3(0, 0, 1)), _quad(Vector3(0, 0, 0.005), Vector3(8, 0, 0), Vector3(0, 6, 0), Vector3(0, 0, -1))])
	if _cull_indices(kiss[0], kiss[1], kiss[2]).size() != 12: push_error("coincident faces dropped"); quit(1); return
	var box := _cat_quads([
		_quad(Vector3(-4, 0, 0.075), Vector3(8, 0, 0), Vector3(0, 6, 0), Vector3(0, 0, 1)),
		_quad(Vector3(-4, 0, -0.075), Vector3(8, 0, 0), Vector3(0, 6, 0), Vector3(0, 0, -1)),
		_quad(Vector3(-4, 0, -0.075), Vector3(0, 0, 0.15), Vector3(0, 6, 0), Vector3(-1, 0, 0)),
		_quad(Vector3(4, 0, -0.075), Vector3(0, 0, 0.15), Vector3(0, 6, 0), Vector3(1, 0, 0)),
		_quad(Vector3(-4, 6, -0.075), Vector3(8, 0, 0), Vector3(0, 0, 0.15), Vector3(0, 1, 0)),
		_quad(Vector3(-4, 0, -0.075), Vector3(8, 0, 0), Vector3(0, 0, 0.15), Vector3(0, -1, 0))])
	if _cull_indices(box[0], box[1], box[2]).size() != 36: push_error("box lost a face"); quit(1); return
	var cope := _cat_quads([_quad(Vector3.ZERO, Vector3(8, 0, 0), Vector3(0, 0.25, 0), Vector3(0, 0, 1)), _quad(Vector3(0, 0, 0.1), Vector3(8, 0, 0), Vector3(0, 0.25, 0), Vector3(0, 0, -1))])
	if _cull_indices(cope[0], cope[1], cope[2]).size() != 12: push_error("coping dropped"); quit(1); return
	var roof := _cat_quads([_quad(Vector3.ZERO, Vector3(8, 0, 0), Vector3(0, 0, 8), Vector3(0, 1, 0)), _quad(Vector3(0, 0.1, 0), Vector3(8, 0, 0), Vector3(0, 0, 8), Vector3(0, -1, 0))])
	if _cull_indices(roof[0], roof[1], roof[2]).size() != 12: push_error("roof dropped"); quit(1); return
	var tall := _cat_quads([_quad(Vector3(0, 0, 0), Vector3(8, 0, 0), Vector3(0, 6, 0), Vector3(0, 0, 1)), _quad(Vector3(0, 0, 0.12), Vector3(8, 0, 0), Vector3(0, 18, 0), Vector3(0, 0, -1))])
	var tn := _cull_indices(tall[0], tall[1], tall[2]).size()
	if tn != 6: push_error("tall/short " + str(tn)); quit(1); return
	var mat := StandardMaterial3D.new()
	var root := Node3D.new()
	for at in [Vector3.ZERO, Vector3(3, 0, 0)]:
		var am := ArrayMesh.new(); var qa := _quad(Vector3.ZERO, Vector3(1, 0, 0), Vector3(0, 1, 0), Vector3(0, 0, 1)); am.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, qa); am.surface_set_material(0, mat)
		var mi := MeshInstance3D.new(); mi.mesh = am; mi.position = at; root.add_child(mi)
	_merge_same_material(root)
	if root.get_child_count() != 1: push_error("merge count"); quit(1); return
	var merged: ArrayMesh = root.get_child(0).mesh
	if merged.surface_get_arrays(0)[Mesh.ARRAY_INDEX].size() != 12: push_error("merge tris"); quit(1); return
	var house := ArrayMesh.new()
	var w := _quad(Vector3.ZERO, Vector3(8, 0, 0), Vector3(0, 6, 0), Vector3(0, 0, 1)); house.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, w); house.surface_set_name(0, "wall")
	var p := _quad(Vector3(1, 1, 0.02), Vector3(1.2, 0, 0), Vector3(0, 1.4, 0), Vector3(0, 0, 1)); house.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, p); house.surface_set_name(1, "pane")
	var sh := _shadow_mesh(house)
	if sh.get_surface_count() != 1 or sh.surface_get_name(0) != "wall": push_error("shadow kept a pane"); quit(1); return
	print("CHEAP_SELFTEST_OK")
	quit(0)
