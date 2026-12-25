extends SceneTree
## Pictures of a packed world from a fixed driver's camera, with the app's sky, exposure and street lamps, and what each one costs. No car, plants, people or sea: those tracks are not needed here.
##   gdr --path Runtime/app --script <abs>/route_shot.gd --resolution 1280x720 -- <world dir> <out prefix> <shots.json>
## shots: [{"name", "eye": [x, y, z], "at": [x, y, z] (x east, y north, z up), "route": [[x, y, z] engine axes, ...], "time", "fov", "reach", "frames"}]
func _init() -> void: _run.call_deferred()
func _run() -> void:
	var a := OS.get_cmdline_user_args(); var dir := a[0]; var info: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(dir.path_join("world.json"))); var shots: Array = JSON.parse_string(FileAccess.get_file_as_string(a[2]))
	var world := Node3D.new(); root.add_child(world); var tiles := {}; var rig := SkyRig.new(); root.add_child(rig); var cam := Camera3D.new(); root.add_child(cam); cam.current = true; cam.near = .15; cam.far = 14000.; cam.keep_aspect = Camera3D.KEEP_WIDTH
	Presets.apply("high", root, rig, Streamer.new(), "taa"); root.scaling_3d_mode = Viewport.SCALING_3D_MODE_BILINEAR; root.scaling_3d_scale = 1.; root.use_taa = false; root.msaa_3d = Viewport.MSAA_4X; rig.env.sdfgi_enabled = false; rig.env.volumetric_fog_enabled = false; Engine.max_fps = 0
	for s: Dictionary in shots:
		var e: Array = s.eye; var eye := Vector3(e[0], e[2], -e[1]); var t: Array = s.at; var ts := float(info.tile_size)
		for k: Dictionary in info.tiles:
			var c := Vector2i(int(k.x), int(k.y)); var x := c.x * ts; var z := c.y * ts; var d := Vector2(maxf(maxf(x - eye.x, eye.x - x - ts), 0.), maxf(maxf(z - eye.z, eye.z - z - ts), 0.)).length(); var f := ""
			for l: Dictionary in k.lods:
				if d <= float(l.max_distance) and d <= float(s.get("reach", 1500.)): f = l.file; break
			if tiles.has(c) and tiles[c][0] != f: tiles[c][1].queue_free(); tiles.erase(c)
			if f != "" and not tiles.has(c): var n: Node3D = (ResourceLoader.load(dir.path_join(f), "", ResourceLoader.CACHE_MODE_REUSE) as PackedScene).instantiate(); n.position = Vector3(x, 0, z); world.add_child(n); tiles[c] = [f, n]; rig._tile_in(n)
		cam.fov = s.get("fov", 58.); cam.look_at_from_position(eye, Vector3(t[0], t[2], -t[1])); var utc := Time.get_unix_time_from_datetime_string(s.time + ":00") - float(info.utc_offset_hours) * 3600.; var w: Dictionary = s.get("weather", {"cloud": .3}); var way := PackedFloat64Array()
		for p: Array in s.get("route", []): way.append_array(p)
		await process_frame
		for i in 10: rig.update(utc, info.lat, info.lon, w, 6.)
		if s.has("small"): root.scaling_3d_scale = .25
		for i in int(s.get("settle", 3)):     # sky light, lamps and probes need frames after a jump of the clock
			if i > 24 and rig.probes.settled(): break
			rig.update(utc, info.lat, info.lon, w, .5); rig._poll = 0 if i == 0 else rig._poll; rig.travel(Vector3(eye.x, eye.y - 1.9, eye.z), way, PackedFloat64Array([0., 0., 0.]), .1); await RenderingServer.frame_post_draw
		root.scaling_3d_scale = 1.
		for i in int(s.get("frames", 3)): rig.update(utc, info.lat, info.lon, w, .03); rig.travel(Vector3(eye.x, eye.y - 1.9, eye.z), way, PackedFloat64Array([0., 0., 0.]), .03); await RenderingServer.frame_post_draw
		root.get_texture().get_image().save_png(a[1] + s.name + ".png"); var v := root.get_viewport_rid(); var R := RenderingServer; var got := []
		for kind in [R.VIEWPORT_RENDER_INFO_TYPE_VISIBLE, R.VIEWPORT_RENDER_INFO_TYPE_SHADOW]: got.append([R.viewport_get_render_info(v, kind, R.VIEWPORT_RENDER_INFO_DRAW_CALLS_IN_FRAME), R.viewport_get_render_info(v, kind, R.VIEWPORT_RENDER_INFO_PRIMITIVES_IN_FRAME)])
		print("COST ", s.name, " tiles ", tiles.size(), " picture draws ", got[0][0], " triangles ", got[0][1], " | shadows draws ", got[1][0], " triangles ", got[1][1], " | video MB ", R.get_rendering_info(R.RENDERING_INFO_VIDEO_MEM_USED) / 1048576, " ev ", snappedf(rig.ev, .01))
	quit()
