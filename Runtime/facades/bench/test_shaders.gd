extends SceneTree
## Every shader of every place compiles, at every level: godot --headless --path Runtime/app -s "$PWD/Runtime/facades/bench/test_shaders.gd"
## A shader that does not compile gives no error where one looks: its walls are just white (the murals were, once).
func _init() -> void:
	var rt: String = (get_script() as Script).resource_path.get_base_dir().path_join("../..").simplify_path(); var bad := 0; var n := 0
	for dir: String in [rt + "/worldgen/godot/shaders"] + Array(DirAccess.get_directories_at(rt + "/places")).map(func(d: String) -> String: return rt + "/places/" + d + "/shaders"):
		for f in DirAccess.get_files_at(dir):
			if not f.ends_with(".gdshader"): continue
			var s := FileAccess.get_file_as_string(dir.path_join(f))
			for i in ["common", "wallfn", "roomfn", "bounce"]: s = s.replace("#include " + i, FileAccess.get_file_as_string(rt + "/worldgen/godot/shaders/" + i + ".inc"))
			var c := s.find("shader_type spatial;") + 20
			for l in 4:
				var sh := Shader.new(); sh.code = s.substr(0, c) + "\n#define P992_LOD %d\n#define P992_KIND -1\n" % l + s.substr(c); n += 1
				if sh.get_shader_uniform_list().is_empty(): bad += 1; print("FAILED ", dir.get_slice("/places/", 1), " ", f, " level ", l)
	print(n, " shaders compiled, ", bad, " failed"); quit(1 if bad else 0)
