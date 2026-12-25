extends SceneTree
## cache/venue/build/sounds.json -> res://venue/assets/sounds/*.res (48 kHz, QOA, about a fifth of the WAV) and list.json.
func _init() -> void:
	var src: String = OS.get_cmdline_user_args()[0]; var out := "res://venue/assets/sounds/"; DirAccess.make_dir_recursive_absolute(ProjectSettings.globalize_path(out))
	var list: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(src + "/sounds.json")); var n := 0; var bytes := 0
	for id: String in list:
		var q: Dictionary = list[id]; var file: String = q.file; q.erase("file")
		if String(q.kind).begins_with("impulse"): continue
		var s := AudioStreamWAV.load_from_file(file, {"compress/mode": 2, "edit/loop_mode": 2 if q.get("loop", false) else 1, "edit/loop_begin": 0, "edit/loop_end": -1, "force/8_bit": false, "force/mono": false, "force/max_rate": false, "edit/trim": false, "edit/normalize": false})
		if s == null: print("failed ", id); continue
		ResourceSaver.save(s, out + id + ".res"); bytes += s.data.size(); n += 1
	var f := FileAccess.open(out + "list.json", FileAccess.WRITE); f.store_string(JSON.stringify(list)); f.close()
	print("packed ", n, " sounds, ", bytes / 1048576, " MB in memory if all were loaded"); quit()
