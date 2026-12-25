extends SceneTree
## cache/venue/build/stores -> res://venue/assets/stores: <kind>_room.res, <kind>_goods.res with detail levels, five materials, catalogue.json
const IO := preload("mesh_io.gd")
const OUT := "res://venue/assets/stores/"
func _init() -> void: _run.call_deferred()
func _run() -> void:
	var src: String = OS.get_cmdline_user_args()[0]; DirAccess.make_dir_recursive_absolute(ProjectSettings.globalize_path(OUT)); var mats := {}; var bytes := 0; var n := 0
	var pack := IO.texture(src + "/tex/pack.png", OUT + "pack.res", true); var sign := IO.texture(src + "/tex/sign.png", OUT + "sign.res", true); var sh: Shader = load("res://venue/shaders/shop.gdshader")
	for q: Array in [["ST_solid", 0, null], ["ST_pack", 1, pack], ["ST_sign", 2, sign], ["ST_glass", -1, null], ["ST_screen", 4, null]]:
		var m := ShaderMaterial.new(); m.shader = sh if q[1] >= 0 else load("res://venue/shaders/shop_glass.gdshader")
		if q[1] >= 0: m.set_shader_parameter("mode", q[1])
		if q[2]: m.set_shader_parameter("sheet_t", q[2])
		ResourceSaver.save(m, OUT + q[0] + ".material.res"); m.take_over_path(OUT + q[0] + ".material.res"); mats[q[0]] = m
	var only := OS.get_cmdline_user_args().slice(1)
	for f in DirAccess.get_files_at(src + "/stores"):
		if not f.ends_with(".json") or f == "catalogue.json" or (not only.is_empty() and not f.get_slice("_", 0) in only): continue
		var b := f.get_basename(); var m := IO.mesh(IO.read(src + "/stores/" + b), mats); ResourceSaver.save(m, OUT + b + ".res", ResourceSaver.FLAG_COMPRESS); bytes += FileAccess.get_file_as_bytes(OUT + b + ".res").size(); n += 1
	DirAccess.copy_absolute(src + "/stores/catalogue.json", ProjectSettings.globalize_path(OUT + "catalogue.json")); print("packed ", n, " shop meshes, ", bytes / 1048576, " MB"); quit()
