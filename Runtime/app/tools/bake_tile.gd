extends SceneTree
## Turn .glb files into streamable tiles: LODs, tangents, mipmaps, GPU-compressed textures (BC7/BC5: Apple silicon Macs read them). Editor build only.
##   godot --headless --path Runtime/app -s tools/bake_tile.gd -- --in=<a.glb|folder> --out=<folder> [--max-texture=2048]
## Prints one line per file with the memory figure for `bytes` in world.json.
func _init() -> void:
	var o := Options.new(); var src := o.text("in"); var out := o.text("out"); var cap := int(o.num("max-texture", 2048)); var bad := 0
	var files: Array = [src] if src.ends_with(".glb") else Array(DirAccess.get_files_at(src)).filter(func(f: String) -> bool: return f.ends_with(".glb")).map(func(f: String) -> String: return src.path_join(f))
	DirAccess.make_dir_recursive_absolute(out)
	for f: String in files:
		var doc := GLTFDocument.new(); var st := GLTFState.new(); st.handle_binary_image_mode = GLTFState.HANDLE_BINARY_IMAGE_MODE_EMBED_AS_UNCOMPRESSED
		if doc.append_from_file(f, st) != OK: push_error("cannot read " + f); bad += 1; continue
		var node := doc.generate_scene(st); var seen := {}; var total := [0]
		_convert(node, seen, total, cap); _own(node, node)
		var p := PackedScene.new(); p.pack(node); var to := out.path_join(f.get_file().get_basename() + ".scn")
		if ResourceSaver.save(p, to, ResourceSaver.FLAG_COMPRESS) != OK: bad += 1
		print("P992 tile ", to, " bytes ", total[0]); node.free()
	quit(1 if bad else 0)

func _own(n: Node, r: Node) -> void:
	for c in n.get_children(): c.owner = r; _own(c, r)

func _convert(n: Node, seen: Dictionary, total: Array, cap: int) -> void:
	if n is MeshInstance3D and n.mesh:
		if not seen.has(n.mesh): seen[n.mesh] = _mesh(n.mesh, seen, total, cap)
		n.mesh = seen[n.mesh]
	for c in n.get_children(): _convert(c, seen, total, cap)

func _mesh(m: ArrayMesh, seen: Dictionary, total: Array, cap: int) -> ArrayMesh:
	var im := ImporterMesh.new()
	for i in m.get_surface_count():
		var a := m.surface_get_arrays(i); im.add_surface(m.surface_get_primitive_type(i), a, [], {}, _material(m.surface_get_material(i), seen, total, cap), m.surface_get_name(i))
		var idx := (a[Mesh.ARRAY_INDEX] as PackedInt32Array).size() if a[Mesh.ARRAY_INDEX] != null else 0
		total[0] += (a[Mesh.ARRAY_VERTEX] as PackedVector3Array).size() * 36 + idx * 6     # LOD index lists add about half again
	im.generate_lods(60.0, 25.0, []); return im.get_mesh()

func _material(m: Material, seen: Dictionary, total: Array, cap: int) -> Material:
	if m is BaseMaterial3D and not seen.has(m):
		seen[m] = true
		for p: Array in [["albedo_texture", 0], ["normal_texture", 1], ["orm_texture", 2], ["roughness_texture", 2], ["metallic_texture", 2], ["ao_texture", 2], ["emission_texture", 0]]:
			var t: Texture2D = m.get(p[0])
			if t == null: continue
			if not seen.has(t): seen[t] = _texture(t, p[1], total, cap)
			m.set(p[0], seen[t])
		m.texture_filter = BaseMaterial3D.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS_ANISOTROPIC
	return m

func _texture(t: Texture2D, kind: int, total: Array, cap: int) -> Texture2D:
	var i := t.get_image()
	if i.is_compressed(): i.decompress()
	var k := minf(1.0, float(cap) / maxi(i.get_width(), i.get_height()))
	i.resize(maxi(4, nearest_po2(int(i.get_width() * k))), maxi(4, nearest_po2(int(i.get_height() * k))), Image.INTERPOLATE_LANCZOS); i.generate_mipmaps(kind == 1)
	i.compress(Image.COMPRESS_BPTC if kind != 1 else Image.COMPRESS_S3TC, [Image.COMPRESS_SOURCE_SRGB, Image.COMPRESS_SOURCE_NORMAL, Image.COMPRESS_SOURCE_GENERIC][kind])
	total[0] += i.get_data_size(); return ImageTexture.create_from_image(i)
