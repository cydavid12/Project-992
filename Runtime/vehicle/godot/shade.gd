class_name CarShade
## Shadow casters for all cars: one surface without glass, laid a little inside the visible one so that the coarse outline never cuts into the fine one.
## Kept on the mesh itself, so it goes when the mesh goes.

## rider: false leaves out the points marked as people (COLOR.b 3 and 4), for a parked bike.
static func hull(m: Mesh, inset: float, rider := true) -> ArrayMesh:
	var key := "hull" if rider else "hull_empty"; if m.has_meta(key): return m.get_meta(key)
	var p := PackedVector3Array(); var n := PackedVector3Array(); var ix := PackedInt32Array()
	for i in m.get_surface_count():
		if m.surface_get_material(i).resource_name.begins_with("glass"): continue
		var a := m.surface_get_arrays(i); var at := p.size(); p.append_array(a[Mesh.ARRAY_VERTEX]); n.append_array(a[Mesh.ARRAY_NORMAL]); var q: PackedInt32Array = a[Mesh.ARRAY_INDEX]
		if not rider and a[Mesh.ARRAY_COLOR] != null:
			var who: PackedColorArray = a[Mesh.ARRAY_COLOR]; var left := PackedInt32Array()
			for k in range(0, q.size(), 3): var c := roundi(who[q[k]].b * 255.0); if c != 3 and c != 4: left.append_array([q[k], q[k + 1], q[k + 2]])
			q = left
		for k in q.size(): q[k] += at
		ix.append_array(q)
	if ix.is_empty(): return null
	var out := []; out.resize(Mesh.ARRAY_MAX); out[Mesh.ARRAY_VERTEX] = p; out[Mesh.ARRAY_NORMAL] = n; out[Mesh.ARRAY_INDEX] = ix; var h := ArrayMesh.new(); h.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, out); h.surface_set_material(0, caster(inset)); m.set_meta(key, h); return h

static func caster(inset: float) -> ShaderMaterial:
	var s := ShaderMaterial.new(); s.shader = Shader.new(); s.shader.code = "shader_type spatial; render_mode cull_disabled;\n#include \"res://vehicle/shaders/crush.gdshaderinc\"\nvoid vertex() { damage(VERTEX, NORMAL, 0.0, vec2(0.0)); VERTEX -= NORMAL * %f; }" % inset; return s

## A node that only casts the shadow of `mesh`, or null when there is nothing solid in it.
static func make(mesh: Mesh, inset: float) -> MeshInstance3D:
	var h := hull(mesh, inset); if h == null: return null
	var m := MeshInstance3D.new(); m.mesh = h; m.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_SHADOWS_ONLY; m.gi_mode = GeometryInstance3D.GI_MODE_DISABLED; return m
