class_name CarShade
## Shadow casters for all cars: one surface without glass, laid a little inside the visible one so that the coarse outline never cuts into the fine one.
static var _look := {}
static var _hulls := {}

static func hull(m: Mesh) -> ArrayMesh:
	if _hulls.has(m): return _hulls[m]
	var p := PackedVector3Array(); var n := PackedVector3Array(); var ix := PackedInt32Array()
	for i in m.get_surface_count():
		if m.surface_get_material(i).resource_name.begins_with("glass"): continue
		var a := m.surface_get_arrays(i); var at := p.size(); p.append_array(a[Mesh.ARRAY_VERTEX]); n.append_array(a[Mesh.ARRAY_NORMAL]); var q: PackedInt32Array = a[Mesh.ARRAY_INDEX]
		for k in q.size(): q[k] += at
		ix.append_array(q)
	if ix.is_empty(): _hulls[m] = null; return null
	var out := []; out.resize(Mesh.ARRAY_MAX); out[Mesh.ARRAY_VERTEX] = p; out[Mesh.ARRAY_NORMAL] = n; out[Mesh.ARRAY_INDEX] = ix; var h := ArrayMesh.new(); h.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, out); _hulls[m] = h; return h

static func caster(inset: float) -> ShaderMaterial:
	if not _look.has(inset):
		var s := ShaderMaterial.new(); s.shader = Shader.new(); s.shader.code = "shader_type spatial; render_mode cull_disabled; void vertex() { VERTEX -= NORMAL * %f; }" % inset; _look[inset] = s
	return _look[inset]

## A node that only casts the shadow of `mesh`, or null when there is nothing solid in it.
static func make(mesh: Mesh, inset: float) -> MeshInstance3D:
	var h := hull(mesh); if h == null: return null
	var m := MeshInstance3D.new(); m.mesh = h; m.set_surface_override_material(0, caster(inset)); m.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_SHADOWS_ONLY; m.gi_mode = GeometryInstance3D.GI_MODE_DISABLED; return m
