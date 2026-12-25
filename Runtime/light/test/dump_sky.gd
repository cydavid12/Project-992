extends SceneTree
## args: out.bin place weather date hour : the sky as reflections see it (kcd/m2), with the sun's place and light in front
func _init():
	var a := OS.get_cmdline_user_args()
	root.size = Vector2i(64, 36)
	var rig := P992Light.new(); rig.quality = "test"
	var cam := Camera3D.new(); root.add_child(cam); cam.position.y = 2; cam.make_current()
	if a[1].begins_with("{"): rig.place.merge(JSON.parse_string(a[1]), true)
	else: rig.set_place(a[1])
	rig.set_weather(a[2], 0.0)
	rig.altitude_offset = float(rig.place.get("alt_m", 0.0))
	var d: PackedStringArray = a[3].split("-")
	rig.set_time({"year": int(d[0]), "month": int(d[1]), "day": int(d[2])}, float(a[4]))
	root.add_child(rig)
	await process_frame
	rig._sky.radiance_size = Sky.RADIANCE_SIZE_512
	for i in 6: await process_frame
	var im := RenderingServer.environment_bake_panorama(rig.env.get_rid(), false, Vector2i(1024, 512))
	im.convert(Image.FORMAT_RGBF)
	var k: float = 1.0 / rig.kcd_to_picture()
	var e: Vector3 = rig._to_space(cam.position.y, rig.state.sun_dir.y, rig._aerosol(minf(rig.place.vis[int(d[1]) - 1], rig.weather.vis_km) * 1000.0, 0.0), 0.0, 500.0) * 128.0
	var v := im.get_data().to_float32_array()
	for i in v.size(): v[i] *= k
	var head := PackedFloat32Array([1024, 512, rad_to_deg(rig.state.sun_alt), 0.0, e.x, e.y, e.z])
	# Readers mirror the picture; then column = azimuth.
	head[3] = fposmod(rad_to_deg(rig.state.sun_az), 360.0)
	var f := FileAccess.open(a[0], FileAccess.WRITE)
	f.store_buffer(head.to_byte_array()); f.store_buffer(v.to_byte_array())
	im.save_png(a[0] + ".png")
	quit()
