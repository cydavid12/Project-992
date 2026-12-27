extends SceneTree
## Palms and live oaks in the app's own light and grade (Runtime/light), for judging their colour. Needs a project with nature, nature_assets and light in it (Runtime/app after plug_in.sh).
## Tools/draw --path Runtime/app --script res://nature/tools/palm_light.gd -- <out prefix> [hour=14.2] [date=2026-12-25] [size=1280x720] [shots=street,crown,far] [weather=clear] [sp=coconut,royal,sabal] [scale=0.58] [lod=0.6] [quick]
## Prints the mean colour (sRGB, 0..255) of the palms and of the oaks: every picture is drawn a second time with one kind hidden, what changes belongs to it.
const SHOTS := {"street": [Vector3(1.8, 2., 6.), Vector3(3.2, 3.6, -20.), 62.], "crown": [Vector3(3., 1.7, -13.), Vector3(8.6, 7.2, -26.), 46.], "far": [Vector3(1.8, 2., 60.), Vector3(2.6, 5., -40.), 24.], "back": [Vector3(1.8, 2., -150.), Vector3(5., 6., -110.), 50.]}
func _init() -> void: _run.call_deferred()
func _run() -> void:
	var a := OS.get_cmdline_user_args(); var o := {"shots": "street,crown,far", "size": "1280x720", "hour": "14.2", "date": "2026-12-25", "weather": "clear", "sp": "coconut,royal,sabal", "q": "test", "scale": "1", "lod": "1"}; for s in a: if "=" in s: o[s.get_slice("=", 0)] = s.get_slice("=", 1)
	Nature.globals(); var big := Vector2i(int(o.size.get_slice("x", 0)), int(o.size.get_slice("x", 1))); var V := RenderingServer; V.directional_shadow_atlas_set_size(4096, true); root.size = Vector2i(160, 90); root.use_taa = float(o.scale) >= 1.; if float(o.scale) < 1.: root.scaling_3d_mode = Viewport.SCALING_3D_MODE_FSR2; root.scaling_3d_scale = float(o.scale)
	var cam := Camera3D.new(); root.add_child(cam); cam.current = true; cam.keep_aspect = Camera3D.KEEP_WIDTH; cam.near = .15; cam.far = 20000.
	var rig = load("res://light/light_rig.gd").new(); rig.quality = o.q; rig.manual = true; root.add_child(rig); var d: PackedStringArray = o.date.split("-"); rig.set_time({"year": int(d[0]), "month": int(d[1]), "day": int(d[2])}, float(o.hour)); rig.set_weather(o.weather, 0.); rig.snap()
	for g in [[Vector2(3000., 3000.), Color(.07, .10, .03), 0.], [Vector2(26., 3000.), Color(.36, .34, .31), .01], [Vector2(14., 3000.), Color(.15, .147, .14), .02]]: var m := MeshInstance3D.new(); var q := PlaneMesh.new(); q.size = g[0]; var mt := StandardMaterial3D.new(); mt.albedo_color = (g[1] as Color).linear_to_srgb(); mt.roughness = .9; q.material = mt; m.mesh = q; m.position.y = g[2]; root.add_child(m)
	for i in 6: var b := MeshInstance3D.new(); var bm := BoxMesh.new(); bm.size = Vector3(14., 9. + 4. * (i % 3), 30.); var wm := StandardMaterial3D.new(); wm.albedo_color = [Color(.62, .60, .55), Color(.55, .42, .36), Color(.45, .55, .52)][i % 3].linear_to_srgb(); wm.roughness = .9; bm.material = wm; b.mesh = bm; b.position = Vector3(23., bm.size.y * .5, -20. - i * 33.); root.add_child(b)
	var P := {}; var Q := {}; var sp: PackedStringArray = o.sp.split(",")
	for i in 22: P.get_or_add("palm_%s|%d" % [sp[i % sp.size()], [0, 1, 0, 1, 2, 3][i % 6]], []).append_array([9.2, 0., -10. - i * 9., i * 2.4, .9 + .2 * fposmod(i * .618, 1.), fposmod(i * .618, 1.), .05]); Q.get_or_add("liveoak|%d" % (i % 3), []).append_array([-11., 0., -14. - i * 11., i * 1.7, .9, fposmod(i * .618, 1.), 0.])
	var F := []; for t in [P, Q]: var f := NatureField.new(); root.add_child(f); f.add_tile("t", [0., 0., 0.], t); f.set_lod(float(o.lod)); F.append(f)
	V.global_shader_parameter_set("p992_wind", Vector2(2., .5)); V.global_shader_parameter_set("p992_time", 11.)
	for n: String in o.shots.split(","):
		var s: Array = SHOTS[n]; cam.fov = s[2]; cam.look_at_from_position(s[0], s[1]); root.size = Vector2i(160, 90); for f in F: f.show(); f.follow(cam, Vector3.ZERO, true)
		for i in 12: rig.step(.4); await process_frame
		root.size = big; for i in 7: rig.step(.4 if i < 4 else 0.); await process_frame
		await V.frame_post_draw; var im := root.get_texture().get_image(); im.save_png("%s_%s.png" % [a[0], n])
		var tri := V.viewport_get_render_info(root.get_viewport_rid(), V.VIEWPORT_RENDER_INFO_TYPE_VISIBLE, V.VIEWPORT_RENDER_INFO_PRIMITIVES_IN_FRAME); var dr := V.viewport_get_render_info(root.get_viewport_rid(), V.VIEWPORT_RENDER_INFO_TYPE_VISIBLE, V.VIEWPORT_RENDER_INFO_DRAW_CALLS_IN_FRAME); var L := "%s: %.3f M triangles, %d draws" % [n, tri / 1e6, dr]
		for k in (0 if "quick" in a else 2):
			F[k].hide(); for i in 4: rig.step(0.); await process_frame
			await V.frame_post_draw; var w := root.get_texture().get_image(); F[k].show(); var c := Vector3.ZERO; var hi := []; var num := 0
			for y in range(0, big.y * 3 / 4, 2): for x in range(0, big.x, 2):
				var p := im.get_pixel(x, y); var q := w.get_pixel(x, y); if absf(p.r - q.r) + absf(p.g - q.g) + absf(p.b - q.b) > .25: c += Vector3(p.r, p.g, p.b); hi.append(p); num += 1
			if num == 0: continue
			hi.sort_custom(func(e, f): return e.g > f.g); var h: Color = hi[hi.size() / 10]; c *= 255. / num; L += " | %s mean %d %d %d, brightest tenth from %d %d %d" % [["palms", "oaks"][k], c.x, c.y, c.z, h.r * 255, h.g * 255, h.b * 255]
		print(L)
	quit()
