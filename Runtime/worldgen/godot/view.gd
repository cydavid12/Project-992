extends SceneTree
## Pictures of a packed world with the app's own sky, light and exposure. xvfb-run godot --path Runtime/app --script <abs>/view.gd -- <world dir> <out prefix> <shots.json>
## shots.json: [{"name", "eye": [x, y, z], "at": [x, y, z], "time": "2026-06-21T18:30", "fov", "weather": {}, "near": 170, "ev": stops brighter}], frame x east, y north, z up
var tiles := {}; var world: Node3D
func _init() -> void: _run.call_deferred()
func _run() -> void:
	var a := OS.get_cmdline_user_args(); var dir := a[0]
	var info: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(dir.path_join("world.json")))
	var shots: Array = JSON.parse_string(FileAccess.get_file_as_string(a[2]))
	world = Node3D.new(); root.add_child(world)
	var rig := SkyRig.new(); root.add_child(rig); var cam := Camera3D.new(); root.add_child(cam); cam.current = true; cam.near = 0.15; cam.far = 14000.0; cam.keep_aspect = Camera3D.KEEP_WIDTH
	Presets.apply("high", root, rig, Streamer.new(), "taa")
	root.scaling_3d_mode = Viewport.SCALING_3D_MODE_BILINEAR; root.scaling_3d_scale = 1.0; root.use_taa = false; root.msaa_3d = Viewport.MSAA_2X
	rig.env.sdfgi_enabled = false; rig.env.volumetric_fog_enabled = false; Engine.max_fps = 0
	var sea := MeshInstance3D.new(); var pm := PlaneMesh.new(); pm.size = Vector2(24000, 24000); sea.mesh = pm; var sm := StandardMaterial3D.new()
	sm.albedo_color = Color(0.03, 0.10, 0.11); sm.roughness = 0.12; sm.normal_enabled = true; sm.uv1_scale = Vector3(1800, 1800, 1)
	var fn := FastNoiseLite.new(); fn.frequency = 0.02; var nt := NoiseTexture2D.new(); nt.noise = fn; nt.as_normal_map = true; nt.seamless = true; nt.bump_strength = 6.0; sm.normal_texture = nt; sm.normal_scale = 0.35
	sea.material_override = sm; root.add_child(sea)
	for s: Dictionary in shots:
		var e: Array = s.eye; var eye := Vector3(e[0], e[2], -e[1]); var t: Array = s.at
		var t0 := Time.get_ticks_msec()
		for k: Dictionary in info.tiles:
			var c := Vector2i(int(k.x), int(k.y)); var x := c.x * float(info.tile_size); var z := c.y * float(info.tile_size)
			var dx := maxf(maxf(x - eye.x, eye.x - x - info.tile_size), 0.0); var dz := maxf(maxf(z - eye.z, eye.z - z - info.tile_size), 0.0); var d := sqrt(dx * dx + dz * dz)
			var f := ""
			for l: Dictionary in k.lods:
				var lim: float = l.max_distance
				if s.has("near") and l == k.lods[0]: lim = s.near
				if d <= lim: f = l.file; break
			if tiles.has(c) and tiles[c][0] != f: tiles[c][1].queue_free(); tiles.erase(c)
			if f != "" and not tiles.has(c):
				var n: Node3D = (ResourceLoader.load(dir.path_join(f), "", ResourceLoader.CACHE_MODE_REUSE) as PackedScene).instantiate(); n.position = Vector3(x, 0, z); world.add_child(n); tiles[c] = [f, n]
		cam.fov = s.get("fov", 54.0); cam.look_at_from_position(eye, Vector3(t[0], t[2], -t[1]))
		var utc := Time.get_unix_time_from_datetime_string(s.get("time", "2026-06-21T18:00") + ":00") - float(info.utc_offset_hours) * 3600.0
		var w: Dictionary = s.get("weather", {"cloud": 0.3})
		rig.ev_bias = s.get("ev", 0.0)
		var wet := P992Wet.new(); wet.step(w, utc, 0.5); wet.show()
		for i in 5: rig.update(utc, info.lat, info.lon, w, 0.03); await RenderingServer.frame_post_draw
		root.get_texture().get_image().save_png(a[1] + s.name + ".png")
		print(s.name, " tiles ", tiles.size(), " triangles ", RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_PRIMITIVES_IN_FRAME), " draws ", RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_DRAW_CALLS_IN_FRAME), " video MB ", RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_VIDEO_MEM_USED) / 1048576, " s ", (Time.get_ticks_msec() - t0) / 1000.0)
	quit()
