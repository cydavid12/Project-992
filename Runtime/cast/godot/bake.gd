extends SceneTree
## Raw arrays of export/ -> resources the app loads without a hitch: godot --headless --path Runtime/app --script res://cast/bake.gd -- <raw folder> [name ...]
const OUT := "res://cast/assets/"
func _init() -> void: _run.call_deferred()

func _run() -> void:
	var a := OS.get_cmdline_user_args(); var dir := a[0]; DirAccess.make_dir_recursive_absolute(ProjectSettings.globalize_path(OUT))
	for f in DirAccess.get_files_at(dir):
		if not f.ends_with(".p9ca") or a.size() > 1 and not f.get_basename() in a: continue
		var d := CastStore.read(dir.path_join(f)); var r: Resource = call("_people" if f.begins_with("people") else "_actor", d); var p := OUT + f.get_basename() + ".res"
		ResourceSaver.save(r, p, ResourceSaver.FLAG_COMPRESS); print("baked ", f.get_basename(), " ", FileAccess.get_file_as_bytes(p).size() / 1024, " KB")
	quit()

static func surface(m: ArrayMesh, d: Dictionary, k: String) -> void:
	var s := []; s.resize(Mesh.ARRAY_MAX); s[Mesh.ARRAY_VERTEX] = CastStore.vec3(d[k + "_p"]); s[Mesh.ARRAY_NORMAL] = CastStore.vec3(d[k + "_n"]); s[Mesh.ARRAY_INDEX] = d[k + "_i"]
	var c: PackedByteArray = d[k + "_c"]; var col := PackedColorArray(); col.resize(c.size() / 4)
	for i in col.size(): col[i] = Color8(c[i * 4], c[i * 4 + 1], c[i * 4 + 2], c[i * 4 + 3])
	s[Mesh.ARRAY_COLOR] = col; s[Mesh.ARRAY_CUSTOM0] = d[k + "_j"]; s[Mesh.ARRAY_CUSTOM1] = d[k + "_w"]
	m.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, s, [], {}, (Mesh.ARRAY_CUSTOM_RGBA8_UNORM << Mesh.ARRAY_FORMAT_CUSTOM0_SHIFT) | (Mesh.ARRAY_CUSTOM_RGBA8_UNORM << Mesh.ARRAY_FORMAT_CUSTOM1_SHIFT))

func _people(d: Dictionary) -> Resource:
	var r := Resource.new(); var info: Dictionary = d.meta; var rows := 0; var meshes := []; var layers: Array[Image] = []; var pal := PackedByteArray()
	for b: Dictionary in info.bodies: rows = maxi(rows, int(b.rows))
	for i in info.bodies.size():
		var l := []
		for k in int(info.levels):
			var m := ArrayMesh.new(); surface(m, d, "b%dl%d" % [i, k]); m.custom_aabb = AABB(Vector3(-1.0, -0.1, -1.0), Vector3(2.0, 2.4, 2.0)); l.append(m)
		meshes.append(l); var raw: PackedByteArray = d["b%d_pose" % i]; raw.resize(rows * int(info.bones) * 3 * 8)
		layers.append(Image.create_from_data(int(info.bones) * 3, rows, false, Image.FORMAT_RGBAH, raw)); pal.append_array((d["b%d_pal" % i] as PackedFloat32Array).to_byte_array())
	var u := ArrayMesh.new(); surface(u, d, "umb"); u.custom_aabb = AABB(Vector3(-1.0, -0.1, -1.0), Vector3(2.0, 2.6, 2.0))
	r.set_meta("meshes", meshes); r.set_meta("umbrella", u); r.set_meta("poses", layers); r.set_meta("info", info)
	r.set_meta("palette", Image.create_from_data(info.slots.size(), info.bodies.size() * int(info.colours), false, Image.FORMAT_RGBAF, pal)); return r

func _actor(d: Dictionary) -> Resource:
	var r := Resource.new(); var m: Dictionary = d.meta; var box: Array = m.box; var bb := AABB(Vector3(box[0][0], box[0][1], box[0][2]), Vector3(box[1][0] - box[0][0], box[1][1] - box[0][1], box[1][2] - box[0][2])).grow(0.5); var rigid := []; var bend := []
	for l in 2:
		if d.has("r%d_p" % l): var a := ArrayMesh.new(); surface(a, d, "r%d" % l); a.custom_aabb = bb; rigid.append(a)
		if d.has("b_p"):
			if l == 1: d.b_i = d.b_i1
			var a := ArrayMesh.new(); surface(a, d, "b"); a.custom_aabb = bb; bend.append(a)
	var t := int(m.frames); r.set_meta("rigid", rigid); r.set_meta("bend", bend); r.set_meta("info", m)
	r.set_meta("tracks", Image.create_from_data(int(m.pieces) * 3, t, false, Image.FORMAT_RGBAF, (d.tracks as PackedFloat32Array).to_byte_array()))
	r.set_meta("look", Image.create_from_data(int(m.slots), t + 1, false, Image.FORMAT_RGBAF, (d.look as PackedFloat32Array).to_byte_array()))
	if d.has("vat_p"): r.set_meta("vat_p", Image.create_from_data(int(m.vat_width), int(m.vat_rows) * t, false, Image.FORMAT_RGBAH, d.vat_p)); r.set_meta("vat_n", Image.create_from_data(int(m.vat_width), int(m.vat_rows) * t, false, Image.FORMAT_RGBA8, d.vat_n))
	return r
