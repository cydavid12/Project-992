extends SceneTree
func _initialize():
	for f in ["road", "marks", "pave", "furniture", "road_wg", "paint_wg", "pave_wg", "verge_wg"]:
		var s: Shader = load("res://streets/%s.gdshader" % f); print("ok   " if s.get_shader_uniform_list().size() > 0 else "FAIL ", f)
	quit()
