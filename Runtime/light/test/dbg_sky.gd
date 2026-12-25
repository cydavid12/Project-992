extends SceneTree
func _init():
	var rig := P992Light.new(); rig.quality = "test"
	root.size = Vector2i(64, 36)
	var cam := Camera3D.new(); root.add_child(cam); cam.position.y = 2; cam.make_current()
	rig.set_weather("clear", 0.0); root.add_child(rig)
	var mode := OS.get_cmdline_user_args()[0]
	if mode == "const": rig.sky_mat.shader = null; var s := Shader.new(); s.code = "shader_type sky; void sky(){ COLOR = vec3(3.0); }"; rig.sky_mat.shader = s
	if mode == "nocloud": rig.set_weather_values({"cover":0.0,"ci_cover":0.0,"base":1000.0,"top":2000.0,"ext":0.02,"scale":1500.0,"layered":0.0,"ci_od":0.0,"ci_scale":5000.0,"direct":1.0,"trans":1.0,"vis_km":30.0,"rain":0.0,"snow":0.0,"wind":0.0,"dust":0.0}, 0.0)
	if mode == "realtime": rig._sky.process_mode = Sky.PROCESS_MODE_REALTIME
	for i in 8: await process_frame
	for r in [0.0, 1.0]:
		var im := RenderingServer.environment_bake_panorama(rig.env.get_rid(), r > 0.5, Vector2i(16, 8))
		print(mode, " irradiance=", r, " ", im.get_pixel(3, 1) if im else null, im.get_pixel(3, 3), im.get_pixel(3, 6), " kcd->pic ", rig.kcd_to_picture())
	quit()
