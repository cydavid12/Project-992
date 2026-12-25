extends SceneTree
## Triangles, draws and overlapping layers of the plants alone (no houses), by part and pass, at the app's real shadow settings:
## godot --path Runtime/app --script res://nature/tools/measure.gd -- <world dir> <shots.json> [preset=ultra] [parts]
## shots as in city_view.gd; "hfov" = horizontal angle as the app's camera. Counts come from the engine and depend on the picture's shape, not on its size.
const LOD := {"battery": .6, "balanced": 1., "high": 1.3, "ultra": 1.8}; const FAR := {"battery": 120., "balanced": 220., "high": 320., "ultra": 400.}
func _init() -> void: _run.call_deferred()
func _kind(g: MultiMeshInstance3D) -> String:
	if g.has_meta("kind"): return g.get_meta("kind")
	var p := g.multimesh.mesh.resource_path.get_file().get_basename()
	if g.get_parent() is NatureCover: return "grass " + p.left(-4) + " L" + p.right(1)
	if g.multimesh.mesh is QuadMesh: return "card"
	var n := String(g.name); return n.left(-4) + (" L" + n.right(1) if n.right(1).is_valid_int() else " shadow")
func _read() -> Array:
	for i in 3: await RenderingServer.frame_post_draw
	var o := []; var v := root.get_viewport_rid()
	for t in [RenderingServer.VIEWPORT_RENDER_INFO_TYPE_VISIBLE, RenderingServer.VIEWPORT_RENDER_INFO_TYPE_SHADOW]:
		for q in [RenderingServer.VIEWPORT_RENDER_INFO_PRIMITIVES_IN_FRAME, RenderingServer.VIEWPORT_RENDER_INFO_DRAW_CALLS_IN_FRAME]: o.append(RenderingServer.viewport_get_render_info(v, t, q))
	return o
func _run() -> void:
	var a := OS.get_cmdline_user_args(); var shots: Array = JSON.parse_string(FileAccess.get_file_as_string(a[1])); var pre := "ultra"
	for s in a: if s.begins_with("preset="): pre = s.get_slice("=", 1)
	root.size = Vector2i(640, 360); root.use_taa = false; root.msaa_3d = Viewport.MSAA_DISABLED
	var cam := Camera3D.new(); root.add_child(cam); cam.current = true; cam.near = .15; cam.far = 14000.; var sun := DirectionalLight3D.new(); root.add_child(sun); sun.shadow_enabled = true; sun.rotation_degrees = Vector3(-55., 60., 0.); var far: float = FAR[pre]
	sun.directional_shadow_mode = DirectionalLight3D.SHADOW_PARALLEL_4_SPLITS if pre != "battery" else DirectionalLight3D.SHADOW_PARALLEL_2_SPLITS; sun.directional_shadow_blend_splits = true; sun.directional_shadow_max_distance = far; sun.directional_shadow_split_1 = clampf(12. / far, .02, .3); sun.directional_shadow_split_2 = clampf(38. / far, .05, .6); sun.directional_shadow_split_3 = clampf(110. / far, .1, .9)
	var nat = load("res://nature/nature_world.gd").new(); root.add_child(nat); nat.setup(a[0].path_join("nature")); nat.set_quality(LOD[pre])
	for s: Dictionary in shots:
		if s.has("hfov"): cam.keep_aspect = Camera3D.KEEP_WIDTH; cam.fov = s.hfov
		else: cam.keep_aspect = Camera3D.KEEP_HEIGHT; cam.fov = s.get("fov", 40.)
		cam.look_at_from_position(Vector3(s.eye[0], s.eye[1], s.eye[2]), Vector3(s.at[0], s.at[1], s.at[2])); nat.follow(cam, Vector3.ZERO, true)
		var t0 := Time.get_ticks_usec(); for i in 10: nat.field.follow(cam, Vector3.ZERO, true)
		print("  one update of the plant levels: %.1f ms on this machine's processor" % ((Time.get_ticks_usec() - t0) / 1e4))
		nat.visible = false; var none: Array = await _read(); nat.visible = true; var all: Array = await _read()
		var cards := 0          # cards that are really in the picture
		for g: MultiMeshInstance3D in nat.find_children("*", "MultiMeshInstance3D", true, false):
			var mt := g.multimesh.mesh.surface_get_material(0) as ShaderMaterial; if mt == null or mt.get_shader_parameter("tex_n") == null or mt.get_shader_parameter("size") == null: continue
			var least = mt.get_shader_parameter("lod_least"); var lim: float = maxf(mt.get_shader_parameter("lod_range").x * LOD[pre], least.x if least else 0.) * .96
			for i in g.multimesh.instance_count: var at := g.global_position + g.multimesh.get_instance_transform(i).origin; if at.distance_to(cam.global_position) > lim and cam.is_position_in_frustum(at + Vector3.UP * 3.): cards += 1
		print("%s %s: main %.3f M in %d draws, shadow %.3f M in %d draws, all %.3f M; %d cards in the picture" % [s.name, pre, (all[0] - none[0]) / 1e6, all[1] - none[1], (all[2] - none[2]) / 1e6, all[3] - none[3], (all[0] + all[2] - none[0] - none[2]) / 1e6, cards])
		root.debug_draw = Viewport.DEBUG_DRAW_OVERDRAW; for i in 3: await RenderingServer.frame_post_draw
		var im := root.get_texture().get_image(); if a.has("save"): im.save_png("user://over_%s.png" % s.name)
		root.debug_draw = Viewport.DEBUG_DRAW_DISABLED; im.convert(Image.FORMAT_RGB8); var d := im.get_data(); var sum := 0; for i in range(0, d.size(), 3): sum += d[i] + d[i + 1] + d[i + 2]
		print("  overdraw brightness %.2f" % (sum / float(d.size())))
		if not a.has("parts"): continue
		var by := {}; for g: MultiMeshInstance3D in nat.find_children("*", "MultiMeshInstance3D", true, false): if g.is_visible_in_tree(): by.get_or_add(_kind(g), []).append(g)
		var rows := []; for k in by: for g in by[k]: g.visible = false
		for k in by:
			for g in by[k]: g.visible = true
			var r: Array = await _read(); for g in by[k]: g.visible = false
			rows.append([r[0] + r[2] - none[0] - none[2], k, r[0] - none[0], r[1] - none[1], r[2] - none[2], r[3] - none[3]])
		for k in by: for g in by[k]: g.visible = true
		rows.sort_custom(func(x, y): return x[0] > y[0])
		for r in rows: if r[0] > 0: print("  %-26s main %7.1f k %3d draws   shadow %7.1f k %3d draws" % [r[1], r[2] / 1e3, r[3], r[4] / 1e3, r[5]])
	quit()
