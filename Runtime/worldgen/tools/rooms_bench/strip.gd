extends SceneTree
## Houses only, out of packed tiles, for city.gd on a small machine: a whole tile with its streets and plants needs 3 GB to draw.
##   godot --headless --path Runtime/app -s <abs>/strip.gd -- <world folder> <out folder> tile_11_0 tile_11_-1 ...
func _init() -> void:
	var a := OS.get_cmdline_user_args(); DirAccess.make_dir_recursive_absolute(a[1])
	if not FileAccess.file_exists(a[1].path_join("world.json")): DirAccess.copy_absolute(a[0].path_join("world.json"), a[1].path_join("world.json"))
	for k in (a.size() - 2) * 4:
		var t := a[2 + k / 4]; var lod := k % 4
		var f := a[0].path_join("%s_lod%d.scn" % [t, lod]); if not FileAccess.file_exists(f): continue
		var n := (ResourceLoader.load(f, "", ResourceLoader.CACHE_MODE_REUSE) as PackedScene).instantiate(); var kept := []; var gone := []
		for c in n.get_children():
			var s := String(c.name)
			if s.begins_with("houses") or s.begins_with("fx_"): kept.append(s)
			else: gone.append(s); n.remove_child(c); c.free()
		var ps := PackedScene.new(); ps.pack(n); print(f.get_file(), " kept ", kept, " gone ", gone.slice(0, 24), " ", ResourceSaver.save(ps, a[1].path_join(f.get_file()), ResourceSaver.FLAG_COMPRESS)); n.free()
	quit()
