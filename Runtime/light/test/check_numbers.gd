extends SceneTree
## Dumps the sky table, a linear picture of a grey card, and the light the rig claims. Compared by check_numbers.py.
## args: out_prefix place weather date hour
var out := {}
func _init():
	var a := OS.get_cmdline_user_args()
	root.size = Vector2i(160, 90)
	root.use_hdr_2d = true
	var rig := P992Light.new()
	rig.quality = "test"
	var cam := Camera3D.new()
	cam.position = Vector3(0, 3, 0); cam.rotation_degrees = Vector3(-89, 0, 0); cam.fov = 30; cam.far = 60000
	root.add_child(cam); cam.make_current()
	var m := MeshInstance3D.new(); m.mesh = PlaneMesh.new(); m.mesh.size = Vector2(400, 400)
	var s := StandardMaterial3D.new(); s.albedo_color = Color(0.18, 0.18, 0.18).linear_to_srgb(); s.roughness = 1.0; s.metallic_specular = 0.0
	m.material_override = s; root.add_child(m)
	rig.set_place(a[1]); rig.set_weather(a[2], 0.0)
	var d: PackedStringArray = a[3].split("-")
	rig.set_time({"year": int(d[0]), "month": int(d[1]), "day": int(d[2])}, float(a[4]))
	root.add_child(rig)
	rig.overlay.visible = false
	rig.env.glow_enabled = false
	rig.env.tonemap_mode = Environment.TONE_MAPPER_LINEAR
	rig.env.ssao_enabled = false
	rig.lens.enabled = false
	for i in 8: await process_frame
	await RenderingServer.frame_post_draw
	var img := root.get_texture().get_image()
	var c := img.get_pixel(80, 45)
	RenderingServer.call_on_render_thread(func():
		var f := FileAccess.open(a[0] + "_sky.bin", FileAccess.WRITE)
		f.store_buffer(rig.gpu._rd.texture_get_data(rig.gpu._rid.sky, 0)))
	RenderingServer.force_sync()
	var v := func(x: Vector3): return [x.x, x.y, x.z]
	out = {"card": [c.r / rig.kcd_to_picture(), c.g / rig.kcd_to_picture(), c.b / rig.kcd_to_picture()], "format": img.get_format(), "sun_dir": v.call(rig.state.sun_dir), "sun_klux": v.call(rig.sun_klux), "sky_klux": v.call(rig.sky_klux), "ev": rig.ev, "vis": rig.vis,
		"slug": a[1], "weather": a[2], "when": "%sT%02d:%02d" % [a[3], int(float(a[4])), int(fmod(float(a[4]), 1.0) * 60)]}
	FileAccess.open(a[0] + ".json", FileAccess.WRITE).store_string(JSON.stringify(out))
	quit()
