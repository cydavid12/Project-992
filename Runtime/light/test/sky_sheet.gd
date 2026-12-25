extends SceneTree
## The sky as the driver sees it, many weathers and hours in one run. args key=value
## out=PREFIX q=medium size=WxH clock= shots=name:weather:hour:yaw:pitch,...   weather = a name of weather.json, or cloud/rain as the app's director gives them (0.5/0)
## A plain of tarmac and grass lies below, so the shade of the clouds shows on the land.
var a := {"out": "sky", "q": "medium", "size": "1280x720", "clock": "0", "date": "2026-12-25", "fov": "50", "eye": "4", "shots": "broken:0.5/0:13:0:9"}
func _init():
	for s in OS.get_cmdline_user_args(): var k := s.split("=", true, 1); a[k[0]] = k[1]
	var sz: PackedStringArray = a.size.split("x"); var d: PackedStringArray = a.date.split("-")
	await process_frame
	root.size = Vector2i(int(sz[0]), int(sz[1]))
	var cam := Camera3D.new(); cam.position = Vector3(0, float(a.eye), 0); cam.fov = float(a.fov); cam.far = 40000; root.add_child(cam); cam.make_current()
	var g := MeshInstance3D.new(); var pl := PlaneMesh.new(); pl.size = Vector2(60000, 60000); g.mesh = pl
	var sh := Shader.new(); sh.code = "shader_type spatial; varying vec3 w; void vertex() { w = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz; } void fragment() { float r = step(abs(w.x), 9.0); float t = sin(w.x * 0.011 + sin(w.z * 0.007) * 2.0) * sin(w.z * 0.013); ALBEDO = mix(mix(vec3(0.035, 0.06, 0.02), vec3(0.10, 0.10, 0.06), smoothstep(-0.2, 0.6, t)), vec3(0.09), r); ROUGHNESS = 0.95; SPECULAR = 0.2; }"
	var sm := ShaderMaterial.new(); sm.shader = sh; g.material_override = sm; root.add_child(g)
	var rig := P992Light.new(); rig.quality = a.q; rig.manual = true; rig.clock = float(a.clock); rig.set_weather("clear", 0.0); root.add_child(rig)
	rig.env.ssao_enabled = false; rig.env.ssil_enabled = false; rig.env.ssr_enabled = false
	for i in 4: rig.step(0.0); await process_frame
	for s in a.shots.split(",", false):
		var p: PackedStringArray = s.split(":")
		if "/" in p[1]:
			var cr: PackedStringArray = p[1].split("/")
			rig.set_weather_values(load("res://light/app_rig.gd").from_director({"cloud": float(cr[0]), "rain": float(cr[1]), "humidity": 0.65}), 0.0)
		else: rig.set_weather(p[1], 0.0)
		rig.set_time({"year": int(d[0]), "month": int(d[1]), "day": int(d[2])}, float(p[2]))
		cam.rotation_degrees = Vector3(float(p[4]), -float(p[3]), 0); await process_frame
		rig.snap()
		for i in 6: rig.step(0.0); rig.finish.set_shader_parameter("grain", 0.0); await process_frame
		await RenderingServer.frame_post_draw
		root.get_texture().get_image().save_png("%s_%s.png" % [a.out, p[0]])
		print("SKY %s sun alt %.1f az %.0f shade %.2f ev %.2f" % [p[0], rad_to_deg(rig.state.sun_alt), rad_to_deg(atan2(rig.state.sun_dir.x, -rig.state.sun_dir.z)), rig._shade, rig.ev])
	quit()
