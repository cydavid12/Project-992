class_name Nature
extends RefCounted
## Loads plants and builds instanced groups. See Runtime/nature/API.md.
const HOME := "res://nature_assets/"            # link or copy of cache/nature/built
const VARIANTS := 4
static var _mats := {}
static var _mesh := {}
static var _info := {}
static var _g := false
static var rock_layer := "rock_alps"; static var foot_layer := "soil"; static var rock_tint := Color(1, 1, 1)          # set by NatureTerrain before plants load

static func globals() -> void:
	if _g: return
	_g = true
	var V := RenderingServer
	for g in [["nature_lod", V.GLOBAL_VAR_TYPE_FLOAT, 1.], ["nature_reach", V.GLOBAL_VAR_TYPE_FLOAT, 1.], ["p992_wind", V.GLOBAL_VAR_TYPE_VEC2, Vector2(3., 1.5)], ["p992_time", V.GLOBAL_VAR_TYPE_FLOAT, 0.], ["p992_drift", V.GLOBAL_VAR_TYPE_VEC2, Vector2.ZERO], ["p992_origin", V.GLOBAL_VAR_TYPE_VEC3, Vector3.ZERO], ["p992_snow", V.GLOBAL_VAR_TYPE_FLOAT, 0.], ["p992_plain", V.GLOBAL_VAR_TYPE_FLOAT, 1e6], ["p992_wetness", V.GLOBAL_VAR_TYPE_FLOAT, 0.]]:
		if not ProjectSettings.has_setting("shader_globals/" + g[0]): V.global_shader_parameter_add(g[0], g[1], g[2])

static var _cut := {}; static var _aa := false          # materials with a cut-out edge
static func _shader(n: String, cut := false) -> Shader: return load("res://nature/shaders/%s%s.gdshader" % [n.trim_suffix("_solid") if cut and _aa else n, "_msaa" if cut and _aa else ""])
## Cut-out edges as covered samples while the viewport has MSAA; without it they are resolved by the temporal filter. NatureField calls it with the viewport's setting.
static func msaa(on: bool) -> void:
	if on == _aa: return
	_aa = on
	for m: ShaderMaterial in _cut: m.shader = _shader(_cut[m], true)

static func info() -> Dictionary:
	if _info.is_empty(): _info = JSON.parse_string(FileAccess.get_file_as_string(HOME + "species.json"))
	return _info
static func ranges(sp: String) -> Array:         # far limits of LOD 0, 1, 2 and of the impostor, metres
	return info()[sp]["lod"]

static func material(mat: String, sp: String, lod: int, bake := 0, shadow := false, fade := true) -> ShaderMaterial:
	var key := "%s|%s|%d|%d|%s|%s" % [mat, sp, lod, bake, shadow, fade]
	if _mats.has(key): return _mats[key]
	var d: Dictionary = info()["_materials"].get(mat, info()["_materials"]["bark.twig"]); var m := ShaderMaterial.new(); var kind: String = d["shader"] + ("_solid" if d["shader"] in ["leaf", "bark"] and bake == 0 and (shadow or not fade) else ""); m.shader = _shader(kind, d["shader"] == "leaf" and d.get("p", {}).get("card", false) and bake == 0 and not shadow)
	for k in d.get("p", {}): var v = d["p"][k]; m.set_shader_parameter(k, Color(v) if v is String else v)
	for k in d.get("t", {}): m.set_shader_parameter(k, load(HOME + "tex/%s.res" % d["t"][k]))
	if d["shader"] == "rock":
		var G: Dictionary = info()["_ground"]
		for q in [["ground_a", layers("a")], ["ground_n", layers("n")], ["layer", int(G[rock_layer].i)], ["foot", int(G[foot_layer].i)]]: m.set_shader_parameter(q[0], q[1])
	var r: Array = ranges(sp) if info().has(sp) else [0, 0, 0, 0]
	m.set_shader_parameter("height", info()[sp]["height"] if info().has(sp) else 1.); m.set_shader_parameter("lod_range", Vector2(0. if lod == 0 else r[lod - 1], r[mini(lod, 3)]) if bake == 0 and not shadow and lod < 3 else Vector2.ZERO)
	var mid: float = info()[sp].get("mid", 0.) if info().has(sp) and bake == 0 and not shadow else 0.          # palms: level 4, half of level 2, stands between it and the far picture
	if mid > 0. and (lod == 2 or lod == 4): m.set_shader_parameter("lod_range", Vector2(r[1], mid) if lod == 2 else Vector2(mid, r[2]))
	if (lod == 4 or lod == 2 and mid == 0.) and info().has(sp): m.set_shader_parameter("lod_least", Vector2(0., info()[sp].get("least", 0.))); m.set_shader_parameter("ends", bake == 0 and not shadow and not info()[sp].has("imp"))
	m.set_shader_parameter("bake", bake); m.render_priority = {"bark": -1}.get(d["shader"], 0)          # the engine sorts by it: what hides leaves comes first
	if d["shader"] == "leaf" and d.get("p", {}).get("card", false) and bake == 0 and not shadow: _cut[m] = kind
	_mats[key] = m; return m

## Another copy of a mesh, for another material. Read from the file again and never `duplicate()`: the engine keeps a mesh on the graphics chip only, and a copy fetched it back buffer by
## buffer, each time after everything in flight was drawn: a palm has nine buffers and five copies, and a new kind on the way stopped the picture that often.
static var _spare := {}; static var _lock := Mutex.new()          # "liveoak_0_2" -> copies a worker thread has read already
static func _own(key: String) -> ArrayMesh:
	_lock.lock(); var l: Array = _spare.get(key, []); var m: ArrayMesh = l.pop_back() if not l.is_empty() else null; _lock.unlock()
	return m if m else ResourceLoader.load(HOME + "mesh/%s.res" % key, "ArrayMesh", ResourceLoader.CACHE_MODE_IGNORE) as ArrayMesh
## Reads the copies all sets of a kind ("liveoak|0") will ask for (NatureField._node). May run on a worker thread; does a kind once.
static var _read := {}; static var _hold := {}
static func prepare(k: String) -> void:
	_lock.lock(); var done := _read.has(k); _read[k] = true; _lock.unlock()
	if done or not info().has(k.get_slice("|", 0)): return
	var I: Dictionary = info()[k.get_slice("|", 0)]; var want := [0, 1, 2] + ([4] if I.has("mid") else []) + ([2] if I.height > .3 else []) + ([int(I.get("shade", 2))] if I.height > .3 and int(I.get("shade", 2)) != 2 else [])
	for l: int in want:
		var key := k.replace("|", "_") + "_%d" % l; if not ResourceLoader.exists(HOME + "mesh/%s.res" % key): continue
		var m := ResourceLoader.load(HOME + "mesh/%s.res" % key, "ArrayMesh", ResourceLoader.CACHE_MODE_IGNORE)
		var look := []          # the pictures and programs its materials will ask for, so that the main thread finds them in memory
		for i in m.get_surface_count(): var d: Dictionary = info()["_materials"].get(m.surface_get_name(i), {}); for t: String in d.get("t", {}).values(): look.append(load(HOME + "tex/%s.res" % t))
		_lock.lock(); _hold[key] = look; if not _spare.has(key): _spare[key] = []
		_spare[key].append(m); _lock.unlock()
	if I.has("imp"): var l := []; for q in ["a", "n", "s"]: l.append(load(HOME + "tex/imp_%s_%s.res" % [k.replace("|", "_"), q])); _lock.lock(); _hold[k] = l; _lock.unlock()

static func mesh(sp: String, variant: int, lod: int, bake := 0, shadow := false, fade := true) -> Mesh:
	var key := "%s_%d_%d" % [sp, variant, lod]; var k2 := key + ("b%d" % bake if bake else "") + ("s" if shadow else "") + ("" if fade else "w")
	if not _mesh.has(k2):
		var m: ArrayMesh = _own(key) if bake or shadow or not fade else load(HOME + "mesh/%s.res" % key)
		for s in m.get_surface_count(): m.surface_set_material(s, material(m.surface_get_name(s), sp, lod, bake, shadow, fade))
		_mesh[k2] = m
	return _mesh[k2]

## Instanced plants. items: Array of {v:int, x:Transform3D, hue:0..1, dry:0..1}. Group items into cells of about 48 m (trees) before calling, one call per cell and species.
static func group(sp: String, items: Array, impostor := true, shadows := true) -> Node3D:
	var root := Node3D.new(); root.name = sp; var by := {}; var box := AABB(items[0].x.origin, Vector3.ZERO)
	for i in items: by.get_or_add(int(i.v), []).append(i); box = box.expand(i.x.origin)
	root.position = box.get_center(); var r := ranges(sp); var rad: float = box.size.length() * .5 + info()[sp]["height"]
	for v in by:
		for lod in range(4 if impostor else 3):
			var mm := MultiMesh.new(); mm.transform_format = MultiMesh.TRANSFORM_3D; mm.use_custom_data = true; mm.mesh = mesh(sp, v, lod) if lod < 3 else impostor_mesh(sp, v); mm.instance_count = by[v].size()
			for n in by[v].size(): var i = by[v][n]; mm.set_instance_transform(n, i.x.translated(-root.position)); mm.set_instance_custom_data(n, Color(i.get("hue", .5), i.get("dry", 0.), fposmod(i.x.origin.x * 7.13 + i.x.origin.z * 3.71, 1.), 0.))
			var g := MultiMeshInstance3D.new(); g.multimesh = mm; g.name = "v%d_lod%d" % [v, lod]; root.add_child(g)
			var last := lod == 3 or (not impostor and lod == 2); g.visibility_range_begin = 0. if lod == 0 else maxf(0., r[lod - 1] * .9 - rad); g.visibility_range_end = 0. if last and r[lod] <= 0 else r[lod] * 1.06 + rad
			g.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON if shadows and lod < 3 else GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
			g.extra_cull_margin = 1.5; if lod == 0: g.set_meta("near", true)
	return root

static func impostor_mesh(sp: String, v: int) -> Mesh:
	var key := "%s_%d_imp" % [sp, v]
	if not _mesh.has(key):
		var d: Dictionary = info()[sp]["imp"][v]; var q := _card(d.get("bands", [[0., 1., .5]])); var m := ShaderMaterial.new(); m.shader = _shader("impostor", true)
		m.set_shader_parameter("tex_a", load(HOME + "tex/imp_%s_%d_a.res" % [sp, v])); m.set_shader_parameter("tex_n", load(HOME + "tex/imp_%s_%d_n.res" % [sp, v])); m.set_shader_parameter("tex_s", load(HOME + "tex/imp_%s_%d_s.res" % [sp, v])); m.set_shader_parameter("size", Vector2(d["w"], d["h"]))
		var far: ArrayMesh = load(HOME + "mesh/%s_%d_2.res" % [sp, v]); for s in far.get_surface_count(): var mat: Dictionary = info()["_materials"].get(far.surface_get_name(s), {}); if mat.get("shader") == "leaf": m.set_shader_parameter("through", mat.p.get("through", .5)); break
		m; m.set_shader_parameter("mid", d["y"])
		m.set_shader_parameter("lod_range", Vector2(ranges(sp)[2], 0.)); m.set_shader_parameter("lod_least", Vector2(info()[sp].get("least", 0.), 0.)); m.set_shader_parameter("rows", float(d.get("rows", 4))); m.set_shader_parameter("thin", 1. if sp.begins_with("palm") else 0.); m.set_shader_parameter("turn_mix", .3 if d.get("rows", 4) == 4 else .12); q.surface_set_material(0, m); _cut[m] = "impostor"; q.custom_aabb = AABB(Vector3(-d["w"] / 2, 0, -d["w"] / 2), Vector3(d["w"], d["h"], d["w"])); _mesh[key] = q
	return _mesh[key]

## The card of a far plant, cut to the outline of its pictures: [top, bottom, half width] per band, as parts of the picture
static func _card(bands: Array) -> ArrayMesh:
	var v := PackedVector3Array(); var u := PackedVector2Array(); var n := PackedVector3Array(); var ix := PackedInt32Array(); var A := []; A.resize(Mesh.ARRAY_MAX)
	for b in bands:
		var i := v.size(); var w: float = minf(b[2], .5); for c in [[-w, b[0]], [w, b[0]], [w, b[1]], [-w, b[1]]]: v.append(Vector3(c[0], .5 - c[1], 0.)); u.append(Vector2(c[0] + .5, c[1])); n.append(Vector3.BACK)
		ix.append_array([i, i + 1, i + 2, i, i + 2, i + 3])
	A[Mesh.ARRAY_VERTEX] = v; A[Mesh.ARRAY_TEX_UV] = u; A[Mesh.ARRAY_NORMAL] = n; A[Mesh.ARRAY_INDEX] = ix; var m := ArrayMesh.new(); m.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, A); return m

## The ground layers as one texture array ("a": colour + height, "n": normal, roughness, occlusion)
static func layers(k: String) -> Texture2DArray:
	if not _mats.has("layers" + k):
		var L: Array[Image] = []; for g in info()["_ground"]: L.append(load(HOME + "tex/ground_%s_%s.res" % [g, k]))
		var t := Texture2DArray.new(); t.create_from_images(L); _mats["layers" + k] = t
	return _mats["layers" + k]
