extends SceneTree
## Pictures of a planted street in plain daylight, for looking at crowns: Tools/draw --path Runtime/nature/test --script res://nature/tools/stand.gd -- <out prefix> [shots=front,back,near,far] [size=1280x720] [q=1.3] [overdraw]
## front: sun behind the camera; back: sun ahead, through the leaves; near: below a crown; far: 100 m and more. Prints triangles and draw calls of the main view.
const SHOTS := {"front": [Vector3(0., 1.75, 0.), Vector3(0., 3.4, -20.), 25.], "back": [Vector3(0., 1.75, 0.), Vector3(0., 3.6, -20.), 12.], "near": [Vector3(-5., 1.75, -8.), Vector3(-9.5, 6., -24.), 40.], "far": [Vector3(0., 1.75, 60.), Vector3(0., 3.5, 0.), 20.]}
func _init() -> void: _run.call_deferred()
func _run() -> void:
	var a := OS.get_cmdline_user_args(); var o := {"shots": "front,back,near,far", "size": "1280x720", "q": "1.3"}; for s in a: if "=" in s: o[s.get_slice("=", 0)] = s.get_slice("=", 1)
	Nature.globals(); root.size = Vector2i(int(o.size.get_slice("x", 0)), int(o.size.get_slice("x", 1))); root.use_taa = not "overdraw" in a; var V := RenderingServer; V.directional_shadow_atlas_set_size(4096, false); V.directional_soft_shadow_filter_set_quality(V.SHADOW_QUALITY_SOFT_MEDIUM)
	var cam := Camera3D.new(); root.add_child(cam); cam.current = true; cam.keep_aspect = Camera3D.KEEP_WIDTH; cam.fov = 60.; cam.near = .15; cam.far = 3000.; var sun := DirectionalLight3D.new(); root.add_child(sun); sun.shadow_enabled = true; sun.light_energy = 3.; sun.light_color = Color(1., .94, .85); sun.light_angular_distance = .5; sun.directional_shadow_max_distance = 200.
	var we := WorldEnvironment.new(); var e := Environment.new(); root.add_child(we); we.environment = e; var sky := Sky.new(); var pm := ProceduralSkyMaterial.new(); pm.sky_top_color = Color(.22, .42, .75); pm.sky_horizon_color = Color(.68, .79, .90); pm.ground_horizon_color = Color(.60, .60, .58); pm.ground_bottom_color = Color(.30, .29, .27); sky.sky_material = pm; e.background_mode = Environment.BG_SKY; e.sky = sky; e.ambient_light_source = Environment.AMBIENT_SOURCE_SKY; e.tonemap_mode = Environment.TONE_MAPPER_AGX; e.tonemap_exposure = 1.05; e.fog_enabled = true; e.fog_density = .0006; e.fog_light_color = Color(.72, .80, .90)
	for g in [[Vector2(3000., 3000.), Color(.20, .25, .12), 0.], [Vector2(13., 3000.), Color(.13, .13, .135), .02]]: var m := MeshInstance3D.new(); var q := PlaneMesh.new(); q.size = g[0]; var mt := StandardMaterial3D.new(); mt.albedo_color = g[1]; mt.roughness = .9; q.material = mt; m.mesh = q; m.position.y = g[2]; root.add_child(m)
	var P := {}
	for i in 40:
		var z := 20. - i * 11.; var h := fposmod(i * .618, 1.); for r in [["liveoak|%d" % (i % 4), -9.5, 0., .85 + .3 * h], [("palm_%s|%d" % [["coconut", "royal", "sabal"][i % 3], i % 4]), 9.5, 3., .9 + .2 * h], ["seagrape|%d" % (i % 4), 14., 6., 1.], ["liveoak|%d" % ((i + 1) % 4), -21., 5., 1.1]]: P.get_or_add(r[0], []).append_array([r[1], 0., z + r[2], h * 6.28, r[3], h, 0.])
	for i in 60: P.get_or_add("hedge|%d" % (i % 3), []).append_array([12., 0., -i * 1., 1.571, 1., .5, 0.])
	var f := NatureField.new(); root.add_child(f); f.add_tile("t", [0., 0., 0.], P); f.set_lod(float(o.q)); V.global_shader_parameter_set("p992_wind", Vector2(2., .5)); V.global_shader_parameter_set("p992_time", 11.)
	if "overdraw" in a: root.debug_draw = Viewport.DEBUG_DRAW_OVERDRAW; e.background_mode = Environment.BG_COLOR; e.background_color = Color.BLACK
	for n: String in o.shots.split(","):
		var s: Array = SHOTS[n]; sun.rotation = Vector3(deg_to_rad(-38.), deg_to_rad(s[2]), 0.) if s[2] != 12. else Vector3(deg_to_rad(-24.), deg_to_rad(192.), 0.); cam.look_at_from_position(s[0], s[1]); f.follow(cam, Vector3.ZERO, true); for i in (3 if "overdraw" in a else 10): await V.frame_post_draw
		var im := root.get_texture().get_image(); im.save_png("%s_%s.png" % [a[0], n]); im.convert(Image.FORMAT_RGBF); var by := im.get_data().to_float32_array(); var sum := 0.; for i in range(0, by.size(), 30): sum += by[i]
		print("%s: mean red %.4f, triangles %.2f M, draws %d" % [n, sum / (by.size() / 30.), V.viewport_get_render_info(root.get_viewport_rid(), V.VIEWPORT_RENDER_INFO_TYPE_VISIBLE, V.VIEWPORT_RENDER_INFO_PRIMITIVES_IN_FRAME) / 1e6, V.viewport_get_render_info(root.get_viewport_rid(), V.VIEWPORT_RENDER_INFO_TYPE_VISIBLE, V.VIEWPORT_RENDER_INFO_DRAW_CALLS_IN_FRAME)])
	quit()
