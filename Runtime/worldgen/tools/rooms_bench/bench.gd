extends SceneTree
## Walls with windows as wg_buildings.py lays them out, without a built city, to look at the rooms behind the glass (roomfn.inc, pane, facade).
##   python3 Runtime/worldgen/tools/rooms_bench/grade.py --noise <noise_a.png>          the noise texture of the city
##   Tools/draw --path Runtime/worldgen/tools/rooms_bench -s bench.gd -- <shader folder> <noise_a.png> <out folder> view,view,... [wide] [time]
##   python3 Runtime/worldgen/tools/rooms_bench/grade.py <out folder>                    .exr (nits / 154, exposure value 7) -> .jpg with the night balance of 3900 K
## Light: night at exposure value 3.7. Views: <wall>_<night|dusk|day>, wall = office, condo, flats (real panes, near level), towers (far level only), same0 and same1 (the same two walls as near panes and as the far wall: the same rooms have light)
const G := ["p992_wetness", "p992_night", "p992_lit_home", "p992_lit_office", "p992_lit_shop", "p992_time", "p992_once"]
#                  storey, ground, bay, w, h, sill, kind, wall colour, frame, reveal
const STYLE := {"office": [3.7, 6.0, 1.6, 1.5, 2.75, 0.45, 5.0, Color(0.30, 0.33, 0.35), Color(0.10, 0.11, 0.12), 0.04], "condo": [3.0, 5.0, 3.9, 3.2, 2.35, 0.05, 1.0, Color(0.72, 0.70, 0.66), Color(0.16, 0.16, 0.17), 0.12],
	"flats": [2.9, 3.0, 3.3, 1.7, 1.3, 0.9, 1.0, Color(0.70, 0.52, 0.42), Color(0.75, 0.74, 0.70), 0.17]}
var dir := ""; var noise: Texture2D; var world: Node3D; var pane: ShaderMaterial; var far_m: ShaderMaterial
func _init() -> void: _run.call_deferred()
func _shader(n: String) -> Shader:
	var s := FileAccess.get_file_as_string(dir.path_join(n + ".gdshader"))
	for i in ["common", "wallfn", "roomfn", "bounce"]: s = s.replace("#include " + i, FileAccess.get_file_as_string(dir.path_join(i + ".inc")))
	var sh := Shader.new(); sh.code = s; return sh
func _flat(c: Color) -> Texture2D: var i := Image.create(8, 8, true, Image.FORMAT_RGBA8); i.fill(c); return ImageTexture.create_from_image(i)
func _run() -> void:
	var a := OS.get_cmdline_user_args(); dir = a[0]; var im := Image.load_from_file(a[1]); im.generate_mipmaps(); noise = ImageTexture.create_from_image(im)
	for g: String in G: RenderingServer.global_shader_parameter_add(g, RenderingServer.GLOBAL_VAR_TYPE_FLOAT, 0.0)
	RenderingServer.global_shader_parameter_add("p992_wind", RenderingServer.GLOBAL_VAR_TYPE_VEC2, Vector2.ZERO); RenderingServer.global_shader_parameter_add("p992_origin", RenderingServer.GLOBAL_VAR_TYPE_VEC3, Vector3.ZERO)
	RenderingServer.global_shader_parameter_set("p992_once", 1.0); RenderingServer.global_shader_parameter_set("p992_time", float(a[5]) if a.size() > 5 else 40.0)
	pane = ShaderMaterial.new(); pane.shader = _shader("pane"); far_m = ShaderMaterial.new(); far_m.shader = _shader("facade")
	for m: ShaderMaterial in [pane, far_m]:
		m.set_shader_parameter("noise_t", noise); m.set_shader_parameter("wave_t", _flat(Color(0.5, 0.5, 0.5))); m.set_shader_parameter("shop_nits", 3.0); m.set_shader_parameter("shops_t", _flat(Color(0.5, 0.45, 0.4)))
		m.set_shader_parameter("a_t", _flat(Color(0.665, 0.665, 0.665, 0.7))); m.set_shader_parameter("g_t", _flat(Color(0.665, 0.665, 0.665))); m.set_shader_parameter("n_t", _flat(Color(0.5, 0.5, 1.0)))
	var wide := int(a[4]) if a.size() > 4 else 1600
	root.size = Vector2i(wide, wide * 9 / 16); root.use_hdr_2d = true; root.msaa_3d = Viewport.MSAA_4X
	for v: String in a[3].split(","):
		var night := 1.0 if v.ends_with("night") else 0.45 if v.ends_with("dusk") else 0.0; var what := v.get_slice("_", 0)
		_set_light(night)
		var cam := Camera3D.new(); world.add_child(cam); cam.fov = 40.0; cam.keep_aspect = Camera3D.KEEP_WIDTH; cam.current = true; cam.far = 3000.0
		match what:
			"towers":
				var x := -150.0
				for k in 7:
					var st: String = ["office", "condo", "office", "flats", "condo", "office", "condo"][k]; var z := -130.0 - 60.0 * float(k * 5 % 7)
					wall(st, 24.0 + 7.0 * float(k * 3 % 5), 10 if st == "flats" else 26 + k * 3, Vector3(x, 0, z), 11 + k * 13, false); x += 48.0
				cam.fov = 54.0; cam.look_at_from_position(Vector3(0, 1.6, 0), Vector3(0, 42, -200))
			"same0", "same1":
				for s in 2: wall("office" if s == 0 else "condo", 17.0, 8, Vector3(-18.0 + 19.0 * s, 0, 0), 23, what == "same0")
				cam.look_at_from_position(Vector3(0, 14, 60), Vector3(0, 16, 0))
			_:
				wall(what, 40.0, 6, Vector3(-20, 0, 0), 23, true)
				var y: float = STYLE[what][1] + STYLE[what][0] * 1.0
				if v.contains("close"): cam.look_at_from_position(Vector3(-4.0, y - 1.2, 9.0), Vector3(1.0, y + 1.6, 0))
				else: cam.look_at_from_position(Vector3(-9, 1.5, 21), Vector3(2.0, y + 2.6, 0))
		for i in 3: await RenderingServer.frame_post_draw
		var g := root.get_texture().get_image(); g.convert(Image.FORMAT_RGBAF); g.save_exr(a[2].path_join(v + ".exr")); print(v, " ", g.get_size())
	quit()
func _set_light(night: float) -> void:
	if world: world.free()
	world = Node3D.new(); root.add_child(world); var env := Environment.new(); var we := WorldEnvironment.new(); we.environment = env; world.add_child(we)
	env.background_mode = Environment.BG_SKY; env.sky = Sky.new(); var sk := ProceduralSkyMaterial.new(); env.sky.sky_material = sk
	var k := lerpf(1.0, 0.05, night) if night < 0.9 else 0.06
	sk.sky_top_color = Color(0.16, 0.32, 0.66); sk.sky_horizon_color = Color(0.62, 0.72, 0.84); sk.ground_bottom_color = Color(0.25, 0.24, 0.22); sk.ground_horizon_color = Color(0.45, 0.45, 0.44); sk.sun_angle_max = 0.0
	if night > 0.9: sk.sky_top_color = Color(0.40, 0.33, 0.28); sk.sky_horizon_color = Color(0.75, 0.55, 0.40)
	env.background_energy_multiplier = k; env.ambient_light_source = Environment.AMBIENT_SOURCE_SKY; env.tonemap_mode = Environment.TONE_MAPPER_LINEAR
	if night < 0.3:
		var sun := DirectionalLight3D.new(); world.add_child(sun); sun.rotation_degrees = Vector3(-46, 38, 0); sun.light_energy = 1.5; sun.light_color = Color(1, 0.95, 0.87); sun.shadow_enabled = true
	for m: ShaderMaterial in [pane, far_m]: m.set_shader_parameter("room_nits", 16.0 / 15.6 if night > 0.3 else 16.0 / 20000.0)
	for kv: Array in [["p992_night", night], ["p992_lit_home", 0.43 if night > 0.3 else 0.0], ["p992_lit_office", 0.35 if night > 0.3 else 0.25], ["p992_lit_shop", 1.0 if night > 0.3 else 0.4]]: RenderingServer.global_shader_parameter_set(kv[0], kv[1])
func _mat(c: Color, r := 0.7) -> StandardMaterial3D: var m := StandardMaterial3D.new(); m.albedo_color = c.linear_to_srgb(); m.roughness = r; return m
func _quad(st: SurfaceTool, r: Rect2, z: float, uv: Rect2, uv2: Vector2, col: Color, c0: Color) -> void:
	for i in [0, 3, 2, 0, 2, 1]:
		var f := Vector2(1.0 if i in [1, 2] else 0.0, 1.0 if i >= 2 else 0.0)
		st.set_normal(Vector3(0, 0, 1)); st.set_uv(uv.position + uv.size * f); st.set_uv2(uv2); st.set_color(col); st.set_custom(0, c0); st.add_vertex(Vector3(r.position.x + r.size.x * f.x, r.position.y + r.size.y * f.y, z))
func _add(st: SurfaceTool, m: Material, at: Vector3) -> void: var mi := MeshInstance3D.new(); mi.mesh = st.commit(); mi.material_override = m; mi.position = at; world.add_child(mi)
func _box(r: Rect2, z: float, d: float, m: Material, at: Vector3) -> void:
	var b := BoxMesh.new(); b.size = Vector3(r.size.x, r.size.y, d); var mi := MeshInstance3D.new(); mi.mesh = b; mi.material_override = m; mi.position = at + Vector3(r.get_center().x, r.get_center().y, z - d * 0.5); world.add_child(mi)
func wall(style: String, wide: float, floors: int, at: Vector3, house: int, near: bool) -> void:
	var q: Array = STYLE[style]; var glass := style == "office"; var n := int(round(wide / q[2])) if glass else int((wide - 0.5) / q[2]); var cw := wide / n if glass else (wide - 0.5) / n; var off := 0.0 if glass else 0.25
	var W: float = cw - 0.1 if glass else cw - 0.7 if style == "condo" else q[3]; var no := house % 20 * 100 + 37; var rk := RandomNumberGenerator.new(); rk.seed = house
	var st := SurfaceTool.new(); st.begin(Mesh.PRIMITIVE_TRIANGLES); st.set_custom_format(0, SurfaceTool.CUSTOM_RGBA_FLOAT)
	var body := _mat(q[7]); var frame := _mat(q[8], 0.4); var d: float = q[9]
	_box(Rect2(0, 0, wide, q[1]), -0.3, 0.4, body, at)
	for f in range(1, floors):
		var v0: float = q[1] + (f - 1) * q[0]; var a: float = v0 + q[5]
		if not near:
			_quad(st, Rect2(off, v0, wide - 2 * off, q[0]), 0.0, Rect2(0, f, n, 1), Vector2(W / cw, q[4] / q[0]), Color(q[7], 0.4), Color(q[5] / q[0], q[6], house + 0.37, cw + floorf(q[0] * 10.0) * 100.0)); continue
		_box(Rect2(0, v0, wide, q[5]), 0.0, 0.3, body, at); _box(Rect2(0, a + q[4], wide, q[0] - q[5] - q[4]), 0.0, 0.3, body, at)
		for i in n:
			var x0 := off + cw * i + (cw - W) * 0.5
			_quad(st, Rect2(x0, a, W, q[4]), -d + 0.012, Rect2(0.7, q[5], W, q[4]), Vector2(W + 1.4, q[0] - 0.3), Color(0.8, 0.78, 0.7, rk.randf()), Color(rk.randi() % 997, q[6] - (1.0 if glass else 0.0), 8.0 if glass else 4.2, 1 + no * 8192 + f % 64 * 128 + i % 128))
			_box(Rect2(x0 - (cw - W), a, cw - W, q[4]), 0.0, 0.3, body, at)
			for r: Rect2 in [Rect2(x0, a, 0.05, q[4]), Rect2(x0 + W - 0.05, a, 0.05, q[4]), Rect2(x0, a, W, 0.05), Rect2(x0, a + q[4] - 0.05, W, 0.05)] + ([] if glass else [Rect2(x0 + W * 0.5 - 0.03, a, 0.06, q[4])]): _box(r, -d + 0.045, 0.05, frame, at)
		_box(Rect2(wide - off - (cw - W) * 0.5, a, off + (cw - W) * 0.5, q[4]), 0.0, 0.3, body, at)
	_add(st, pane if near else far_m, at)
