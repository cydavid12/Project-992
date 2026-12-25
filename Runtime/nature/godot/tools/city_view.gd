extends SceneTree
## Real tiles with plants under the app's own sky: godot --path Runtime/app --script res://nature/tools/city_view.gd -- <world dir> <out prefix> <shots.json> [2560x1440] [msaa|taa] [detail=1.8]
## shots: [{"name", "eye": [x, y, z], "at": [x, y, z], "time", "fov" or "hfov", "weather"}] in Godot axes; y counts from the ground when "ground" is true
var tiles := {}
func _init() -> void: _run.call_deferred()
func _run() -> void:
	var a := OS.get_cmdline_user_args(); var dir := a[0]; var info: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(dir.path_join("world.json"))); var shots: Array = JSON.parse_string(FileAccess.get_file_as_string(a[2]))
	var world := Node3D.new(); root.add_child(world); var rig := SkyRig.new(); root.add_child(rig); var cam := Camera3D.new(); root.add_child(cam); cam.current = true; cam.near = .15; cam.far = 14000.
	if a.size() > 3 and "x" in a[3]: root.size = Vector2i(int(a[3].get_slice("x", 0)), int(a[3].get_slice("x", 1)))
	root.scaling_3d_mode = Viewport.SCALING_3D_MODE_BILINEAR if "taa" in a or "msaa" in a else Viewport.SCALING_3D_MODE_FSR2; root.scaling_3d_scale = 1.; root.use_taa = "taa" in a; root.msaa_3d = Viewport.MSAA_4X if "msaa" in a else Viewport.MSAA_DISABLED; root.anisotropic_filtering_level = Viewport.ANISOTROPY_16X; Engine.max_fps = 0
	var V := RenderingServer; root.mesh_lod_threshold = .7; V.directional_shadow_atlas_set_size(8192, false); V.directional_soft_shadow_filter_set_quality(V.SHADOW_QUALITY_SOFT_HIGH); V.environment_set_ssao_quality(V.ENV_SSAO_QUALITY_HIGH, false, .5, 2, 50., 300.)          # as Presets "ultra"; not called itself, because it needs every other track's scripts
	if not OS.has_environment("P992_LIGHT"): rig.apply_quality("photo")
	var sea := MeshInstance3D.new(); var pm := PlaneMesh.new(); pm.size = Vector2(24000, 24000); sea.mesh = pm; var sm := StandardMaterial3D.new(); sm.albedo_color = Color(.03, .10, .11); sm.roughness = .12; sea.material_override = sm; root.add_child(sea)
	var nat = load("res://nature/nature_world.gd").new(); root.add_child(nat); if not nat.setup(dir.path_join("nature")): print("no nature data in ", dir)
	RenderingServer.global_shader_parameter_set("p992_wind", Vector2(-4., .8)); RenderingServer.global_shader_parameter_set("p992_time", 11.); var q := 1.8; for v in a: if v.begins_with("detail="): q = float(v.get_slice("=", 1))
	nat.set_quality(q)
	for s: Dictionary in shots:
		var eye := Vector3(s.eye[0], s.eye[1], s.eye[2]); var ts: float = info.tile_size
		for k: Dictionary in info.tiles:
			var c := Vector2i(int(k.x), int(k.y)); var x := c.x * ts; var z := c.y * ts; var d := Vector2(maxf(maxf(x - eye.x, eye.x - x - ts), 0.), maxf(maxf(z - eye.z, eye.z - z - ts), 0.)).length(); var f := ""; for l: Dictionary in k.lods: if d <= l.max_distance: f = l.file; break
			if tiles.has(c) and tiles[c][0] != f: tiles[c][1].queue_free(); tiles.erase(c)
			if f != "" and not tiles.has(c): var n: Node3D = load(dir.path_join(f)).instantiate(); n.position = Vector3(x, 0, z); world.add_child(n); tiles[c] = [f, n]; if d < 300.: nat.dress(n, c.x, c.y)
		cam.keep_aspect = Camera3D.KEEP_WIDTH if s.has("hfov") else Camera3D.KEEP_HEIGHT; cam.fov = s.get("hfov", s.get("fov", 40.)); cam.look_at_from_position(eye, Vector3(s.at[0], s.at[1], s.at[2])); var utc := Time.get_unix_time_from_datetime_string(s.get("time", "2026-06-21T15:30") + ":00")
		nat.follow(cam, Vector3.ZERO, true)
		rig.cut()
		for i in int(s.get("frames", 48)): rig.update(utc, float(info.lat), float(info.lon), s.get("weather", {"cloud": .25, "humidity": .5, "wind_x": -4., "wind_z": .8}), .03); await RenderingServer.frame_post_draw
		root.get_texture().get_image().save_png(a[1] + s.name + ".png"); print("%s tiles %d plants on %d tiles, triangles %.2f M, draws %d" % [s.name, tiles.size(), nat.on.size(), RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_PRIMITIVES_IN_FRAME) / 1e6, RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_DRAW_CALLS_IN_FRAME)])
	quit()
