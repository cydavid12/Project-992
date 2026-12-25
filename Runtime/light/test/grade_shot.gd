extends SceneTree
## A street made of boxes, so the grade can be judged without the city. args: out= dir, tag= size=WxH q= meter=0|1
## meter=1 opens the rig's eye only on the shade view, and only once that property exists.
var a := {"out": "/tmp/grade_png", "tag": "before", "size": "1280x720", "q": "test", "meter": "0"}
func _init():
	for s in OS.get_cmdline_user_args(): var k := s.split("=", true, 1); a[k[0]] = k[1]
	print("grade_shot up")
	var sz: PackedStringArray = a.size.split("x")
	await process_frame
	root.size = Vector2i(int(sz[0]), int(sz[1]))
	var cam := Camera3D.new(); cam.fov = 50; cam.far = 20000; root.add_child(cam); cam.make_current()
	var rig := P992Light.new(); rig.quality = a.q; rig.manual = true; root.add_child(rig)
	rig.env.ssao_enabled = false; rig.env.ssil_enabled = false; rig.env.ssr_enabled = false
	_street()
	var canopy := _canopy()
	var shots := [
		{"tag": "noon", "date": "2026-06-21", "hour": 13.0, "weather": "broken", "view": "open"},
		{"tag": "morning", "date": "2026-12-25", "hour": 10.0, "weather": "broken", "view": "open"},
		{"tag": "shade", "date": "2026-12-25", "hour": 10.0, "weather": "broken", "view": "shade", "meter": true},
		{"tag": "late", "date": "2026-06-21", "hour": 18.5, "weather": "broken", "view": "open"},
		{"tag": "dusk", "date": "2026-06-21", "hour": 20.2, "weather": "broken", "view": "open"},
		{"tag": "night", "date": "2026-06-21", "hour": 22.0, "weather": "clear", "view": "open"},
		{"tag": "clear", "date": "2026-06-21", "hour": 13.0, "weather": "clear", "view": "open"},
		{"tag": "tower", "date": "2026-06-21", "hour": 13.0, "weather": "shower", "view": "open"},
	]
	var key := ""
	for shot in shots:
		var k := "%s|%s|%s" % [shot.date, shot.hour, shot.weather]
		var d: PackedStringArray = shot.date.split("-")
		rig.set_time({"year": int(d[0]), "month": int(d[1]), "day": int(d[2])}, shot.hour)
		if k != key: rig.set_weather(shot.weather, 0.0); rig.snap(); key = k
		var eye: bool = a.meter == "1" and bool(shot.get("meter", false)) and rig.get("use_meter") != null
		if rig.get("use_meter") != null: rig.use_meter = eye
		cam.position = Vector3(0.4, 1.45, -8) if shot.view == "shade" else Vector3(0, 1.55, 10)
		cam.rotation_degrees = Vector3(-16, 0, 0) if shot.view == "shade" else Vector3(6, 0, 0)
		canopy.visible = shot.view == "shade"
		for i in (8 if eye else 4): rig.step(0.0); await process_frame
		await RenderingServer.frame_post_draw
		var path := "%s/%s_%s.png" % [a.out, a.tag, shot.tag]
		root.get_texture().get_image().save_png(path)
		print("SHOT %s alt %.1f ev %.2f grade %s -> %s" % [shot.tag, rad_to_deg(rig.state.sun_alt), rig.ev, str(rig.finish.get_shader_parameter("grade")), path])
	quit()

func _mat(alb: Color, rough: float) -> StandardMaterial3D:
	var s := StandardMaterial3D.new()
	s.albedo_color = alb.linear_to_srgb(); s.roughness = rough; s.metallic_specular = 0.0
	return s

func _box(at: Vector3, sz: Vector3, alb: Color, rough: float) -> void:
	var n := MeshInstance3D.new(); var m := BoxMesh.new(); m.size = sz; n.mesh = m; n.position = at; n.material_override = _mat(alb, rough); root.add_child(n)

func _ball(at: Vector3, r: float, alb: Color, rough: float) -> void:
	var n := MeshInstance3D.new(); var m := SphereMesh.new(); m.radius = r; m.height = r * 2.0; n.mesh = m; n.position = at; n.material_override = _mat(alb, rough); root.add_child(n)

func _street() -> void:
	var g := MeshInstance3D.new(); var p := PlaneMesh.new(); p.size = Vector2(900, 900); g.mesh = p; g.material_override = _mat(Color(0.09, 0.09, 0.10), 0.92); root.add_child(g)
	_box(Vector3(2.1, 0.95, 3.5), Vector3(1.8, 1.3, 4.4), Color(0.03, 0.03, 0.035), 0.45)   # body, belly off the road so the shade under it reads
	_box(Vector3(-2.2, 1.1, 2.0), Vector3(0.28, 2.2, 0.28), Color(0.45, 0.45, 0.43), 0.7)   # same paint near
	_box(Vector3(-5.0, 1.1, -170.0), Vector3(0.28, 2.2, 0.28), Color(0.45, 0.45, 0.43), 0.7) # and far: haze, not a veil
	_box(Vector3(-3.2, 0.7, -2.0), Vector3(1.1, 1.4, 1.1), Color(0.62, 0.62, 0.60), 0.55)
	_box(Vector3(8.0, 3.0, -360.0), Vector3(14, 6, 1.2), Color(0.62, 0.62, 0.60), 0.55)
	_ball(Vector3(-0.2, 0.85, 6.2), 0.32, Color(0.55, 0.32, 0.24), 0.55)   # skin
	_ball(Vector3(0.7, 0.85, 5.6), 0.32, Color(0.45, 0.03, 0.02), 0.4)     # paint
	_ball(Vector3(1.5, 0.85, 6.4), 0.32, Color(0.75, 0.75, 0.73), 0.35)

func _canopy() -> Node3D:
	var c := Node3D.new(); root.add_child(c); var leaf := _mat(Color(0.015, 0.04, 0.016), 0.85)
	for ix in range(-3, 4):
		for iz in range(0, 9):
			if (ix + iz) % 3 == 0: continue   # holes, so sky light through the crown still has somewhere to come from
			var n := MeshInstance3D.new(); var m := BoxMesh.new(); m.size = Vector3(1.55, 0.32, 1.55); n.mesh = m
			n.position = Vector3(ix * 2.15, 5.4, -4.0 - iz * 2.35); n.material_override = leaf; c.add_child(n)
	for ix in [-4, 0, 4]:
		var t := MeshInstance3D.new(); var m := BoxMesh.new(); m.size = Vector3(0.35, 5.4, 0.35); t.mesh = m; t.position = Vector3(ix, 2.7, -12); t.material_override = leaf; c.add_child(t)
	c.visible = false
	return c
