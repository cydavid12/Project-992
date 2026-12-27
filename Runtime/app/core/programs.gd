class_name Programs extends RefCounted
## Which programs of the graphics chip a thing in the scene needs, without looking at the chip, and an unseen stand-in that makes the engine build them.
## The engine (4.8, render_forward_clustered.cpp) keeps programs for each pair of SHADER and VERTEX LAYOUT of a mesh; a thing drawn in the picture it comes in waits for them (pipeline_hash_map_rd.h,
## wait_for_pipeline): on Metal seconds for each new pair. So a shader made ready on some triangle of ours helps no mesh with another layout. A pair is written
##   [material, layout, primitive, layout of the shadow mesh or -1, fades 0/1, bones 0/1]      material: path of the shader, "$W/..." inside the built city, "std:..." for the engine's own materials
## core/programs.json lists every pair of city, plants, cars, people and events (made by tests/programs_list.gd); core/warm.gd builds them all before the first picture opens.
const LIST := "res://core/programs.json"
const PRIMITIVE_MESHES := ["BoxMesh", "QuadMesh", "PlaneMesh", "SphereMesh", "CylinderMesh", "CapsuleMesh", "PrismMesh", "TorusMesh", "PointMesh", "TubeTrailMesh", "RibbonTrailMesh"]
var world := ""                  # folder of the built city, for "$W"
var _mats := {}                  # material -> its name in the list
var _made := {}                  # name -> Material, held for good: a shader nobody holds is forgotten together with its programs
var _layouts := {}               # class of an engine mesh -> [layout, primitive]
static var _defaults := {}

func open(path := LIST) -> Array:
	var j: Variant = JSON.parse_string(FileAccess.get_file_as_string(path)) if FileAccess.file_exists(path) else null
	if not j is Dictionary: return []
	return (j.pairs as Array).map(func(q: Array) -> Array: return [str(q[0]), str(q[1]).to_int(), int(q[2]), str(q[3]).to_int(), int(q[4]), int(q[5])])

static func save(pairs: Dictionary, path: String) -> void:
	var lines := PackedStringArray(); var keys := pairs.keys(); keys.sort()
	for k: String in keys:
		var q: Array = pairs[k]; if q[4] == 0 and pairs.has(key([q[0], q[1], q[2], q[3], 1, q[5]])): continue
		lines.append(JSON.stringify([q[0], str(q[1]), q[2], str(q[3]), q[4], q[5]]))      # layouts as text: a number of JSON has only 53 bits
	var f := FileAccess.open(path + ".new", FileAccess.WRITE)
	if f == null: return
	var text := "{\"pairs\": [\n" + ",\n".join(lines) + "\n]}\n"; f.store_string(text); f.close()
	if FileAccess.get_file_as_string(path + ".new") == text: DirAccess.rename_absolute(path + ".new", path)      # a full disk must not cost the list there was
	else: DirAccess.remove_absolute(path + ".new"); push_warning("P992 programs: %s could not be written" % path)

## The pair itself and what it covers: what fades needs everything the same thing standing still needs.
static func covers(q: Array) -> Array: return [q, [q[0], q[1], q[2], q[3], 0, q[5]]] if q[4] else [q]
static func key(q: Array) -> String: return "%s|%x|%d|%x|%d|%d" % q

func name_of(m: Material) -> String:
	if m == null: return "none"
	var id := m.get_instance_id(); if _mats.has(id): return _mats[id]
	var out := ""
	if m is ShaderMaterial:
		var s := (m as ShaderMaterial).shader; if s == null: return ""
		if s.get_mode() != Shader.MODE_SPATIAL: return ""
		out = s.resource_path; var at := out.find("/worlds/")
		if world != "" and out.begins_with(world + "/"): out = "$W" + out.substr(world.length())
		elif at >= 0: out = "$W/" + out.substr(at + 8).get_slice("/", 1) + "/" + "/".join(out.substr(at + 8).split("/").slice(2)) if out.substr(at + 8).count("/") > 1 else out
		if out == "" or "::" in out: out = "code:" + s.code
	elif m is BaseMaterial3D: out = _std(m as BaseMaterial3D)
	else: return ""
	_mats[id] = out; return out

## Only switches and choices change the shader of the engine's own materials; colours, numbers and pictures do not.
static func _std(m: BaseMaterial3D) -> String:
	var c := m.get_class(); var d: Dictionary = _defaults.get(c, {})
	if d.is_empty():
		var o: Object = ClassDB.instantiate(c)
		for p: Dictionary in o.get_property_list(): if p.usage & PROPERTY_USAGE_STORAGE and p.type in [TYPE_BOOL, TYPE_INT] and not p.name in ["render_priority", "resource_local_to_scene", "stencil_reference"]: d[p.name] = int(o.get(p.name))
		_defaults[c] = d
	var out := "std:" + c
	for k: String in d: var v := int(m.get(k)); if v != d[k]: out += ";%s=%d" % [k, v]
	return out

func material(n: String) -> Material:
	if n == "none": return null
	if _made.has(n): return _made[n]
	var m: Material = null
	if n.begins_with("std:"):
		var parts := n.substr(4).split(";"); var b: Object = ClassDB.instantiate(parts[0])
		for p in parts.slice(1): b.set(p.get_slice("=", 0), int(p.get_slice("=", 1)))
		m = b
	else:
		var s: Shader = null
		if n.begins_with("code:"): s = Shader.new(); s.code = n.substr(5)
		else: s = load(path_of(n)) as Shader if ResourceLoader.exists(path_of(n)) else null
		if s: m = ShaderMaterial.new(); m.shader = s
	_made[n] = m; return m

func path_of(n: String) -> String: return n.replace("$W", world)

static func mesh_of(g: GeometryInstance3D) -> Array:
	if g is MeshInstance3D: return [g.mesh]
	if g is MultiMeshInstance3D: return [g.multimesh.mesh] if g.multimesh else []
	if g is GPUParticles3D: return range(g.draw_passes).map(func(i: int) -> Mesh: return g.get_draw_pass_mesh(i))
	if g is CPUParticles3D: return [g.mesh]
	return []

func layout(m: Mesh, i: int) -> Array:
	if m is ArrayMesh: return [m.surface_get_format(i), m.surface_get_primitive_type(i)]
	if not m is PrimitiveMesh: return []
	var k := m.get_class() + ("2" if m.add_uv2 else "")
	if not _layouts.has(k):      # one made here, small, so that nothing in use is fetched back from the chip
		var o: PrimitiveMesh = ClassDB.instantiate(m.get_class()); o.add_uv2 = m.add_uv2; var s := RenderingServer.mesh_get_surface(o.get_rid(), 0); _layouts[k] = [s.format, s.primitive] if s.has("format") and int(s.format) != 0 else []
	return _layouts[k]

## Every pair that this thing needs: key -> [pair, mesh, material]
func of(g: GeometryInstance3D, out := {}) -> Dictionary:
	var fade := int(g.transparency > 0.0 or g.visibility_range_fade_mode == GeometryInstance3D.VISIBILITY_RANGE_FADE_SELF and (g.visibility_range_begin_margin > 0.0 or g.visibility_range_end_margin > 0.0))
	for m: Mesh in mesh_of(g):
		if m == null: continue
		var shadow: ArrayMesh = m.shadow_mesh if m is ArrayMesh else null
		var bones := int(m is ArrayMesh and (m.get_blend_shape_count() > 0 or g is MeshInstance3D and g.skin != null))
		for i in m.get_surface_count():
			var l := layout(m, i); if l.is_empty(): continue
			var mat: Material = g.material_override
			if mat == null and g is MeshInstance3D: mat = g.get_surface_override_material(i)
			if mat == null: mat = m.surface_get_material(i)
			for first: Material in ([mat, g.material_overlay] if g.material_overlay else [mat]):
				var x := first
				while true:
					var n := name_of(x)
					if n != "": var q := [n, l[0], l[1], shadow.surface_get_format(i) if shadow and i < shadow.get_surface_count() else -1, fade, bones]; out[key(q)] = [q, m, x]
					if x == null or x.next_pass == null: break
					x = x.next_pass
	return out

func of_tree(n: Node, out := {}) -> Dictionary:
	if n is GeometryInstance3D: of(n, out)
	for g: GeometryInstance3D in n.find_children("*", "GeometryInstance3D", true, false): of(g, out)
	return out

## Three points of zero size with exactly this layout.
static func _surface(mesh: RID, format: int, primitive: int) -> void:
	var R := RenderingServer; var n := 3; var zero := func(k: int) -> PackedByteArray: var b := PackedByteArray(); b.resize(k); return b
	var d := {"primitive": primitive, "format": format, "vertex_count": n, "aabb": AABB(Vector3.ZERO, Vector3.ONE * 0.01), "vertex_data": zero.call((R.mesh_surface_get_format_vertex_stride(format, n) + R.mesh_surface_get_format_normal_tangent_stride(format, n)) * n)}
	var a := R.mesh_surface_get_format_attribute_stride(format, n) * n; if a > 0: d.attribute_data = zero.call(a)
	var s := R.mesh_surface_get_format_skin_stride(format, n) * n; if s > 0: d.skin_data = zero.call(s)
	if format & Mesh.ARRAY_FORMAT_INDEX: d.index_count = 3; d.index_data = zero.call(6)
	R.mesh_add_surface(mesh, d)

## An unseen thing that needs this pair. The engine starts building with the next drawn frame, in its own threads. -> what to free() later
func stand_in(q: Array, scenario: RID) -> Array[RID]:
	var R := RenderingServer; var m := material(q[0]); if m == null and q[0] != "none": return []
	var mesh := R.mesh_create(); _surface(mesh, q[1], q[2]); var out: Array[RID] = []
	var i := R.instance_create2(mesh, scenario); R.instance_set_visible(i, false); out.append(i); out.append(mesh)
	if q[3] != -1: var sh := R.mesh_create(); _surface(sh, q[3], q[2]); R.mesh_set_shadow_mesh(mesh, sh); out.append(sh)
	if m: R.instance_geometry_set_material_override(i, m.get_rid())
	if q[4]: R.instance_geometry_set_visibility_range(i, 0.0, 100.0, 0.0, 1.0, R.VISIBILITY_RANGE_FADE_SELF)
	if q[5] and int(q[1]) & Mesh.ARRAY_FORMAT_BONES: var sk := R.skeleton_create(); R.skeleton_allocate_data(sk, 1); R.instance_attach_skeleton(i, sk); out.append(sk)
	return out
