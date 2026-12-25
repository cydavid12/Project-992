extends SceneTree
## cache/venue/build/landmarks -> res://venue/assets/landmarks/<name>.scn (three levels by distance) and catalogue.json
const IO := preload("mesh_io.gd")
const OUT := "res://venue/assets/landmarks/"
func _init() -> void: _run.call_deferred()
func _run() -> void:
	var src: String = OS.get_cmdline_user_args()[0] + "/landmarks/"; DirAccess.make_dir_recursive_absolute(ProjectSettings.globalize_path(OUT)); var m := ShaderMaterial.new(); m.shader = load("res://venue/shaders/landmark.gdshader"); ResourceSaver.save(m, OUT + "landmark.material.res"); m.take_over_path(OUT + "landmark.material.res")
	var cat: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(src + "catalogue.json")); var bytes := 0
	for n: String in cat.landmarks:
		var root := Node3D.new(); root.name = n; var far := [0.0, 160.0, 600.0, 0.0]; var levels: int = cat.landmarks[n].triangles.size()
		for l in levels:
			var i := MeshInstance3D.new(); i.mesh = IO.mesh(IO.read(src + "%s_%d" % [n, l]), {"ST_solid": m}); i.name = "level%d" % l; i.visibility_range_begin = far[l]; i.visibility_range_end = far[l + 1] if l < levels - 1 else 0.0; i.visibility_range_begin_margin = 8.0 if l > 0 else 0.0; i.visibility_range_end_margin = 8.0 if l < levels - 1 else 0.0; root.add_child(i); i.owner = root
		var p := PackedScene.new(); p.pack(root); ResourceSaver.save(p, OUT + n + ".scn", ResourceSaver.FLAG_COMPRESS); bytes += FileAccess.get_file_as_bytes(OUT + n + ".scn").size(); root.free()
	DirAccess.copy_absolute(src + "catalogue.json", ProjectSettings.globalize_path(OUT + "catalogue.json")); print("packed ", cat.landmarks.size(), " landmarks, ", bytes / 1048576, " MB"); quit()
