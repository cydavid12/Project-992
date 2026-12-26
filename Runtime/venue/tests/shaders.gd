extends SceneTree
## Do the shaders of the shop fronts compile? No drawing needed: godot --headless --path Runtime/app -s <abs>/Runtime/venue/tests/shaders.gd
func _init() -> void:
	var top := (get_script() as Script).resource_path.get_base_dir().path_join("../../..").simplify_path(); var bad := 0
	for n: String in ["shopglass", "shopart", "shopcut"]:
		var s := FileAccess.get_file_as_string(top + "/Runtime/places/miami/shaders/%s.gdshader" % n)
		for i: String in ["common", "wallfn", "roomfn", "bounce"]: s = s.replace("#include " + i, FileAccess.get_file_as_string(top + "/Runtime/worldgen/godot/shaders/%s.inc" % i))
		var sh := Shader.new(); sh.code = s; var k := sh.get_shader_uniform_list().size(); bad += int(k == 0); print("ok  " if k else "FAIL", " ", n, ": ", k, " settings")      # a shader that does not compile has none
	quit(bad)
