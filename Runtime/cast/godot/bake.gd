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

## The avatar library: near meshes as they are, far ones as one table for all; sheets compressed (BC1 for colour, BC7 for relief); one picture of colours and measures.
func _people(d: Dictionary) -> Resource:
	var r := Resource.new(); var info: Dictionary = d.meta; var rows := 0; var near := []; var layers: Array[Image] = []; var n: int = info.bodies.size(); var wide := 0
	for i in n: rows = maxi(rows, int(info.bodies[i].rows)); for l in 2: wide = maxi(wide, (d["b%d_l%d_far" % [i, l + 2]] as PackedFloat32Array).size() / 4)
	var far := PackedFloat32Array(); far.resize(wide * n * 2 * 4); var dress := Image.create_empty(64, n, false, Image.FORMAT_RGBAF); var colour: Array[Image] = []; var relief: Array[Image] = []; var sheets := ProjectSettings.globalize_path("res://").path_join("../../cache/runtime/cast/folk/sheet/"); var most := [0, 0]
	for i in n:
		var b: Dictionary = info.bodies[i]; var l := []
		for k in 2:
			var m := ArrayMesh.new(); for h: String in ["", "h"]: if d.has("b%d_l%d%s_p" % [i, k, h]): _skin(m, d, "b%d_l%d%s" % [i, k, h]); m.surface_set_name(m.get_surface_count() - 1, "hair" if h else "body")
			m.custom_aabb = AABB(Vector3(-1.0, -0.1, -1.0), Vector3(2.0, 2.4, 2.0)); l.append(m)
			var q: PackedFloat32Array = d["b%d_l%d_far" % [i, k + 2]]; most[k] = maxi(most[k], q.size() / 8); var at := (i * 2 + k) * wide * 4
			for j in q.size(): far[at + j] = q[j]
		near.append(l); var raw: PackedByteArray = d["b%d_pose" % i]; raw.resize(rows * int(info.bones) * 3 * 8); layers.append(Image.create_from_data(int(info.bones) * 3, rows, false, Image.FORMAT_RGBAH, raw)); var g := RandomNumberGenerator.new(); g.seed = hash(b.name)
		for k in int(info.colours):                                       # top, trousers (a: mean of the own colour, 0 keeps it), cut (hem of shorts, short sleeves, tone of the skin, hair)
			var t: Variant = b.tops[k]; dress.set_pixel(k, i, Color(0, 0, 0, 0) if t == null else _linear(Color(t[0], t[1], t[2]), float(b.top_mean)))
			var v := g.randf_range(0.70, 1.12) if k > 0 else 1.0; t = b.trousers[k]; dress.set_pixel(16 + k, i, Color(v * g.randf_range(0.94, 1.08), v, v * g.randf_range(0.90, 1.08), 0.0) if t == null else _linear(Color(t[0], t[1], t[2]), float(b.legs_mean)))
			t = b.cuts[k]; dress.set_pixel(36 + k, i, Color(t[0], t[1], t[2], t[3]))
		for s in 2: var p: Array = b.feet[s]; dress.set_pixel(32 + s, i, Color(p[0], p[1], p[2], float(b.get("paws", info.feet)[s])))
		dress.set_pixel(34, i, Color(float(b.height), float(b.ankle[0]), float(b.elbow), float(b.wrist))); dress.set_pixel(35, i, _linear(Color(b.skin[0], b.skin[1], b.skin[2]), float(b.back))); dress.set_pixel(52, i, Color(float(b.ankle[1]), 0, 0))
		for w: Array in [["_c.png", colour, Image.COMPRESS_S3TC], ["_n.png", relief, Image.COMPRESS_BPTC]]:
			var im := Image.load_from_file(sheets.path_join(b.name + w[0])); im.convert(Image.FORMAT_RGB8 if w[0] == "_c.png" else Image.FORMAT_RGBA8); im.generate_mipmaps(); im.compress(w[2], Image.COMPRESS_SOURCE_SRGB if w[0] == "_c.png" else Image.COMPRESS_SOURCE_GENERIC); (w[1] as Array).append(im)
		print("person ", b.name)
	var blank := []
	for k in 2:
		var s := []; s.resize(Mesh.ARRAY_MAX); var z := PackedVector3Array(); z.resize(most[k]); s[Mesh.ARRAY_VERTEX] = z; s[Mesh.ARRAY_NORMAL] = z; var uv := PackedVector2Array(); uv.resize(most[k]); s[Mesh.ARRAY_TEX_UV] = uv; var m := ArrayMesh.new(); m.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, s); m.custom_aabb = AABB(Vector3(-1.0, -0.1, -1.0), Vector3(2.0, 2.4, 2.0)); blank.append(m)
	r.set_meta("bags", [_thing(d, "bag0", 1), _thing(d, "bag1", 0)]); var u := _thing(d, "thing", -1)
	r.set_meta("near", near); r.set_meta("blank", blank); r.set_meta("things", u); r.set_meta("poses", layers); r.set_meta("info", info); r.set_meta("dress", dress); r.set_meta("sheet", colour); r.set_meta("relief", relief); r.set_meta("corners", Image.create_from_data(wide, n * 2, false, Image.FORMAT_RGBAF, far.to_byte_array())); return r

static func _linear(c: Color, a: float) -> Color: var q := c.srgb_to_linear(); q.a = a; return q
static func _colours(c: PackedByteArray) -> PackedColorArray:
	var out := PackedColorArray(); out.resize(c.size() / 4)
	for i in out.size(): out[i] = Color8(c[i * 4], c[i * 4 + 1], c[i * 4 + 2], c[i * 4 + 3])
	return out

## Umbrella, phone, cup; bags (behind: 1 sits on the back, 0 beside it). CUSTOM0: bone, is a bag, on the back.
static func _thing(d: Dictionary, k: String, behind: int) -> ArrayMesh:
	var u := ArrayMesh.new(); var s := []; s.resize(Mesh.ARRAY_MAX); s[Mesh.ARRAY_VERTEX] = CastStore.vec3(d[k + "_p"]); s[Mesh.ARRAY_NORMAL] = CastStore.vec3(d[k + "_n"]); s[Mesh.ARRAY_INDEX] = d[k + "_i"]; s[Mesh.ARRAY_COLOR] = _colours(d[k + "_c"]); var j := PackedByteArray(); for x: int in d[k + "_j"]: j.append_array([x, 255 if behind >= 0 else 0, 255 if behind > 0 else 0, 0])
	s[Mesh.ARRAY_CUSTOM0] = j; u.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, s, [], {}, Mesh.ARRAY_CUSTOM_RGBA8_UNORM << Mesh.ARRAY_FORMAT_CUSTOM0_SHIFT); u.custom_aabb = AABB(Vector3(-1.2, -0.1, -1.2), Vector3(2.4, 2.8, 2.4)); return u

static func _skin(m: ArrayMesh, d: Dictionary, k: String) -> void:
	var s := []; s.resize(Mesh.ARRAY_MAX); s[Mesh.ARRAY_VERTEX] = CastStore.vec3(d[k + "_p"]); s[Mesh.ARRAY_NORMAL] = CastStore.vec3(d[k + "_n"]); s[Mesh.ARRAY_INDEX] = d[k + "_i"]; s[Mesh.ARRAY_TEX_UV] = (d[k + "_uv"] as PackedFloat32Array).to_byte_array().to_vector2_array()
	var a: PackedByteArray = d[k + "_ao"]; var leg: PackedByteArray = d[k + "_leg"]; var col := PackedColorArray(); col.resize(a.size()); for i in a.size(): col[i] = Color8(a[i], 255 * leg[i], 0)
	s[Mesh.ARRAY_COLOR] = col; s[Mesh.ARRAY_CUSTOM0] = d[k + "_j"]; s[Mesh.ARRAY_CUSTOM1] = d[k + "_w"]; m.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, s, [], {}, (Mesh.ARRAY_CUSTOM_RGBA8_UNORM << Mesh.ARRAY_FORMAT_CUSTOM0_SHIFT) | (Mesh.ARRAY_CUSTOM_RGBA8_UNORM << Mesh.ARRAY_FORMAT_CUSTOM1_SHIFT))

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
