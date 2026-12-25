extends SceneTree
## Causeway of thin things, filmed frame by frame the same way for every setting. See run.sh. Arguments after --: out=DIR frames=60 speed=20 runs=name:key=value,key=value;name:...
## The picture is the middle of the Mac's: 960 pixels of 2940 at the same pixels per degree (54 degrees wide).
## keys: ss=1 (the truth: twice the size per side and 4 samples), mask=1 (flat colour per kind), up=fsr2|taa|none, scale, msaa, thin (pixels), most (times), paint=1 (AA paint), crisp (mip bias of leaves), blade (pixels), bias, still=1
const KINDS := {"rail": Color(1, 0, 0), "post": Color(0, 1, 0), "sign": Color(0, 0, 1), "wire": Color(1, 1, 0), "mast": Color(1, 0, 1), "fence": Color(0, 1, 1), "paint": Color(1, 1, 1), "leaf": Color(1, .5, 0), "frond": Color(.5, 1, 0)}
var a := {"out": "/tmp", "frames": "60", "speed": "20", "runs": "base:"}
var mat := {}; var cam: Camera3D
func _init() -> void:
	for s in OS.get_cmdline_user_args(): a[s.get_slice("=", 0)] = s.substr(s.find("=") + 1)
	_go.call_deferred()
func _mesh(id: String, lod: int) -> Mesh:
	var d := GLTFDocument.new(); var st := GLTFState.new(); if d.append_from_file("res://furniture/%s.glb" % id, st) != OK: push_error(id); return null
	var r := d.generate_scene(st); var got: Mesh = null
	for n in r.get_children(): if String(n.name).ends_with("_LOD%d" % lod): got = n.mesh
	r.free(); return _fit(got)
func _fit(src: Mesh) -> Mesh:
	var m := ArrayMesh.new()
	for i in src.get_surface_count(): var arr := src.surface_get_arrays(i); m.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arr, [], {}, StreetThin.fit(arr))
	return m
func _kind(k: String) -> ShaderMaterial:
	if mat.has(k): return mat[k]
	var m := ShaderMaterial.new(); m.shader = load("res://streets/furniture.gdshader"); m.set_shader_parameter("signs_tex", ImageTexture.create_from_image(_sign())); mat[k] = m; return m
func _sign() -> Image:      # stands for the sign atlas: white plate, dark strokes
	var im := Image.create(512, 512, false, Image.FORMAT_RGB8); im.fill(Color(.9, .9, .9))
	for y in 512: for x in 512: if (x / 4) % 3 == 0 and (y / 16) % 2 == 0: im.set_pixel(x, y, Color(.05, .05, .05))
	im.generate_mipmaps(); return im
## Every piece is a node of its own distance level: the bench chooses once per piece by its first distance, so that no run differs by a level change.
func _line(id: String, k: String, x: float, first: float, step: float, count: int, yaw := 0., y := 0.) -> void:
	var far := []; for i in count: far.append(Vector3(x, y, -first - step * i))
	for l in 3:
		var at := far.filter(func(p: Vector3) -> bool: var d := -p.z; return (0 if d < 45. else 1 if d < 100. else 2) == l); if at.is_empty(): continue
		var mm := MultiMesh.new(); mm.transform_format = MultiMesh.TRANSFORM_3D; mm.use_custom_data = true; mm.mesh = _mesh(id, l); mm.instance_count = at.size()
		for i in at.size(): mm.set_instance_transform(i, Transform3D(Basis(Vector3.UP, yaw), at[i])); mm.set_instance_custom_data(i, Color(.5, fmod(i * .37, 1.), 0, .2))
		var n := MultiMeshInstance3D.new(); n.multimesh = mm; n.material_override = _kind(k); n.set_meta("kind", k); root.add_child(n)
func _wire(x: float, z0: float, z1: float, y: float, r: float) -> void:
	var st := SurfaceTool.new(); st.begin(Mesh.PRIMITIVE_TRIANGLES); var P := []
	for i in 13: var t := i / 12.; P.append(Vector3(x, y - 3.2 * t * (1. - t), lerpf(z0, z1, t)))
	for i in 12: for j in 5:
		var q := func(p: Vector3, k: int) -> void: var n := Vector3(cos(k * TAU / 5), sin(k * TAU / 5), 0); st.set_normal(n); st.set_color(Color(.05, .05, .05, 2. / 255.)); st.set_uv2(Vector2(5, 0)); st.set_uv(Vector2.ZERO); st.add_vertex(p + n * r)
		for v: Array in [[i, j], [i, j + 1], [i + 1, j + 1], [i, j], [i + 1, j + 1], [i + 1, j]]: q.call(P[v[0]], v[1])
	var n := MeshInstance3D.new(); st.index(); n.mesh = _fit(st.commit()); n.material_override = _kind("wire"); n.set_meta("kind", "wire"); root.add_child(n)
func _paint(rects: Array) -> void:      # [x, z, half width, half length]
	var st := SurfaceTool.new(); st.begin(Mesh.PRIMITIVE_TRIANGLES);
	for r: Array in rects:
		for v: Vector2 in [Vector2(-1, -1), Vector2(1, -1), Vector2(1, 1), Vector2(-1, -1), Vector2(1, 1), Vector2(-1, 1)]: st.set_normal(Vector3.UP); st.set_uv(Vector2(v.x * r[2], 0)); st.set_uv2(Vector2(0, -v.y * r[3])); st.add_vertex(Vector3(r[0] + v.x * r[2], .012, -r[1] + v.y * r[3]))
	var n := MeshInstance3D.new(); n.mesh = st.commit(); n.set_meta("kind", "paint"); var m := ShaderMaterial.new(); m.shader = load("res://bench_paint.gdshader"); mat.paint = m; n.material_override = m; root.add_child(n)
func _build() -> void:
	var w := WorldEnvironment.new(); var e := Environment.new(); var sk := Sky.new(); var ps := ProceduralSkyMaterial.new(); ps.sky_top_color = Color(.25, .42, .70); ps.sky_horizon_color = Color(.68, .76, .84); ps.ground_horizon_color = Color(.68, .76, .84); sk.sky_material = ps
	e.background_mode = Environment.BG_SKY; e.sky = sk; e.ambient_light_source = Environment.AMBIENT_SOURCE_SKY; e.tonemap_mode = Environment.TONE_MAPPER_AGX; e.fog_enabled = true; e.fog_light_color = Color(.68, .76, .84); e.fog_density = .0009; w.environment = e; root.add_child(w)
	var s := DirectionalLight3D.new(); s.rotation_degrees = Vector3(-32, 140, 0); s.light_energy = 2.2; root.add_child(s)
	cam = Camera3D.new(); cam.keep_aspect = Camera3D.KEEP_WIDTH; cam.fov = 18.9; cam.near = .1; cam.far = 4000.; root.add_child(cam)
	for g: Array in [[Color(.085, .085, .09), 12., 0.], [Color(.10, .14, .05), 400., -.02]]:
		var p := MeshInstance3D.new(); var q := PlaneMesh.new(); q.size = Vector2(g[1], 1600); p.mesh = q; p.position = Vector3(0, g[2], -700); var m := StandardMaterial3D.new(); m.albedo_color = g[0]; m.roughness = .9; p.material_override = m; p.set_meta("kind", ""); root.add_child(p)
	_line("wbeam", "rail", -7.0, 6., 3.81, 80, -PI / 2.); _line("guard_pipe", "rail", 7.2, 6., 2., 130, PI / 2.)
	_line("lamp_highway", "post", -8., 38., 42., 14, -PI / 2.); _line("lamp_causeway", "post", 8.2, 30., 42., 14, PI / 2.)
	for i in 6: _line(["sign_us_speed_35", "sign_us_merge", "sign_us_no_parking"][i % 3], "sign", 7.8 if i % 2 else -7.6, 45. + 33. * i, 1., 1, PI)
	_line("signal_mast", "mast", 7.6, 95., 90., 3, PI); _line("gantry", "mast", -9., 230., 1., 1)
	_line("line_pole_wood", "post", 11., 20., 45., 9, PI); for i in 8: for o: Vector2 in [Vector2(-1.1, 11.3), Vector2(.6, 11.3), Vector2(1.1, 11.3), Vector2(0, 7.5)]: _wire(11. + o.x, -20. - 45. * i, -65. - 45. * i, o.y, .011)
	_line("fence_picket", "fence", -10.5, 14., 2.4, 60, PI / 2.)
	var R := []; for i in 60: R.append([1.8, 10. + 12. * i, .06, 1.5]); R.append([-1.8, 10. + 12. * i, .06, 1.5])
	for i in 40: R.append([5.4, 10. + 20. * i, .06, 10.]); R.append([-5.4, 10. + 20. * i, .06, 10.])
	for z: float in [62., 128., 190.]:
		R.append([2.7, z - 5., 2.6, .3]); for i in 9: R.append([-4.8 + 1.2 * i, z, .3, 1.5])
	_paint(R)
	if ResourceLoader.exists("res://nature_assets/species.json") or FileAccess.file_exists("res://nature_assets/species.json"):
		for i in 7: _plant("liveoak", "leaf", i % 2, Vector3(-15. - 2. * (i % 2), 0, -48. - 19. * i)); _plant("palm_coconut" if i % 2 else "palm_royal", "frond", i % 2, Vector3(14., 0, -34. - 16. * i))
func _plant(sp: String, k: String, v: int, at: Vector3) -> void:
	var r: Array = Nature.ranges(sp); var d := -at.z; var n := MeshInstance3D.new(); n.mesh = Nature.mesh(sp, v, 0 if d < r[0] else 1 if d < r[1] else 2, 0, false, false); n.position = at; n.rotation.y = d; n.set_meta("kind", k); root.add_child(n)
	for s in n.mesh.get_surface_count(): mat["%s_%d_%d_%d" % [sp, v, n.mesh.get_rid().get_id(), s]] = n.mesh.surface_get_material(s)
func _go() -> void:
	Nature.globals(); _build(); var frames := int(a.frames); var W := root.size
	for run: String in String(a.runs).split(";", false):
		if FileAccess.file_exists(String(a.out).path_join(run.get_slice(":", 0) + "/done")): continue      # a run stopped by the time limit goes on here
		var o := {}; for kv in run.get_slice(":", 1).split(",", false): o[kv.get_slice("=", 0)] = kv.get_slice("=", 1)
		var up: String = o.get("up", "fsr2"); var truth: bool = o.has("ss") or o.has("mask"); if truth: up = "none"
		root.scaling_3d_mode = Viewport.SCALING_3D_MODE_FSR2 if up == "fsr2" else Viewport.SCALING_3D_MODE_BILINEAR; root.scaling_3d_scale = 2. if truth else float(o.get("scale", ".67")); root.use_taa = up == "taa"
		root.msaa_3d = Viewport.MSAA_4X if truth else {"2": Viewport.MSAA_2X, "4": Viewport.MSAA_4X}.get(o.get("msaa", "0"), Viewport.MSAA_DISABLED); root.texture_mipmap_bias = float(o.get("bias", "0"))
		for k: String in mat: mat[k].set_shader_parameter("thin_px", 0. if truth else float(o.get("thin", "0"))); mat[k].set_shader_parameter("thin_most", float(o.get("most", "2.5"))); mat[k].set_shader_parameter("crisp", float(o.get("crisp", "-1"))); mat[k].set_shader_parameter("blade_px", 0. if truth else float(o.get("blade", ".75")))
		for n in root.get_children():
			if not n is GeometryInstance3D: continue
			var k: String = n.get_meta("kind"); if not n.has_meta("own"): n.set_meta("own", n.material_override)
			if o.has("mask"): var f := StandardMaterial3D.new(); f.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED; f.cull_mode = BaseMaterial3D.CULL_DISABLED; f.albedo_color = KINDS.get(k, Color.BLACK); f.disable_fog = true; n.material_override = f
			else: n.material_override = n.get_meta("own")
		var warm := 2 if truth else 24; var dir := String(a.out).path_join(run.get_slice(":", 0)); DirAccess.make_dir_recursive_absolute(dir); var t0 := Time.get_ticks_msec()
		for i in range(-warm, frames):
			var z := 0. if o.has("still") else float(a.speed) / 30. * i; cam.position = Vector3(.4, 2.1, -z); cam.rotation = Vector3(deg_to_rad(1.2), 0., 0)
			await process_frame; await RenderingServer.frame_post_draw
			if i >= 0: root.get_texture().get_image().save_png(dir.path_join("%03d.png" % i))
		FileAccess.open(dir.path_join("done"), FileAccess.WRITE).store_string(run)
		print("P992 edges ", run, " ", root.size, " ", (Time.get_ticks_msec() - t0) / 1000, " s")
	quit()
