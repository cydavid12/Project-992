extends SceneTree
## core/rows.gd with the real renderer:  Tools/draw --path Runtime/app -s tests/rows.gd
## A tile is saved and loaded like one of the city; its furniture's places must come from the graphics chip unchanged and without a stop of the picture.
var bad := 0
func ok(c: bool, what: String) -> void: print("ok    " if c else "FAIL  ", what); bad += int(not c)
func _init() -> void: _go.call_deferred()
func _tile(n: int) -> String:
	var t := Node3D.new(); var r := RandomNumberGenerator.new(); r.seed = 7
	for i in n:
		var mm := MultiMesh.new(); mm.transform_format = MultiMesh.TRANSFORM_3D; mm.use_custom_data = true; mm.mesh = BoxMesh.new(); mm.instance_count = 5
		for k in 5: mm.set_instance_transform(k, Transform3D(Basis(Vector3(.1, 1, 0).normalized(), r.randf() * TAU).scaled(Vector3.ONE * 1.3), Vector3(r.randf() * 256., r.randf(), r.randf() * 256.))); mm.set_instance_custom_data(k, Color(.5, r.randf(), .25, 1.))
		var g := MultiMeshInstance3D.new(); g.name = ("f_signal_mast_0_%d_1" if i < 4 else "f_bus_shelter_0_%d_1") % i; g.multimesh = mm; t.add_child(g); g.owner = t
	var p := PackedScene.new(); p.pack(t); t.free(); var f := OS.get_cache_dir().path_join("p992_rows.scn"); ResourceSaver.save(p, f); return f
func _go() -> void:
	var c := Camera3D.new(); root.add_child(c); c.position = Vector3(128, 60, 300); c.look_at(Vector3(128, 0, 128)); var f := _tile(60)
	for i in 5: await RenderingServer.frame_post_draw
	var a: Node3D = (ResourceLoader.load(f, "", ResourceLoader.CACHE_MODE_IGNORE_DEEP) as PackedScene).instantiate(); root.add_child(a); await RenderingServer.frame_post_draw; var list := a.get_children()
	var t := Time.get_ticks_usec(); var came := {}
	for g: MultiMeshInstance3D in list: Rows.ask(g.multimesh, func(rows: PackedFloat32Array) -> void: came[g] = rows)
	var asked := Time.get_ticks_usec() - t; var n := 0; ok(came.is_empty(), "asking does not wait")
	while came.size() < list.size() and n < 10: await RenderingServer.frame_post_draw; await process_frame; n += 1
	ok(came.size() == list.size(), "all %d answers after %d pictures" % [came.size(), n]); t = Time.get_ticks_usec(); var same := true
	StreetSignals.announce(a)
	for g: MultiMeshInstance3D in list: for i in 5: if not String(g.name).begins_with("f_signal"): same = same and Rows.at(came[g], i * 16).is_equal_approx(g.multimesh.get_instance_transform(i))
	var one := (Time.get_ticks_usec() - t) / 1000.0; ok(same, "the places are the engine's own")
	for i in 6: await RenderingServer.frame_post_draw; await process_frame
	var s := get_nodes_in_group("p992_signals"); ok(s.size() == 4, "%d masts can be switched" % s.size())
	var fine := true
	for g: MultiMeshInstance3D in s:
		t = Time.get_ticks_usec(); g.multimesh.set_instance_custom_data(1, Color(0, 0, 0, 1)); var q := g.multimesh.get_instance_transform(3); fine = fine and Rows.at(came[g], 48).is_equal_approx(q) and is_equal_approx(g.multimesh.get_instance_custom_data(2).r, .5) and g.multimesh.get_instance_custom_data(1).r == 0.
	ok(fine, "a switched mast keeps its places and the other lamps")
	print("P992 rows: %d meshes asked in %.2f ms; the old way, one look into the chip each, %.1f ms (software renderer, a small scene: only that it waits counts)" % [list.size(), asked / 1000.0, one]); a.free(); quit(1 if bad else 0)
