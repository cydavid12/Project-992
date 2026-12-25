class_name StreetKit extends RefCounted
## Materials by region, and loading of street GLB files. All methods are static-like; keep one instance per place.
const DIR := "res://streets/"
var region := "miami"
var mats := {}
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
static func conv(name: String, v, sh: Shader):
	if v is Array:
		for u in sh.get_shader_uniform_list():
			if u["name"] == name and u["type"] == TYPE_COLOR: return Color(v[0], v[1], v[2])
			if u["name"] == name and u["type"] == TYPE_VECTOR3I: return Vector3i(v[0], v[1], v[2])
		match v.size():
			2: return Vector2(v[0], v[1])
			3: return Vector3(v[0], v[1], v[2])
			4: return Vector4(v[0], v[1], v[2], v[3])
	return v
## name: wetness puddles rain snow sand, 0..1
func weather(name: String, value: float) -> void:
	for m in mats.values(): m.set_shader_parameter(name, value)
## Loads a GLB from streetmesh.glb() and gives every node its material (node name before ':').
func load_glb(path: String) -> Node3D:
	var d := GLTFDocument.new(); var s := GLTFState.new()
	if d.append_from_file(path, s) != OK: push_error("cannot read " + path); return null
	var root: Node3D = d.generate_scene(s); _dress(root); return root
func _dress(n: Node):
	if n is ImporterMeshInstance3D or n is MeshInstance3D:
		var key := String(n.mesh.surface_get_material(0).resource_name) if n is MeshInstance3D and n.mesh.surface_get_material(0) else String(n.name)
		for k in mats: if key.begins_with(k) and n is MeshInstance3D: n.material_override = mats[k]
	for c in n.get_children(): _dress(c)
