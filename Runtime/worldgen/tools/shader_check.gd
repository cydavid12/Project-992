extends SceneTree
## Every wall program at every level goes through Godot's shader compiler, no picture needed; SHADER ERROR in the output is a fault, the last one is broken on purpose.
##   godot --headless --path <any project with the app's shader globals, e.g. Runtime/app> -s <abs>/shader_check.gd -- <checkout>
func _init():
	var R := OS.get_cmdline_user_args()[0]; var n := 0
	for f: String in ["wall","facade","pane","mural"]: for l: int in 4:
		var p: String = R + ("/Runtime/places/miami/shaders/" if f == "mural" else "/Runtime/worldgen/godot/shaders/") + f + ".gdshader"
		var s := FileAccess.get_file_as_string(p)
		for i: String in ["common", "wallfn", "roomfn", "bounce"]: s = s.replace("#include " + i, FileAccess.get_file_as_string(R + "/Runtime/worldgen/godot/shaders/" + i + ".inc"))
		var k := s.find("shader_type spatial;") + 20; s = s.substr(0, k) + "\n#define P992_LOD %d\n#define P992_KIND -1\n" % l + s.substr(k)
		var sh := Shader.new(); sh.code = s; print(f, l, " uniforms ", sh.get_shader_uniform_list().size()); n += 1
	var b := Shader.new(); b.code = "shader_type spatial;\nuniform float q;\nvoid fragment() { ALBEDO = wrong; }"; print("broken on purpose: ", b.get_shader_uniform_list().size()); quit()
