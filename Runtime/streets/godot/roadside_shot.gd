extends SceneTree
## Rails, poles, signs and wires on the stand-in stretches of test_roadside.py in the app's own light. Before and after with the same cameras.
##   Tools/draw --path Runtime/app --script $PWD/Runtime/streets/godot/roadside_shot.gd --resolution 1920x1080 -- scene=<dir> gen=<cache/streets> out=<prefix> shots=name:metre:height:hour[:yaw:fov];... [scale=0.67] [cam=plain]
## Needs res://light and res://streets (plug_in.sh, or copied by hand); the ground is plain on purpose. Prints draws and triangles.
func _init() -> void: _run.call_deferred()
func _run() -> void:
	var a := {}
	for s in OS.get_cmdline_user_args(): var k := s.split("=", true, 1); a[k[0]] = k[1]
	var rig: Node3D = load("res://light/light_rig.gd").new(); root.add_child(rig); var cam := Camera3D.new(); root.add_child(cam); cam.current = true; cam.near = .15; cam.far = 14000.; cam.keep_aspect = Camera3D.KEEP_WIDTH
	load("res://core/presets.gd").apply("high", root, rig, load("res://core/streamer.gd").new(), "taa"); rig.env.sdfgi_enabled = false; rig.env.volumetric_fog_enabled = false; Engine.max_fps = 0
	root.scaling_3d_mode = Viewport.SCALING_3D_MODE_FSR2; root.use_taa = false; root.msaa_3d = Viewport.MSAA_DISABLED; root.scaling_3d_scale = float(a.get("scale", "0.67"))
	var mat := ShaderMaterial.new(); mat.shader = load("res://streets/furniture.gdshader"); var im := Image.load_from_file(a.gen + "/pack/signs.png"); im.generate_mipmaps(); mat.set_shader_parameter("signs_tex", ImageTexture.create_from_image(im)); var rects: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(a.gen + "/signs.json")); var b: Array[Vector4] = []
	for i in 16: var u: Array = rects["blade_%02d" % i].uv; b.append(Vector4(u[0], u[1], u[2], u[3]))
	mat.set_shader_parameter("blades", b); var pane := StandardMaterial3D.new(); var T: GDScript = load("res://streets/street_tile.gd"); T.info = JSON.parse_string(FileAccess.get_file_as_string(a.gen + "/furniture.json"))
	var W := {}; var d := GLTFDocument.new(); var stg := GLTFState.new(); d.append_from_file(a.scene + "/ground.glb", stg); var g: Node3D = d.generate_scene(stg); root.add_child(g)
	for n: MeshInstance3D in g.find_children("*", "MeshInstance3D", true, false):
		var m := StandardMaterial3D.new(); var key := String(n.name); m.albedo_color = {"road": Color(.60, .565, .51), "grass": Color(.27, .33, .13), "wall": Color(.76, .74, .70), "white": Color(.82, .82, .80), "yellow": Color(.86, .60, .10)}.get(key, Color.GRAY); m.roughness = .92; m.cull_mode = BaseMaterial3D.CULL_DISABLED
		if key in ["road", "grass", "wall"]: var t := NoiseTexture2D.new(); t.width = 512; t.height = 512; t.seamless = true; t.generate_mipmaps = true; var f := FastNoiseLite.new(); f.frequency = .02; f.fractal_octaves = 6; t.noise = f; var ramp := Gradient.new(); ramp.set_color(0, Color(.62, .62, .62)); ramp.set_color(1, Color.WHITE); t.color_ramp = ramp; m.albedo_texture = t; m.uv1_scale = Vector3(.11, .11, .11)
		n.material_override = m
	var sea := MeshInstance3D.new(); var pl := PlaneMesh.new(); pl.size = Vector2(6000, 6000); sea.mesh = pl; var sm := StandardMaterial3D.new(); sm.albedo_color = Color(.03, .10, .13); sm.roughness = .12; sea.material_override = sm; root.add_child(sea)
	var J: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(a.scene + "/rows.json")); var way: Array = J.path; sea.position = Vector3(way[0][0], .3, way[0][2])
	var meshes := func(n: String) -> Array:
		if not W.has(n):
			var o := []; var st := GLTFState.new(); var q := GLTFDocument.new(); q.append_from_file(a.gen + "/furniture/%s.glb" % n, st)
			for c in q.generate_scene(st).get_children(): o.append([c.mesh, String(c.name).ends_with("_pane"), int(String(c.name).get_slice("_LOD", 1).left(1))])
			W[n] = o
		return W[n]
	var near := {}; var far := {}
	for t: Dictionary in J.tiles:
		for lv in 2:
			var n := Node3D.new(); n.position = Vector3(t.x * 256., 0, t.y * 256.); root.add_child(n); (near if lv == 0 else far)[Vector2i(t.x, t.y)] = n
			for k: String in t.lods[lv]: var s := k.substr(3, k.length() - 5); T.add(n, s, t.lods[lv][k], lv, meshes.call(s), mat, pane)
	var route := PackedFloat64Array()
	for p: Array in way: route.append_array(p)
	for s: String in a.shots.split(";"):
		var q := s.split(":"); var i := int(q[1]); var p := Vector3(way[i][0], way[i][1], way[i][2]); var r := Vector3(way[i + 12][0], way[i + 12][1], way[i + 12][2]); var eye := p + Vector3.UP * float(q[2]); cam.look_at_from_position(eye, r + Vector3.UP * (float(q[2]) - .35)); if q.size() > 4: cam.rotate_y(deg_to_rad(float(q[4])))
		cam.fov = float(q[5]) if q.size() > 5 else 62.
		for c: Vector2i in near: var dd := Vector2(maxf(maxf(c.x * 256. - eye.x, eye.x - c.x * 256. - 256.), 0.), maxf(maxf(c.y * 256. - eye.z, eye.z - c.y * 256. - 256.), 0.)).length(); near[c].visible = dd <= 170.; far[c].visible = dd > 170.
		var utc := Time.get_unix_time_from_datetime_string("2026-12-25T00:00:00") + (float(q[3]) + 5.) * 3600.; var w := {"cloud": .3}
		await process_frame
		for k in 10: rig.update(utc, 25.78, -80.15, w, 6.)
		for k in 14: rig.update(utc, 25.78, -80.15, w, .1); rig.travel(p, route, PackedFloat64Array([0., 0., 0.]), .1); await RenderingServer.frame_post_draw
		root.get_texture().get_image().save_png(a.out + q[0] + ".png"); var v := root.get_viewport_rid(); var R := RenderingServer; var got := []
		for kind in [R.VIEWPORT_RENDER_INFO_TYPE_VISIBLE, R.VIEWPORT_RENDER_INFO_TYPE_SHADOW]: got.append([R.viewport_get_render_info(v, kind, R.VIEWPORT_RENDER_INFO_DRAW_CALLS_IN_FRAME), R.viewport_get_render_info(v, kind, R.VIEWPORT_RENDER_INFO_PRIMITIVES_IN_FRAME)])
		print("COST ", q[0], " picture draws ", got[0][0], " triangles ", got[0][1], " | shadows draws ", got[1][0], " triangles ", got[1][1])
	quit()
