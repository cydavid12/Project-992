extends SceneTree
## One plant approached through every change of level; is it ever see-through?  godot --path Runtime/app --script res://nature/tools/approach.gd -- <out prefix> [plant=palm_coconut|0] [q=1.0] [lod=<nature_lod, if it is to disagree with the field>] [from=330] [to=7] [step=.02] [shots=30,31,32] [frames=48]
## Writes <out>.csv: distance, crown cover in m2 (black plant before white, counted at 2560x1440 without smoothing). shots: lit pictures at these distances, 48 frames.
func _init() -> void: _run.call_deferred()
func _run() -> void:
	var o := {"plant": "palm_coconut|0", "q": "1.0", "lod": "", "from": "330", "to": "7", "step": ".02", "shots": "", "frames": "48"}; var a := OS.get_cmdline_user_args(); for s in a: if "=" in s: o[s.get_slice("=", 0)] = s.get_slice("=", 1)
	Nature.globals(); root.size = Vector2i(2560, 1440); root.use_taa = false; root.scaling_3d_mode = Viewport.SCALING_3D_MODE_BILINEAR; root.scaling_3d_scale = 1.; Engine.max_fps = 0
	var cam := Camera3D.new(); root.add_child(cam); cam.current = true; cam.keep_aspect = Camera3D.KEEP_WIDTH; cam.fov = 54.; cam.near = .15; cam.far = 4000.; var we := WorldEnvironment.new(); var e := Environment.new(); root.add_child(we); we.environment = e; e.background_mode = Environment.BG_COLOR; e.background_color = Color.WHITE; e.ambient_light_source = Environment.AMBIENT_SOURCE_DISABLED; e.reflected_light_source = Environment.REFLECTION_SOURCE_DISABLED; e.tonemap_mode = Environment.TONE_MAPPER_LINEAR
	var f := NatureField.new(); root.add_child(f); f.add_tile("one", [0., 0., 0.], {o.plant: [0., 0., 0., .7, 1., .5, 0.]}); f.set_lod(float(o.q)); if o.lod != "": RenderingServer.global_shader_parameter_set("nature_lod", float(o.lod))
	RenderingServer.global_shader_parameter_set("p992_wind", Vector2(.01, 0.)); RenderingServer.global_shader_parameter_set("p992_time", 0.); var H: float = Nature.info()[o.plant.get_slice("|", 0)].var[int(o.plant.get_slice("|", 1))][0]; var out := FileAccess.open(a[0] + ".csv", FileAccess.WRITE); out.store_line("distance,cover_m2")
	var d := float(o.from); var c := []
	while d > float(o.to):
		await _look(cam, f, d, H); var im := root.get_texture().get_image(); im.convert(Image.FORMAT_L8); var pm := 1280. / tan(deg_to_rad(27.)) / d; var x0 := clampi(int(1280 - 9. * pm), 0, 2559); var x1 := clampi(int(1280 + 9. * pm), 1, 2560); var y0 := clampi(int(720 - H * .75 * pm), 0, 1439); var y1 := clampi(int(720 + H * .27 * pm), 1, 1440); var by := im.get_region(Rect2i(x0, y0, x1 - x0, y1 - y0)).get_data(); var n := float(by.size() - by.count(255))          # no smoothing here: a pixel is plant or sky
		var m := n / pm / pm; out.store_line("%.2f,%.3f" % [d, m])
		c.append(m); d *= 1. - float(o.step)
	var worst := 0.; var at := 0; var w := maxi(1, int(.07 / float(o.step)))
	for i in range(w, c.size() - w): var hole: float = 1. - c[i] / maxf(minf(c[i - w], c[i + w]), .001); if hole > worst: worst = hole; at = i
	print("%s q=%s lod=%s: %d steps, deepest hole %.1f %% (cover against the smaller of its neighbours 7 %% nearer and farther) at %.1f m" % [o.plant, o.q, o.lod, c.size(), worst * 100., float(o.from) * pow(1. - float(o.step), at)]); out.close()
	if o.shots != "":
		we.free(); var rig := SkyRig.new(); root.add_child(rig); root.use_taa = true
		for s in o.shots.split(","):
			await _look(cam, f, float(s), H); for i in int(o.frames): rig.update(Time.get_unix_time_from_datetime_string("2026-06-21T15:30:00"), 25.78, -80.13, {"cloud": .1, "humidity": .5}, .03); await RenderingServer.frame_post_draw
			root.get_texture().get_image().save_png("%s_%sm.png" % [a[0], s])
	quit()
func _look(cam: Camera3D, f: NatureField, d: float, H: float) -> void:
	cam.look_at_from_position(Vector3(0., 2.4, d), Vector3(0., H * .75, 0.)); f.follow(cam, Vector3.ZERO, true); for i in 2: await RenderingServer.frame_post_draw
