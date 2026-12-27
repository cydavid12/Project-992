extends SceneTree
## Miami's broad leaves and lawn beside a road, in the app's own light and grade (Runtime/light), for judging their colour. Needs a project with nature, nature_assets and light in it (Runtime/app after plug_in.sh).
## Tools/draw --path Runtime/app --script res://nature/tools/greens_light.gd -- <out prefix> [hour=14.2] [date=2026-12-25] [size=1280x720] [shots=road,near,far,back] [weather=clear] [lamps]
## lamps: street lamps on both sides (for hour=21). Prints triangles, draws and the mean colour (sRGB, 0..255) of every kind: each picture is drawn again with that kind hidden, what changes belongs to it.
const SHOTS := {"road": [Vector3(0., 1.9, 4.), Vector3(.6, 1.9, -20.), 62.], "near": [Vector3(2.6, 1.7, -9.), Vector3(8.4, 1.7, -14.5), 50.], "far": [Vector3(0., 2.2, 75.), Vector3(1., 2.6, -20.), 26.], "back": [Vector3(0., 1.9, -120.), Vector3(.6, 2.2, -80.), 55.]}
func _init() -> void: _run.call_deferred()
func _run() -> void:
	var a := OS.get_cmdline_user_args(); var o := {"shots": "road,near,far", "size": "1280x720", "hour": "14.2", "date": "2026-12-25", "weather": "clear", "q": "test"}; for s in a: if "=" in s: o[s.get_slice("=", 0)] = s.get_slice("=", 1)
	Nature.globals(); var big := Vector2i(int(o.size.get_slice("x", 0)), int(o.size.get_slice("x", 1))); var V := RenderingServer; V.directional_shadow_atlas_set_size(4096, true); root.size = Vector2i(160, 90); root.use_taa = true
	var cam := Camera3D.new(); root.add_child(cam); cam.current = true; cam.keep_aspect = Camera3D.KEEP_WIDTH; cam.near = .15; cam.far = 20000.
	var rig = load("res://light/light_rig.gd").new(); rig.quality = o.q; rig.manual = true; root.add_child(rig); var d: PackedStringArray = o.date.split("-"); rig.set_time({"year": int(d[0]), "month": int(d[1]), "day": int(d[2])}, float(o.hour)); rig.set_weather(o.weather, 0.); rig.snap()
	for g in [[Vector2(3000., 3000.), Color(.07, .10, .03), 0., 0.], [Vector2(12., 3000.), Color(.15, .147, .14), .03, 0.]]: var m := MeshInstance3D.new(); var q := PlaneMesh.new(); q.size = g[0]; var mt := StandardMaterial3D.new(); mt.albedo_color = (g[1] as Color).linear_to_srgb(); mt.roughness = .9; q.material = mt; m.mesh = q; m.position = Vector3(g[3], g[2], 0.); root.add_child(m)
	var lawn := MeshInstance3D.new(); var lq := PlaneMesh.new(); lq.size = Vector2(60., 400.); lawn.mesh = lq; lawn.position = Vector3(0., .02, -120.); root.add_child(lawn); lawn.material_override = NatureCover.ground("lawn")
	var wall := MeshInstance3D.new(); var wb := BoxMesh.new(); wb.size = Vector3(.3, .85, 300.); var wm := StandardMaterial3D.new(); wm.albedo_color = Color(.42, .39, .34).linear_to_srgb(); wm.roughness = .9; wb.material = wm; wall.mesh = wb; wall.position = Vector3(-6.6, .42, -130.); root.add_child(wall)
	if "lamps" in a: for i in 8: var l := SpotLight3D.new(); l.light_color = Color(1., .80, .55); l.light_energy = 60.; l.spot_range = 24.; l.spot_angle = 68.; l.position = Vector3(6.5 if i % 2 else -6.5, 8.5, -6. - i * 17.); l.rotation.x = -PI / 2.; root.add_child(l)
	var K := {"grape": {}, "oak": {}, "hedge": {}, "bougain": {}, "maquis": {}}; var put := func(k: String, sp: String, v: int, x: float, z: float, s: float): var h := fposmod(x * 7.1 + z * .618, 1.); K[k].get_or_add("%s|%d" % [sp, v], []).append_array([x, 0., z, h * 6.28, s, h, h * .3])
	for i in 26: put.call("grape", "seagrape", i % 4, 9.0 + 1.4 * fposmod(i * .618, 1.), -9. - i * 2.6 - 14. * floorf(i / 5.), .75 + .5 * fposmod(i * .39, 1.))
	for i in 16: put.call("oak", "liveoak", i % 4, -11.5, -8. - i * 13., .9)
	for i in 26: put.call("hedge", "hedge", i % 3, -8.6, -20. - i, .9)
	for i in 5: put.call("bougain", "bougainvillea", i % 4, 8.6, -23. - i * 27., 1.); put.call("maquis", "maquis", i % 4, 8.4, -25.5 - i * 27., .9); put.call("maquis", "maquis", (i + 1) % 4, 9.9, -26.5 - i * 27., 1.1)
	var F := {}; for k in K: var f := NatureField.new(); root.add_child(f); f.add_tile("t", [0., 0., 0.], K[k]); f.set_lod(1.); F[k] = f
	F["lawn"] = lawn; V.global_shader_parameter_set("p992_wind", Vector2(2., .5)); V.global_shader_parameter_set("p992_time", 11.)
	for n: String in o.shots.split(","):
		var s: Array = SHOTS[n]; cam.fov = s[2]; cam.look_at_from_position(s[0], s[1]); root.size = Vector2i(160, 90)
		for k in K: F[k].follow(cam, Vector3.ZERO, true)
		for i in 12: rig.step(.4); await process_frame
		root.size = big; for i in 7: rig.step(.4 if i < 4 else 0.); await process_frame
		await V.frame_post_draw; var im := root.get_texture().get_image(); im.save_png("%s_%s.png" % [a[0], n])
		var tri := V.viewport_get_render_info(root.get_viewport_rid(), V.VIEWPORT_RENDER_INFO_TYPE_VISIBLE, V.VIEWPORT_RENDER_INFO_PRIMITIVES_IN_FRAME); var dr := V.viewport_get_render_info(root.get_viewport_rid(), V.VIEWPORT_RENDER_INFO_TYPE_VISIBLE, V.VIEWPORT_RENDER_INFO_DRAW_CALLS_IN_FRAME); var L := "%s: %.3f M triangles, %d draws" % [n, tri / 1e6, dr]
		for k in (F if not "quick" in a else {}):
			F[k].hide(); for i in 3: rig.step(0.); await process_frame
			await V.frame_post_draw; var w := root.get_texture().get_image(); F[k].show(); var c := Vector3.ZERO; var hi := []; var num := 0
			for y in range(0, big.y, 3): for x in range(0, big.x, 3):
				var p := im.get_pixel(x, y); var q := w.get_pixel(x, y); if absf(p.r - q.r) + absf(p.g - q.g) + absf(p.b - q.b) > .12: c += Vector3(p.r, p.g, p.b); hi.append(p); num += 1
			if num < 20: continue
			hi.sort_custom(func(e, f): return e.g > f.g); var h: Color = hi[hi.size() / 10]; c *= 255. / num; L += " | %s mean %d %d %d, brightest tenth from %d %d %d" % [k, c.x, c.y, c.z, h.r * 255, h.g * 255, h.b * 255]
		print(L)
	quit()
