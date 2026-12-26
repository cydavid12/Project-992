extends SceneTree
## The sky as the driver sees it over MacArthur Causeway (km 6) with the far city, through the app's own rig: many weathers, hours and days in one run. args key=value
## out=PREFIX q=medium size=WxH place=km06 shots=name:cloud/rain[/state]:date:hour:yaw:pitch,...   weather as the app's director gives it; the day's character follows from the date.
## frames=N writes N pictures of the first shot, step seconds apart, driving at speed= m/s (flicker, motion). Needs a project with light/ and the skyline (test/sky_yard.sh makes one).
const PLACES := {"km06": Vector3(-737, 3.5, -353), "km04": Vector3(1218.4, 3.3, 521.5), "bay": Vector3(-1500, 9, -3755)}
var a := {"out": "sky", "q": "medium", "size": "1280x720", "fov": "38", "place": "km06", "frames": "0", "step": "0.0333", "speed": "0", "shots": "broken:0.5/0:2026-12-25:13:285:7"}
func _init():
	for s in OS.get_cmdline_user_args(): var k := s.split("=", true, 1); a[k[0]] = k[1]
	var sz: PackedStringArray = a.size.split("x")
	await process_frame
	root.size = Vector2i(int(sz[0]), int(sz[1])); DisplayServer.window_set_size(root.size); root.msaa_3d = Viewport.MSAA_2X
	var at: Vector3 = PLACES[a.place]
	var cam := Camera3D.new(); cam.position = at; cam.fov = float(a.fov); cam.far = 60000; root.add_child(cam); cam.make_current()
	_plane(Vector3(at.x, 0, at.z), Vector2(60000, 60000), "ALBEDO = vec3(0.03, 0.07, 0.08); ROUGHNESS = 0.32;")
	var sky: Node3D = load("res://skyline.gd").new() if ResourceLoader.exists("res://skyline.gd") else null
	if sky: root.add_child(sky); sky.setup(null)
	var rig = load("res://light/app_rig.gd").new(); rig.quality = a.q; root.add_child(rig)
	for l: Light3D in [rig.sun, rig.moon, rig.sun_for_probes]: l.shadow_enabled = false
	for k in ["ssr_enabled", "ssao_enabled", "ssil_enabled"]: rig.env.set(k, false)
	for s in a.shots.split(",", false):
		var p: PackedStringArray = s.split(":"); var w: PackedStringArray = p[1].split("/")
		var utc := Time.get_unix_time_from_datetime_string(p[2] + "T00:00:00") + (float(p[3]) + (4.0 if p[2].substr(5, 2) in ["04", "05", "06", "07", "08", "09", "10"] else 5.0)) * 3600.0
		var cloud := float(w[0]); var rain := float(w[1])
		var d := {"cloud": cloud, "rain": rain, "wetness": rain, "snow": 0.0, "snowfall": 0.0, "fog": 0.0, "humidity": 0.35 + 0.3 * cloud + (0.3 if rain > 0.0 else 0.0), "visibility_m": 35000.0 if rain <= 0.0 else 8000.0, "wind_x": -3.0, "wind_z": 1.0, "temperature": 26.0}
		cam.position = at; cam.rotation_degrees = Vector3(float(p[5]), -float(p[4]), 0); await process_frame
		rig._w = {}; rig.snap()
		for i in 8: _step(rig, sky, utc, d, 0.0); rig.finish.set_shader_parameter("grain", 0.0); await process_frame
		if int(a.frames) > 0:
			var n := int(a.frames)
			for i in 64 * 3 + n:      # three whole maps first, then the pictures
				cam.position -= cam.global_basis.z * Vector3(1, 0, 1) * float(a.speed) * float(a.step)
				_step(rig, sky, utc + i * float(a.step), d, float(a.step)); rig.finish.set_shader_parameter("grain", 0.0); await process_frame
				if i >= 64 * 3: await _save("%s_%s_%03d.png" % [a.out, p[0], i - 64 * 3])
		else: await _save("%s_%s.png" % [a.out, p[0]])
		print("SKY %s sun %.1f shade %.2f ev %.2f vis %.0f km base %.0f top %.0f heap %.2f cover %.2f ice %.2f size %.0f" % [p[0], rad_to_deg(rig.state.sun_alt), rig._shade, rig.ev, rig.vis / 1000.0, rig.weather.base, rig.weather.top, rig.weather.get("heap", 1.0), rig.weather.cover, rig.weather.ci_cover, rig.weather.scale])
	quit()
func _step(rig, sky, utc: float, d: Dictionary, dt: float) -> void:
	rig.update(utc, 25.78, -80.15, d, dt)
	if sky: sky._mat.set_shader_parameter("sun_dir", rig.sun_dir)
func _save(f: String) -> void:
	await RenderingServer.frame_post_draw; root.get_texture().get_image().save_png(f)
func _plane(at: Vector3, size: Vector2, code: String) -> void:
	var g := MeshInstance3D.new(); var pl := PlaneMesh.new(); pl.size = size; g.mesh = pl; g.position = at
	var sh := Shader.new(); sh.code = "shader_type spatial; void fragment() { %s }" % code
	var m := ShaderMaterial.new(); m.shader = sh; g.material_override = m; root.add_child(g)
