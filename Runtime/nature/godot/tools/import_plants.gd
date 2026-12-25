extends SceneTree
## NATURE_RAW=1 keeps textures uncompressed (quick on the software rasteriser; never for the Mac).
## godot --headless --path Runtime/nature/test --script res://nature/tools/import_plants.gd -- mesh|tex [name prefix]   (raw files in cache/nature -> .res in cache/nature/built)
func _init():
	var a := OS.get_cmdline_user_args(); var raw := ProjectSettings.globalize_path("res://").path_join("../../../cache/nature/").simplify_path(); var out := raw + "/built/"; var pre := a[1] if a.size() > 1 else ""; var n := 0
	for k in ["mesh", "tex"]: DirAccess.make_dir_recursive_absolute(out + k)
	if "mesh" in a:
		for f in DirAccess.get_files_at(raw + "/mesh"):
			if f.ends_with(".bin") and f.begins_with(pre): mesh(raw + "/mesh/" + f, out + "mesh/" + f.replace(".bin", ".res")); n += 1
	if "tex" in a:
		for f in DirAccess.get_files_at(raw + "/tex"):
			if f.begins_with("ground_"): continue
			if f.ends_with(".rgba") and f.begins_with(pre): tex(raw + "/tex/" + f, out + "tex/" + f.replace(".rgba", ".res")); n += 1
	if "ground" in a:
		var G: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(raw + "/tex/ground.json"))
		for k in ["a", "n"]:     # single images: a saved Texture2DArray comes back empty when it was made headless, so Nature.layers() joins them at load
			for g in G: ResourceSaver.save(image(raw + "/tex/ground_%s_%s.rgba" % [g, k]), out + "tex/ground_%s_%s.res" % [g, k], ResourceSaver.FLAG_COMPRESS if OS.get_environment("NATURE_RAW") == "" else 0); n += 1
	print("imported ", n); quit()
func mesh(p: String, o: String):
	var b := FileAccess.get_file_as_bytes(p); var h := b.decode_s32(0); var H: Dictionary = JSON.parse_string(b.slice(4, 4 + h).get_string_from_utf8()); var at := 4 + h; var m := ArrayMesh.new()
	for q in H.parts:
		var nv := int(q.nv); var ni := int(q.ni); var A := []; A.resize(Mesh.ARRAY_MAX); var take := func(n): var s := b.slice(at, at + n); at += n; return s
		var s := b.slice(at, at + nv * 12); at += nv * 12; A[Mesh.ARRAY_VERTEX] = s.to_vector3_array(); s = b.slice(at, at + nv * 12); at += nv * 12; A[Mesh.ARRAY_NORMAL] = s.to_vector3_array()
		s = b.slice(at, at + nv * 8); at += nv * 8; A[Mesh.ARRAY_TEX_UV] = s.to_vector2_array(); s = b.slice(at, at + nv * 8); at += nv * 8; A[Mesh.ARRAY_TEX_UV2] = s.to_vector2_array()
		s = b.slice(at, at + nv * 16); at += nv * 16; A[Mesh.ARRAY_COLOR] = s.to_color_array(); s = b.slice(at, at + ni * 4); at += ni * 4; A[Mesh.ARRAY_INDEX] = s.to_int32_array()
		var fl := 0; if q.get("side", false): A[Mesh.ARRAY_CUSTOM0] = b.slice(at, at + nv * 4); at += nv * 4; fl = Mesh.ARRAY_CUSTOM_RGBA8_SNORM << Mesh.ARRAY_FORMAT_CUSTOM0_SHIFT
		if q.get("open", false): A[Mesh.ARRAY_CUSTOM1] = b.slice(at, at + nv * 4); at += nv * 4; fl |= Mesh.ARRAY_CUSTOM_RGBA8_SNORM << Mesh.ARRAY_FORMAT_CUSTOM1_SHIFT
		m.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, A, [], {}, fl); m.surface_set_name(m.get_surface_count() - 1, q.mat)
	ResourceSaver.save(m, o, ResourceSaver.FLAG_COMPRESS)
func image(p: String) -> Image:
	var b := FileAccess.get_file_as_bytes(p); var im := Image.create_from_data(b.decode_s32(0), b.decode_s32(4), b.decode_s32(8) > 1, Image.FORMAT_RGBA8, b.slice(12))
	if OS.get_environment("NATURE_RAW") == "": im.compress_from_channels(Image.COMPRESS_BPTC, Image.USED_CHANNELS_RG if p.ends_with("_n.rgba") or p.ends_with("_s.rgba") else Image.USED_CHANNELS_RGBA)      # RG: all channels of the data maps count the same
	return im
func tex(p: String, o: String): ResourceSaver.save(ImageTexture.create_from_image(image(p)), o, ResourceSaver.FLAG_COMPRESS if OS.get_environment("NATURE_RAW") == "" else 0)
