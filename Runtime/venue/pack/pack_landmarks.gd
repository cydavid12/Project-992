extends SceneTree
## cache/venue/build/landmarks -> res://venue/assets/landmarks/<name>.scn (three levels by distance) and catalogue.json
## A row of the catalogue may name its own shader ("material") and its own ranges ("reach": metres where level 1 and level 2 begin). After --: <build folder> [names]
const IO := preload("mesh_io.gd")
const OUT := "res://venue/assets/landmarks/"
func _init() -> void: _run.call_deferred()
func _mat(shader: String) -> ShaderMaterial:
	var f := OUT + shader + ".material.res"; var m := ShaderMaterial.new(); m.shader = load("res://venue/shaders/%s.gdshader" % shader); ResourceSaver.save(m, f); m.take_over_path(f); return m
func _run() -> void:
	var a := OS.get_cmdline_user_args(); var src: String = a[0] + "/landmarks/"; DirAccess.make_dir_recursive_absolute(ProjectSettings.globalize_path(OUT)); var mats := {}
	var cat: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(src + "catalogue.json")); var bytes := 0; var n_all := 0
	for n: String in cat.landmarks:
		if a.size() > 1 and not n in a[1].split(","): continue
		var row: Dictionary = cat.landmarks[n]; var sh: String = row.get("material", "landmark"); if not mats.has(sh): mats[sh] = _mat(sh)
		var reach: Array = row.get("reach", [160.0, 600.0]); var far := [0.0, reach[0], reach[1], 0.0]; var root := Node3D.new(); root.name = n; var levels: int = row.triangles.size()
		for l in levels:
			var i := MeshInstance3D.new(); i.mesh = IO.mesh(IO.read(src + "%s_%d" % [n, l]), {"ST_solid": mats[sh]}, not row.has("reach")); i.name = "level%d" % l; i.visibility_range_begin = far[l]; i.visibility_range_end = far[l + 1] if l < levels - 1 else 0.0; i.visibility_range_begin_margin = 8.0 if l > 0 else 0.0; i.visibility_range_end_margin = 8.0 if l < levels - 1 else 0.0; root.add_child(i); i.owner = root
		var p := PackedScene.new(); p.pack(root); ResourceSaver.save(p, OUT + n + ".scn", ResourceSaver.FLAG_COMPRESS); bytes += FileAccess.get_file_as_bytes(OUT + n + ".scn").size(); n_all += 1; root.free()
	DirAccess.copy_absolute(src + "catalogue.json", ProjectSettings.globalize_path(OUT + "catalogue.json")); print("packed ", n_all, " landmarks, ", bytes / 1048576, " MB"); quit()
