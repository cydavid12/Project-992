class_name StreetKit extends RefCounted
## Materials by region, and loading of street GLB files. All methods are static-like; keep one instance per place.
const DIR := "res://streets/"
var region := "miami"
var mats := {}
var info := {}
var _lib := {}
func _init(place := "miami"):
	region = place
	var all: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(DIR + "regions.json"))
	var cfg: Dictionary = all.get(place, all["miami"])
	for k in ["road", "marks", "pave"]:
		var m := ShaderMaterial.new(); m.shader = load(DIR + k + ".gdshader")
		for t in ["road_ah", "road_nra", "pave_ah", "pave_nra", "macro_ah", "decal_ah", "decal_nra", "wear", "glyph"]:
			m.set_shader_parameter(t + ("_tex" if t in ["wear", "glyph"] else ""), load(DIR + "gen/" + t + ".res"))
		var P: Dictionary = {}
		if k == "marks": P.merge(cfg["road"], true)
		P.merge(cfg.get(k, {}), true)
		for p in P: m.set_shader_parameter(p, conv(p, P[p], m.shader))
		mats[k] = m
	var f := ShaderMaterial.new(); f.shader = load(DIR + "furniture.gdshader"); f.set_shader_parameter("macro_ah", load(DIR + "gen/macro_ah.res")); f.set_shader_parameter("signs_tex", load(DIR + "gen/signs.res"))
	var rects: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(DIR + "gen/signs.json")); var b: Array[Vector4] = []
	for i in 16: var u: Array = rects["blade_%02d" % i]["uv"]; b.append(Vector4(u[0], u[1], u[2], u[3]))
	f.set_shader_parameter("blades", b); mats["furniture"] = f
	var pn := ShaderMaterial.new(); pn.shader = load(DIR + "pane.gdshader"); mats["pane"] = pn
	info = JSON.parse_string(FileAccess.get_file_as_string(DIR + "gen/furniture.json"))
static func conv(name: String, v, sh: Shader):
	if v is Array:
		for u in sh.get_shader_uniform_list():
			if u["name"] == name and u["type"] == TYPE_COLOR: return Color(v[0], v[1], v[2])
			if u["name"] == name and u["type"] == TYPE_VECTOR3I: return Vector3i(v[0], v[1], v[2])
		match v.size():
			2: return Vector2(v[0], v[1])
			3: return Vector3(v[0], v[1], v[2])
			4: return Vector4(v[0], v[1], v[2], v[3])
	elif v is float:   # JSON knows no whole numbers. A whole-number uniform fed with 5.0 looks right until the material is copied or saved: then it falls back to its default
		for u in sh.get_shader_uniform_list():
			if u["name"] == name and u["type"] == TYPE_INT: return int(v)
	return v
## name: wetness puddles rain snow sand, 0..1
func weather(name: String, value: float) -> void:
	for k in mats:
		if k != "pane": mats[k].set_shader_parameter(name, value)
## Loads a GLB from streetmesh.glb() and gives every node its material (node name before ':').
func load_glb(path: String) -> Node3D:
	var d := GLTFDocument.new(); var s := GLTFState.new()
	if d.append_from_file(path, s) != OK: push_error("cannot read " + path); return null
	var root: Node3D = d.generate_scene(s); _dress(root); return root
func _dress(n: Node):
	if n is ImporterMeshInstance3D or n is MeshInstance3D:
		var key := String(n.mesh.surface_get_material(0).resource_name) if n is MeshInstance3D and n.mesh.surface_get_material(0) else String(n.name)
		for k in mats:
			if key.begins_with(k) and n is MeshInstance3D:
				n.material_override = mats[k]
				if k != "pave": n.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF   # overlays must never cast: their view-ray shift would shade the road
	for c in n.get_children(): _dress(c)

## Night light level for lamps and lit signs, 0..1.
func set_night(v: float) -> void: mats["furniture"].set_shader_parameter("night", v)
## Meshes of one asset: [{mesh, pane, lod}] from res://streets/gen/furniture/<name>.glb
func meshes(asset: String) -> Array:
	if _lib.has(asset): return _lib[asset]
	var d := GLTFDocument.new(); var st := GLTFState.new(); var out := []
	if d.append_from_file(DIR + "gen/furniture/" + asset + ".glb", st) != OK: push_error("no asset " + asset); return out
	var r := d.generate_scene(st)
	for n in r.get_children(): out.append({"mesh": n.mesh, "pane": String(n.name).ends_with("_pane"), "lod": int(String(n.name).get_slice("_LOD", 1).left(1))})
	r.free(); _lib[asset] = out; return out
## Instances from a placement file: {"items": {asset: [[x, y_up, z, yaw_deg, scale, state, seed, blade, wear, pitch_deg, roll_deg], ...]}} in Godot axes.
## One MultiMesh per asset, LOD and 96 m cell; LOD ranges from furniture.json. collide: adds one StaticBody3D with simple shapes.
func furnish(path: String, collide := false, cell := 96.0) -> Node3D:
	var root := Node3D.new(); root.name = "furniture"; var P: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(path))["items"]
	var body: StaticBody3D = null
	if collide: body = StaticBody3D.new(); root.add_child(body)
	for a in P:
		var bins := {}
		for it in P[a]:
			var k := Vector2i(floori(it[0] / cell), floori(it[2] / cell))
			if not bins.has(k): bins[k] = []
			bins[k].append(it)
		var R: Array = info[a]["lod"]
		for k in bins:
			var L: Array = bins[k]; var o := Vector3((k.x + .5) * cell, 0, (k.y + .5) * cell)
			for m in meshes(a):
				var mm := MultiMesh.new(); mm.transform_format = MultiMesh.TRANSFORM_3D; mm.use_custom_data = true; mm.mesh = m["mesh"]; mm.instance_count = L.size()
				for i in L.size():
					var t: Array = L[i]; var b := Basis.from_euler(Vector3(deg_to_rad(t[9]), deg_to_rad(t[3]), deg_to_rad(t[10]))).scaled(Vector3.ONE * float(t[4]))
					mm.set_instance_transform(i, Transform3D(b, Vector3(t[0], t[1], t[2]) - o)); mm.set_instance_custom_data(i, Color(t[5], t[6], t[7], t[8]))
				var n := MultiMeshInstance3D.new(); n.multimesh = mm; n.position = o; n.material_override = mats["pane" if m["pane"] else "furniture"]; n.name = "%s_%d_%d_%d" % [a, k.x, k.y, m["lod"]]
				var l: int = m["lod"]; var pad := cell * .5; n.visibility_range_begin = 0. if l == 0 else R[l - 1] + pad; n.visibility_range_end = R[l] + pad; n.visibility_range_begin_margin = 4.; n.visibility_range_end_margin = 4.; n.visibility_range_fade_mode = GeometryInstance3D.VISIBILITY_RANGE_FADE_DISABLED
				if l == 2 or m["pane"]: n.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
				root.add_child(n)
			if body:
				for t in L: _collide(body, a, t)
	return root
func _collide(body: StaticBody3D, a: String, t: Array):
	var T := Transform3D(Basis(Vector3.UP, deg_to_rad(t[3])).scaled(Vector3.ONE * float(t[4])), Vector3(t[0], t[1], t[2]))
	for c in info[a]["collision"]:
		var v: Array = c["a"]; var s := CollisionShape3D.new(); var p: Vector3
		if c["shape"] == "box":
			var b := BoxShape3D.new(); b.size = Vector3(v[3], v[5], v[4]); s.shape = b; p = Vector3(v[0], v[2], -v[1])
		else:
			var y := CylinderShape3D.new(); y.radius = v[4]; y.height = v[3] - v[2]; s.shape = y; p = Vector3(v[0], (v[2] + v[3]) * .5, -v[1])
		s.transform = T * Transform3D(Basis(), p); body.add_child(s)
