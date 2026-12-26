extends SceneTree
## Every shader that takes or gives neon light compiles, with its includes: godot --headless --path Runtime/app -s "$PWD/Runtime/facades/bench/test_neon_shaders.gd"
## Fronts as pack.gd writes them; road, cars and people from this checkout (not the plugged-in copies).
var rt: String
func _text(p: String, seen := {}) -> String:
	var out := ""
	for l in FileAccess.get_file_as_string(p).split("\n"):
		if l.strip_edges().begins_with("#include \"") and not l.contains("res://"):
			var f := p.get_base_dir().path_join(l.get_slice("\"", 1)); if f.get_file() == "neon_light.gdshaderinc": f = rt + "/facades/godot/neon/neon_light.gdshaderinc"
			out += _text(f, seen) + "\n"
		else: out += l + "\n"
	return out
func _init() -> void:
	rt = (get_script() as Script).resource_path.get_base_dir().path_join("../..").simplify_path(); var bad := 0; var n := 0
	for f: String in ["facades/godot/shaders/stucco", "facades/godot/shaders/coast", "facades/godot/shaders/cloth", "facades/godot/shaders/leaf", "facades/godot/shaders/solid", "facades/godot/shaders/neon", "facades/godot/shaders/tube", "streets/godot/streets/road", "streets/godot/streets/road_wg",
			"streets/godot/streets/pave", "streets/godot/streets/pave_wg", "streets/godot/streets/marks", "streets/godot/streets/paint_wg", "vehicle/godot/shaders/body", "vehicle/godot/shaders/traffic", "cast/godot/shaders/folk", "cast/godot/shaders/folk_far", "cast/godot/shaders/folk_hair", "cast/godot/shaders/folk_cast"]:
		var sh := Shader.new(); sh.code = _text(rt.path_join(f + ".gdshader")); n += 1; var t := sh.code
		var uses := "p992_neon" in t or "sign_light" in t or "neon_on" in t
		if sh.get_shader_uniform_list().is_empty() and not f.ends_with("tube") or not uses: bad += 1; print("FAILED ", f, " uses neon ", uses)
	print(n, " neon shaders, ", bad, " failed"); quit(1 if bad else 0)
