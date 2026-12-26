extends SceneTree
## What colour have things after dark where no lamp stands? Asphalt, a white wall and silver paint under the real sky, moon, camera balance and film; prints hue, saturation, value.
##   Tools/draw --path Runtime/app --resolution 640x360 -s tests/unlit.gd -- out=DIR [shares=0,0.78] [cases=dusk,lamps,dark,moon] [probe=0]
## shares: values of P992Light.unlit_grey, 0 = as before 26 December. No meter: places without lamps get the 1.5 stops night_stops() allows, so nothing depends on read-backs.
const CASES := {"dusk": [24, 18.0, 0.0, false], "lamps": [9, 21.0, 0.0, true], "dark": [9, 21.0, 1.5, false], "moon": [23, 22.5, 1.5, false]}      # December day, hour, stops, lamps
const AT := {"asphalt": Vector3(-1.6, 0, -4.0), "wall": Vector3(2.5, 2.6, -9.0), "silver": Vector3(0.9, 0.95, -4.05)}
var a := {"out": "/tmp/unlit", "shares": "0,0.78", "cases": "moon,dark,lamps,dusk", "probe": "0"}
func _box(s: Vector3, c: Color, at: Vector3, rough := 0.9, metal := 0.0) -> void:
	var m := StandardMaterial3D.new(); m.albedo_color = c; m.roughness = rough; m.metallic = metal; var b := BoxMesh.new(); b.size = s; var n := MeshInstance3D.new(); n.mesh = b; n.material_override = m; n.position = at; root.add_child(n)
func _init() -> void:
	for s in OS.get_cmdline_user_args(): var k := s.split("=", true, 1); a[k[0]] = k[1]
	DirAccess.make_dir_recursive_absolute(a.out); root.size = Vector2i(640, 360); root.use_debanding = false; root.positional_shadow_atlas_size = 1024
	RenderingServer.directional_shadow_atlas_set_size(1024, false)
	_box(Vector3(200, 0.2, 200), Color(0.36, 0.36, 0.355), Vector3(0, -0.1, -40)); _box(Vector3(9, 6, 0.4), Color(0.9, 0.9, 0.89), Vector3(4.5, 3, -9.2)); _box(Vector3(1.8, 0.9, 0.9), Color(0.80, 0.805, 0.81), Vector3(0.9, 0.45, -4.0), 0.38, 0.6)
	var rig := P992Light.new(); rig.quality = "test"; rig.set_place("miami"); rig.set_weather("clear", 0.0); rig.night_k = 3900.0
	var cam := Camera3D.new(); cam.near = 0.1; cam.far = 4000; cam.fov = 50; root.add_child(cam); cam.make_current(); await process_frame
	cam.look_at_from_position(Vector3(0, 1.9, 1.2), Vector3(0.3, 1.5, -8)); rig.manual = true; root.add_child(rig); rig.env.ssr_enabled = false; rig.env.ssao_enabled = false; rig._sky.process_mode = Sky.PROCESS_MODE_QUALITY; rig._sky.radiance_size = Sky.RADIANCE_SIZE_64      # the app spreads a change of the sky over many frames; here each shot must have its own light
	var lamps: Node3D = load("res://core/lamp_shadows.gd").new(); root.add_child(lamps); await process_frame; var at: Array[Transform3D] = [Transform3D(Basis(), Vector3(-4.5, 3.75, -5.0))]; lamps.add_group("one", at, "post_top", 3.75)
	if a.probe == "1": var r := ReflectionProbe.new(); r.size = Vector3(60, 30, 60); r.max_distance = 200.0; r.ambient_mode = ReflectionProbe.AMBIENT_ENVIRONMENT; r.update_mode = ReflectionProbe.UPDATE_ALWAYS; r.position = Vector3(0, 3.0, -2.0); root.add_child(r)
	for c: String in a.cases.split(","):
		var q: Array = CASES[c]; rig.set_time({"year": 2026, "month": 12, "day": q[0]}, q[1]); rig.ev_bias = q[2]; rig.snap()
		for s: String in a.shares.split(","):
			rig.unlit_grey = float(s)
			for i in 9: rig.step(0.0); lamps.update(cam, 1.0 if q[3] else 0.0, rig); await process_frame
			await RenderingServer.frame_post_draw; var im := root.get_texture().get_image(); im.save_jpg("%s/%s_%s.jpg" % [a.out, c, s], 0.93)
			var line := "UNLIT %-5s share %s sun %.1f moon %.0f ev %.2f lamps %.2f |" % [c, s, rad_to_deg(rig.state.sun_alt), rad_to_deg(asin(rig.state.moon_dir.y)), rig.ev, rig.lamp_level]
			for k: String in AT: line += " %s %s |" % [k, _seen(im, cam, AT[k])]
			print(line)
			if q[3]: print("  away from the lamp: ", " ".join([1.0, 3.0, 5.0, 7.0, 9.0].map(func(d: float) -> String: return "%.0f m %s;" % [d, _seen(im, cam, Vector3(-4.5 + d * 0.35, 0, -5.0 - d))])))
	quit()
func _seen(im: Image, cam: Camera3D, p: Vector3) -> String:
	var u := Vector2i(cam.unproject_position(p)); var s := Color(0, 0, 0)
	for y in range(-3, 4): for x in range(-3, 4): s += im.get_pixelv((u + Vector2i(x, y)).clamp(Vector2i.ZERO, im.get_size() - Vector2i.ONE))
	s /= 49.0; return "h%.0f s%.2f v%.2f" % [s.h * 360.0, s.s, s.v]
