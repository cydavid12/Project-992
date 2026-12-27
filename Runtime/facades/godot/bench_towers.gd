extends SceneTree
## Pictures of the tower kit on the bench (bench_towers.py) with the sky and light of rt/light, from the chase camera of the set path. Software rasteriser: for looks, not for speed.
##   Tools/draw --path cache/facades/bench_project -s <abs>/bench_towers.gd -- <out prefix> <w>x<h> <km>:<hour>[:side deg[:up deg[:fov]]] ...      P992_BENCH=boxes: only the outlines, no kit
func _init() -> void: _run.call_deferred()

func _mat(name_: String, here: String, tex: Dictionary) -> ShaderMaterial:
	var s := Shader.new(); var code := FileAccess.get_file_as_string(here.path_join("shaders/%s.gdshader" % name_))
	for i: String in ["shaders/neon_on", "shaders/sign_light", "neon/neon_light"]: code = code.replace("#include \"%s.gdshaderinc\"" % i.get_file(), FileAccess.get_file_as_string(here.path_join(i + ".gdshaderinc")))
	s.code = code; var m := ShaderMaterial.new(); m.shader = s; m.resource_name = name_
	for k: String in tex: m.set_shader_parameter(k, tex[k])
	return m

func _run() -> void:
	var a := OS.get_cmdline_user_args(); var here := (get_script() as Script).resource_path.get_base_dir(); var src := here.path_join("../../../cache/facades/bench").simplify_path(); var sz := a[1].split("x"); root.size = Vector2i(int(sz[0]), int(sz[1])); root.msaa_3d = Viewport.MSAA_2X
	var im := Image.load_from_file(src.path_join("noise_a.png")); im.generate_mipmaps(); var noise := ImageTexture.create_from_image(im); var rb := FileAccess.get_file_as_bytes(src.path_join("tower_rows.bin")); var rows := ImageTexture.create_from_image(Image.create_from_data(64, rb.size() / 1024, false, Image.FORMAT_RGBAF, rb))
	var pl := Image.create(4, 4, false, Image.FORMAT_RGB8); pl.fill(Color(0.665, 0.665, 0.665)); var pn := Image.create(4, 4, false, Image.FORMAT_RGB8); pn.fill(Color(0.5, 0.5, 1.0))      # the plaster scan is not on this machine
	var t := {"noise_t": noise}; var mats := {"tower_face": _mat("tower_face", here, {"noise_t": noise, "row_t": rows}), "tower_rail": _mat("tower_rail", here, {}), "tower_solid": _mat("tower_solid", here, {"noise_t": noise, "a_t": ImageTexture.create_from_image(pl), "n_t": ImageTexture.create_from_image(pn)}), "lamp": _mat("lamp", here, {}), "shade": _mat("shade", here, {}), "leaf": _mat("leaf", here, t), "solid_matt": _mat("solid", here, t), "metal": _mat("solid", here, t), "stucco": _mat("solid", here, t), "vitrine": _mat("vitrine", here, t), "cloth": _mat("cloth", here, t)}
	if FileAccess.file_exists(src.path_join("signs.png")): var si := Image.load_from_file(src.path_join("signs.png")); si.generate_mipmaps(); mats["neon"] = _mat("neon", here, {"sign_t": ImageTexture.create_from_image(si), "v_scale": 8192.0 / float(si.get_height())}); mats["tube"] = _mat("tube", here, {}); mats["glow"] = _mat("glow", here, {}); mats["bulb"] = _mat("bulb", here, {})
	var gv := StandardMaterial3D.new(); gv.vertex_color_use_as_albedo = true; gv.roughness = 0.9; gv.cull_mode = BaseMaterial3D.CULL_DISABLED; mats["ground"] = gv
	var J: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(src.path_join("bench.json"))); var world := Node3D.new(); root.add_child(world); var boxes := OS.get_environment("P992_BENCH") == "boxes"; var line: Array = J.line
	var rig := P992Light.new(); rig.quality = "test"; root.add_child(rig); var cam := Camera3D.new(); cam.keep_aspect = Camera3D.KEEP_WIDTH; cam.near = 0.15; cam.far = 9000.0; root.add_child(cam); cam.make_current(); await process_frame
	var W := func(col: Color, r: float) -> StandardMaterial3D: var q := StandardMaterial3D.new(); q.albedo_color = col; q.roughness = r; return q
	var asphalt: Material = W.call(Color(0.19, 0.19, 0.19), 0.9); var walk: Material = W.call(Color(0.5, 0.42, 0.37), 0.9); var ground: Material = W.call(Color(0.36, 0.35, 0.32), 0.95)
	var gl := {}      # mesh cache
	for job: String in a.slice(2):
		var p := job.split(":"); var i := int(float(p[0]) * 200.0); var o := Vector3(line[i][0], line[i][1], line[i][2]); var f := Vector3(line[i + 2][0], line[i + 2][1], line[i + 2][2]) - o; f.y = 0.0; f = f.normalized()
		for c in world.get_children(): c.queue_free()
		var eye := o - f * 6.4 + Vector3(0, 2.1, 0); var dir := f.rotated(Vector3.UP, -deg_to_rad(float(p[2]) if p.size() > 2 else 0.0)); dir = (dir + Vector3.UP * tan(deg_to_rad(float(p[3]) if p.size() > 3 else 1.0))).normalized()
		cam.fov = float(p[4]) if p.size() > 4 else 54.0; cam.look_at_from_position(eye, eye + dir)
		for e in [] if J.has("real") else [[34.0, -0.02, walk], [15.0, 0.0, asphalt]]:
			var st := SurfaceTool.new(); st.begin(Mesh.PRIMITIVE_TRIANGLES); var hw: float = e[0] / 2.0
			for k in range(maxi(i - 60, 1), mini(i + 200, line.size() - 1)):
				var u := Vector3(line[k][0], line[k][1] + e[1], line[k][2]); var v := Vector3(line[k + 1][0], line[k + 1][1] + e[1], line[k + 1][2]); var d := (v - u); d.y = 0.0
				if d.length() < 0.1: continue
				var n := Vector3(-d.z, 0, d.x).normalized() * hw
				for x in [u - n, u + n, v + n, u - n, v + n, v - n]: st.set_normal(Vector3.UP); st.add_vertex(x)
			var r := MeshInstance3D.new(); r.mesh = st.commit(); r.material_override = e[2]; world.add_child(r)
			if (r.mesh as ArrayMesh).get_surface_count() > 0: (e[2] as StandardMaterial3D).cull_mode = BaseMaterial3D.CULL_DISABLED
		var g := MeshInstance3D.new(); var gm := PlaneMesh.new(); gm.size = Vector2(9000, 9000); g.mesh = gm; g.position = Vector3(o.x, o.y - 0.12, o.z); g.material_override = ground; world.add_child(g); var tris := 0
		if J.has("real"): g.position.y -= 1.5
		var all_: Array = J.houses.duplicate(); if J.has("real"): all_.append({"id": "ground", "origin": J.real, "near": 0})      # bench/downtown_view.py: the real ground and heights
		for h: Dictionary in all_:
			var at := Vector3(h.origin[0], h.origin[1] if J.has("real") else o.y + 0.1, h.origin[2]); var d := Vector2(at.x - eye.x, at.z - eye.z).length(); if d > 2600.0: continue
			var lod := 0 if d < 300.0 else 1 if d < 750.0 else 2 if d < 1600.0 else 3; var fs := ["%s_lod%d.glb" % [h.id, lod]] if h.id != "ground" else ["ground.glb"]
			if lod == 0 and int(h.near) > 0 and d < 160.0: fs.append(h.id + "_near.glb")
			if boxes: continue
			for fn: String in fs:
				if not gl.has(fn):
					var doc := GLTFDocument.new(); var gs := GLTFState.new(); doc.append_from_file(src.path_join(fn), gs); var n := doc.generate_scene(gs); var me: ArrayMesh = null
					for m: Node in n.find_children("*", "MeshInstance3D", true, false): me = (m as MeshInstance3D).mesh
					for m: Node in n.find_children("*", "ImporterMeshInstance3D", true, false): me = m.get("mesh").get_mesh()
					for s in me.get_surface_count():
						var nm := me.surface_get_material(s).resource_name; if not mats.has(nm): push_error("no material " + nm)
						else: me.surface_set_material(s, mats[nm])
					gl[fn] = me; n.free()
				var mi := MeshInstance3D.new(); mi.mesh = gl[fn]; mi.position = at; world.add_child(mi)
		if boxes:
			for h: Dictionary in J.boxes:
				var pts := PackedVector2Array(); for q: Array in h.ring: pts.append(Vector2(q[0], q[1]))
				var c := CSGPolygon3D.new(); c.polygon = pts; c.depth = h.h; c.rotation.x = -PI / 2.0; c.position.y = o.y + 0.1; c.material = ground; world.add_child(c)
		rig.set_time({"year": 2026, "month": 12, "day": 25}, float(p[1])); rig.utc = -1.0; rig.set_weather("broken" if p.size() > 5 else "fair" if false else "clear", 0.0); rig.snap()
		if rig.lamp_level > 0.5:      # the street lamps the city would have
			for k in range(-4, 24, 6):
				var l := OmniLight3D.new(); l.omni_range = 26.0; l.light_color = Color(1.0, 0.72, 0.42); l.light_energy = 1.0; l.light_intensity_lumens = 9000.0; world.add_child(l)
				var c0 := Vector3(line[i + k][0], line[i + k][1] + 7.5, line[i + k][2]); l.position = c0 + f.cross(Vector3.UP) * (9.0 if (k / 6) % 2 == 0 else -9.0)
		for k in int(OS.get_environment("WARM") if OS.has_environment("WARM") else "14"):
			RenderingServer.global_shader_parameter_set("p992_night", rig.lamp_level); RenderingServer.global_shader_parameter_set("p992_lit_home", 0.42); RenderingServer.global_shader_parameter_set("p992_lit_office", 0.32); RenderingServer.global_shader_parameter_set("p992_lit_shop", 1.0); await process_frame
		await RenderingServer.frame_post_draw; var f2 := a[0] + "km%s_%s.png" % [p[0].replace(".", "_"), p[1].replace(".", "_") + ("_s" + p[2] if p.size() > 2 else "")]; root.get_texture().get_image().save_png(f2)
		print("wrote ", f2, " eye ", eye, " triangles ", RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_PRIMITIVES_IN_FRAME), " draws ", RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_DRAW_CALLS_IN_FRAME))
	quit()
