extends SceneTree
## Every texture of the packed city and of the plugged-in parts: size, format, mipmaps, memory, and what is wrong with it. Needs no renderer.
##   godot --headless --path Runtime/app -s tools/texture_audit.gd -- [folder, default user://worlds/miami and the parts in res://]     Exit code 1: a fault was found.
const RAW := [Image.FORMAT_L8, Image.FORMAT_LA8, Image.FORMAT_R8, Image.FORMAT_RG8, Image.FORMAT_RGB8, Image.FORMAT_RGBA8]
const OK_RAW := ["noise_a"]                 # raw on purpose: BC7 destroys its fine channel (worldgen/godot/pack.gd)
var seen := {}; var rows: Array = []; var bad := 0
func _init() -> void:
	var a := OS.get_cmdline_user_args(); var dirs: Array = Array(a) if not a.is_empty() else ["user://worlds/miami/shared", "user://worlds/miami/facades", "res://streets/gen", "res://nature_assets", "res://vehicle/assets", "res://venue"]
	for d: String in dirs:
		if DirAccess.dir_exists_absolute(d): _dir(d)
		else: print("not there: ", d)
	rows.sort_custom(func(x: Array, y: Array) -> bool: return x[0] > y[0]); var mb := 0.0
	for r: Array in rows: mb += r[0]
	for r: Array in rows:
		if r[2] != "" or r[0] > 8.0: print("%7.1f MB  %s%s" % [r[0], r[1], "   FAULT: " + r[2] if r[2] != "" else ""])
	print("texture audit: %d textures, %.0f MB, %d faults" % [rows.size(), mb, bad]); quit(1 if bad else 0)
func _dir(d: String) -> void:
	for f in DirAccess.get_files_at(d): if f.get_extension() in ["res", "png"] and not f.ends_with("_shader.res") and ResourceLoader.exists(d.path_join(f)): _take(load(d.path_join(f)), f.get_basename())
	for s in DirAccess.get_directories_at(d): _dir(d.path_join(s))
func _take(r: Resource, n: String) -> void:
	if r == null or seen.has(r): return
	seen[r] = true
	if r is ShaderMaterial and r.shader:
		for u: Dictionary in r.shader.get_shader_uniform_list(): var v: Variant = r.get_shader_parameter(u.name); if v is Texture: _take(v, n + "." + u.name)
	elif r is BaseMaterial3D:
		for k: String in ["albedo_texture", "normal_texture", "orm_texture", "roughness_texture", "metallic_texture", "ao_texture", "emission_texture"]: if r.get(k): _take(r.get(k), n + "." + k)
	elif r is Texture2DArray: _row(r.get_layer_data(0) if r.get_layers() else null, n, r.get_layers())
	elif r is Texture2D: _row(r.get_image(), n, 1)
	elif r is Image: _row(r, n, 1)
func _row(im: Image, n: String, layers: int) -> void:
	var why := ""
	if im == null or im.is_empty(): why = "empty: made with a headless Godot"; rows.append([0.0, n, why]); bad += 1; return
	if maxi(im.get_width(), im.get_height()) > 64:
		if not im.has_mipmaps(): why = "no mipmaps (flickers in the distance)"
		elif im.get_format() in RAW and im.get_width() > 512: why = "not compressed (4 to 8 times the memory)"
		elif im.get_format() in [Image.FORMAT_DXT1, Image.FORMAT_ETC2_RGB8] and im.get_width() < 8192: why = "BC1 or ETC2: 4 x 4 blocks show near the camera, use BC7 or ASTC"
		elif im.get_format() == Image.FORMAT_BPTC_RGBA and n.contains("noise"): why = "noise in BC7: its fine channel is lost, pack again with --mats"
	if n.get_file() in OK_RAW: why = ""
	if why != "": bad += 1
	rows.append([im.get_data_size() * layers / 1048576.0, "%s  %d x %d x %d  %s" % [n, im.get_width(), im.get_height(), layers, ClassDB.class_get_enum_constants("Image", "Format")[im.get_format()]], why])
