extends SceneTree
## godot -s shot.gd -- out.png place weather Y-M-D hour [w h] [pitch] [heading_deg] [fov] : sky and a plain test yard
func _init():
	var a := OS.get_cmdline_user_args()
	var g := func(i, d): return a[i] if a.size() > i else d
	root.size = Vector2i(int(g.call(5, "1280")), int(g.call(6, "720")))
	var rig := P992Light.new()
	rig.quality = g.call(10, "test")
	var cam := Camera3D.new()
	cam.position = Vector3(0, 1.6, 0)
	cam.rotation_degrees = Vector3(float(g.call(7, "8")), -float(g.call(8, "0")), 0)
	cam.fov = float(g.call(9, "50"))
	cam.far = 60000
	root.add_child(cam)
	cam.make_current()
	var y := Node3D.new()
	root.add_child(y)
	var add := func(mesh: Mesh, at: Vector3, col: Color, rough: float, metal: float):
		var m := MeshInstance3D.new(); m.mesh = mesh; m.position = at
		var s := StandardMaterial3D.new(); s.albedo_color = col.linear_to_srgb(); s.roughness = rough; s.metallic = metal
		m.material_override = s; y.add_child(m); return m
	var pl := PlaneMesh.new(); pl.size = Vector2(20000, 20000)
	add.call(pl, Vector3.ZERO, Color(0.18, 0.18, 0.18), 0.9, 0.0)
	for i in 14:
		var b := BoxMesh.new(); b.size = Vector3(18, 12 + 9 * (i % 4), 18)
		add.call(b, Vector3(-60 + 130 * (i % 2), b.size.y / 2, -90 - i * 260), Color(0.5, 0.47, 0.42), 0.8, 0.0)
	var sp := SphereMesh.new(); sp.radius = 0.5; sp.height = 1.0; sp.radial_segments = 96; sp.rings = 48
	add.call(sp, Vector3(-1.4, 0.5, -5), Color(0.18, 0.18, 0.18), 1.0, 0.0)
	add.call(sp, Vector3(0, 0.5, -5), Color(0.95, 0.95, 0.95), 0.03, 1.0)
	add.call(sp, Vector3(1.4, 0.5, -5), Color(0.8, 0.8, 0.8), 0.6, 0.0)
	rig.set_place(g.call(1, "miami"))
	rig.set_weather(g.call(2, "clear"), 0.0)
	var d: PackedStringArray = g.call(3, "2026-12-25").split("-")
	rig.set_time({"year": int(d[0]), "month": int(d[1]), "day": int(d[2])}, float(g.call(4, "13")))
	root.add_child(rig)
	for i in int(OS.get_environment("FRAMES") if OS.has_environment("FRAMES") else "10"):
		var t := Time.get_ticks_msec()
		await process_frame
		if OS.has_environment("TIMES"): print("frame %d %d ms, total %d" % [i, Time.get_ticks_msec() - t, Time.get_ticks_msec()])
	await RenderingServer.frame_post_draw
	root.get_texture().get_image().save_png(a[0])
	print("EV %.2f sun klux %s sky klux %s shade %.2f %s" % [rig.ev, rig.sun_klux, rig.sky_klux, rig.gpu.shade_at_camera, rig.gpu.failed])
	quit()
