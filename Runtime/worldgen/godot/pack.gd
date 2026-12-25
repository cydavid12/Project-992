extends SceneTree
## Engine pack: cache/worldgen/<slug>/tiles/*.glb -> <out>/<slug>/world.json, tile scenes and shared materials (binary, ready for the streamer).
## Files name each other by full path, so <out> must be the place they are used from: user://worlds (default of the app) or res://world.
## Not with --headless: that renderer drops the positions of all instances.
##   godot --path Runtime/app --script <abs>/pack.gd -- <slug> <cache/worldgen> <out> [x0,y0,x1,y1] [--mats]
const FAR := [170.0, 620.0, 1500.0, 9000.0]
var slug := ""; var src := ""; var out := ""; var here := ""
var mats := {}; var tex_bytes := 0; var info_tile := 256.0; var _tile_script: GDScript

func _init() -> void: _run.call_deferred()
func _run() -> void:
	if DisplayServer.get_name() == "headless": push_error("pack.gd needs a renderer, not --headless"); quit(1); return
	var a := OS.get_cmdline_user_args(); slug = a[0]; src = a[1]; out = a[2].path_join(a[0]); here = (get_script() as Script).resource_path.get_base_dir()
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

func _shader(n: String) -> Shader:
	var p := out.path_join("shared/%s.gdshader" % n)
	var dir := here.path_join("shaders")
	if FileAccess.file_exists(_place("shaders/%s.gdshader" % n)): dir = _place("shaders")
	var s := FileAccess.get_file_as_string(dir.path_join(n + ".gdshader"))
	for i in ["common", "wallfn", "roomfn", "bounce"]: s = s.replace("#include " + i, FileAccess.get_file_as_string(here.path_join("shaders").path_join(i + ".inc")))
	var sh := Shader.new(); sh.code = s
	p = out.path_join("shared/%s_shader.res" % n)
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
	var names := ground.keys() + plain.keys() + ["furniture", "furniture_pane", "grime"] + extra.keys()
	if not fresh:
		for n: String in names: if FileAccess.file_exists(out.path_join("shared/%s.res" % n)): mats[n] = load(out.path_join("shared/%s.res" % n))
		return
	var sh := {}; var tx := {}
	for n in ["ground", "paint", "wall", "facade", "pane", "trim", "glass", "awning", "sign", "sheet", "deck_inside", "pool"]: sh[n] = _shader(n)
	var noise := _texture("noise_a")
	var get_t := func(s: String) -> Texture2D:
		if not tx.has(s): tx[s] = _texture(s)
		return tx[s]
	for n: String in ground:
		var g: Array = ground[n]; var m := ShaderMaterial.new(); m.shader = sh.ground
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
	if FileAccess.file_exists(src.path_join("shared/tex/grime_decals_a.png")):      # wg_grime.py: leaks and rust, multiplied over the finished wall, before any glass or rain
		var gm := ShaderMaterial.new(); gm.shader = _shader("grime"); gm.set_shader_parameter("a_t", _texture("grime_decals_a")); gm.render_priority = -2; _keep("grime", gm)
	_streets()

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

func _none() -> Material:
	var m := StandardMaterial3D.new(); m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA; m.albedo_color = Color(0, 0, 0, 0); return m

## Meshes of a .glb by node name, with the shared materials. Positions keep full precision for the ground, half size for the rest.
func read_glb(path: String, own := {}) -> Dictionary:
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
			m.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arr, [], {}, fl)
			var k := m.get_surface_count() - 1
			m.surface_set_name(k, name)
			var use: Variant = own.get(name, mats.get(name)) if not (n.name == "bridges" and name == "road_concrete") else _deck()
			if use == null and name == "grime": use = _none()      # atlas not made: nothing to see instead of white squares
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
	var g := read_glb(d.path_join(l.file + ".glb"), own)
	for n: String in g:
		var mi := MeshInstance3D.new(); mi.name = n; mi.mesh = g[n][0]; bytes += g[n][1]
		mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF if n == "ground" and level > 0 else GeometryInstance3D.SHADOW_CASTING_SETTING_ON
		mi.gi_mode = GeometryInstance3D.GI_MODE_STATIC
		root.add_child(mi); mi.owner = root
	var ij := FileAccess.get_file_as_string(d.path_join(l.file + ".json"))
	var inst: Dictionary = JSON.parse_string(ij) if ij != "" else {}
	if inst.has("plants"):                                         # only places with their own tree data; elsewhere res://nature/nature_world.gd loads the plants
		root.set_script(_tile_script)
		var pl := {}; var np := 0
		for k: String in inst.plants: pl[k] = PackedFloat32Array(inst.plants[k]); np += pl[k].size()
		root.set("corner", [float(t.x) * info_tile, 0.0, float(t.y) * info_tile]); root.set("plants", pl); inst.erase("plants"); bytes += np * 4
	for k: String in inst: bytes += _instances(root, k, inst[k], level)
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
