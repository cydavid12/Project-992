extends RefCounted
## Reads bpyless.write_mesh files into meshes with automatic detail levels, and pictures into GPU-compressed textures.
static func read(base: String) -> Dictionary:
	var h: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(base + ".json")); var b := FileAccess.get_file_as_bytes(base + ".bin")
	var out := {}
	for s: Dictionary in h.surfaces:
		var a := []; a.resize(Mesh.ARRAY_MAX); var at: Dictionary = s.at
		var cut := func(k: String) -> PackedByteArray: return b.slice(int(at[k][0]), int(at[k][0]) + int(at[k][1]))
		a[Mesh.ARRAY_VERTEX] = cut.call("v").to_vector3_array(); a[Mesh.ARRAY_NORMAL] = cut.call("n").to_vector3_array(); a[Mesh.ARRAY_INDEX] = cut.call("i").to_int32_array()
		if at.has("uv"): a[Mesh.ARRAY_TEX_UV] = cut.call("uv").to_vector2_array()
		if at.has("uv2"): a[Mesh.ARRAY_TEX_UV2] = cut.call("uv2").to_vector2_array()
		if at.has("col"):
			var q: PackedByteArray = cut.call("col"); var c := PackedColorArray(); c.resize(q.size() / 4)
			for i in c.size(): c[i] = Color8(q[i * 4], q[i * 4 + 1], q[i * 4 + 2], q[i * 4 + 3])
			a[Mesh.ARRAY_COLOR] = c
		if at.has("base"): a[Mesh.ARRAY_CUSTOM0] = cut.call("base")
		out[s.material] = a
	return out

static func mesh(surfaces: Dictionary, mats: Dictionary, lods := true) -> ArrayMesh:
	var m := ImporterMesh.new()
	for n: String in surfaces: m.add_surface(Mesh.PRIMITIVE_TRIANGLES, surfaces[n], [], {}, mats.get(n), n, (Mesh.ARRAY_CUSTOM_RGBA8_UNORM << Mesh.ARRAY_FORMAT_CUSTOM0_SHIFT) if surfaces[n][Mesh.ARRAY_CUSTOM0] != null else 0)
	if lods: m.generate_lods(25.0, 60.0, [])
	return m.get_mesh()

static func texture(path: String, out: String, srgb: bool) -> Texture2D:
	if ResourceLoader.exists(out): return load(out)
	var im := Image.load_from_file(path); im.generate_mipmaps()
	im.compress_from_channels(Image.COMPRESS_BPTC, Image.USED_CHANNELS_RGBA if srgb else Image.USED_CHANNELS_RG)      # RG: all channels of a data map count the same
	var t := ImageTexture.create_from_image(im); ResourceSaver.save(t, out, ResourceSaver.FLAG_COMPRESS); t.take_over_path(out); return t
