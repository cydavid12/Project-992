extends SceneTree
## Stills on plain houses: Tools/draw --path Runtime/rooftops/test -s res://shot.gd -- PACK OUTDIR WxH [name,name]   (views.json; P992_LIGHT as in rt/light)
func _init() -> void:
	var a := OS.get_cmdline_user_args(); var s := a[2].split("x"); root.size = Vector2i(int(s[0]), int(s[1])); root.msaa_3d = Viewport.MSAA_4X
	var dir := ProjectSettings.globalize_path("res://")
	var roofs: Node3D = (load_script(dir.path_join("../rooftops.gd"))).new(); root.add_child(roofs)
	if not roofs.setup(null, a[0]): print("FAIL setup"); quit(1); return
	var loaded := {}; for k: Vector2i in roofs._cells: loaded[k] = true
	var rig := P992Light.new(); rig.quality = "test"; root.add_child(rig); rig.sun.directional_shadow_max_distance = 600.0
	root.add_child(_city(JSON.parse_string(FileAccess.get_file_as_string(dir.path_join("../test_city.json"))).buildings))
	var g := MeshInstance3D.new(); var pm := PlaneMesh.new(); pm.size = Vector2(16000, 16000); g.mesh = pm; var gm := StandardMaterial3D.new(); gm.albedo_color = Color(.2, .21, .2); gm.roughness = .9; g.material_override = gm; g.position.y = 1.45; root.add_child(g)
	var cam := Camera3D.new(); cam.near = .2; cam.far = 14000.0; cam.keep_aspect = Camera3D.KEEP_WIDTH; root.add_child(cam); cam.make_current()
	await process_frame
	var warm := int(OS.get_environment("WARM")) if OS.has_environment("WARM") else 12
	for v: Dictionary in JSON.parse_string(FileAccess.get_file_as_string(dir.path_join("views.json"))):
		if a.size() > 3 and not v.name in a[3].split(","): continue
		cam.fov = v.get("fov", 54.0); cam.look_at_from_position(Vector3(v.eye[0], v.eye[1], v.eye[2]), Vector3(v.at[0], v.at[1], v.at[2]))
		rig.set_time({"year": 2026, "month": 12, "day": 25}, float(v.get("hour", 10.0))); rig.utc = -1.0; rig.set_weather(v.get("weather", "clear"), 0.0); rig.snap()
		RenderingServer.global_shader_parameter_set("p992_wind", Vector2(5, 2)); RenderingServer.global_shader_parameter_set("p992_wetness", v.get("wet", 0.0))
		roofs.enabled = not v.get("bare", false); roofs.follow(PackedFloat64Array([0, 0, 0]), loaded, 0.0)
		roofs.life(0.0, float(v.get("hour", 10.0)), 3, Vector2(5, 2), 0.0)
		for i in warm:
			RenderingServer.global_shader_parameter_set("p992_night", rig.lamp_level); RenderingServer.global_shader_parameter_set("p992_time", 4.0 + i * .05); await process_frame
		await RenderingServer.frame_post_draw
		root.get_texture().get_image().save_jpg(a[1].path_join(v.name + ".jpg"), .92)
		print("shot ", v.name, " draws ", root.get_render_info(Viewport.RENDER_INFO_TYPE_VISIBLE, Viewport.RENDER_INFO_DRAW_CALLS_IN_FRAME), " triangles ", root.get_render_info(Viewport.RENDER_INFO_TYPE_VISIBLE, Viewport.RENDER_INFO_PRIMITIVES_IN_FRAME))
	quit()

func load_script(p: String) -> GDScript:
	var c := GDScript.new(); c.source_code = FileAccess.get_file_as_string(p); c.resource_path = p; c.reload(); return c

func _city(B: Array) -> MeshInstance3D:
	var st := SurfaceTool.new(); st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var pal := [Color(.78, .75, .68), Color(.7, .72, .72), Color(.82, .72, .6), Color(.55, .6, .62), Color(.8, .8, .77)]
	for b: Dictionary in B:
		var q := PackedVector2Array(); for p: Array in b.footprint: q.append(Vector2(p[0], -p[1]))
		if q[0].distance_to(q[-1]) < .01: q.remove_at(q.size() - 1)
		if Geometry2D.is_polygon_clockwise(q): q.reverse()
		st.set_color(pal[hash(b.id) % 5]); var z0: float = b.base - 1.0; var z1: float = b.top; var zr: float = b.roof
		for i in q.size():
			var u := q[i]; var v := q[(i + 1) % q.size()]; var d := v - u; var L := d.length(); if L < .02: continue
			var n := Vector3(d.y, 0, -d.x) / L
			for t in [[u, z0, 0.0, 0.0], [v, z1, L, z1 - z0], [v, z0, L, 0.0], [u, z0, 0.0, 0.0], [u, z1, 0.0, z1 - z0], [v, z1, L, z1 - z0]]:
				st.set_normal(n); st.set_uv(Vector2(t[2], t[3])); st.add_vertex(Vector3(t[0].x, t[1], t[0].y))
			for t in [[u, zr], [v, zr], [v, z1], [u, zr], [v, z1], [u, z1]]: st.set_normal(-n); st.set_uv(Vector2.ZERO); st.add_vertex(Vector3(t[0].x, t[1], t[0].y))
		var tri := Geometry2D.triangulate_polygon(q)
		for k in range(0, tri.size(), 3):
			var P := [q[tri[k]], q[tri[k + 1]], q[tri[k + 2]]]
			if (P[1] - P[0]).cross(P[2] - P[0]) < 0: P.reverse()
			for p: Vector2 in P: st.set_normal(Vector3.UP); st.set_uv(Vector2.ZERO); st.add_vertex(Vector3(p.x, zr, p.y))
	var m := MeshInstance3D.new(); m.mesh = st.commit(); var mat := ShaderMaterial.new(); var sh := Shader.new(); sh.code = FileAccess.get_file_as_string("res://block.gdshader"); mat.shader = sh; m.material_override = mat; return m
