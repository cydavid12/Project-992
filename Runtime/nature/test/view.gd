extends Node3D
## Renders shots described in a JSON file: -- shots.json out_dir. No GPU here: times mean nothing for the Mac; triangle and draw counts are real.
var J: Dictionary
var field: NatureField
var land: NatureTerrain
var world
func _ready():
	var a := OS.get_cmdline_user_args(); J = JSON.parse_string(FileAccess.get_file_as_string(a[0])); Nature.globals(); get_window().size = Vector2i(J.size[0], J.size[1])
	var plain := not FileAccess.file_exists("res://nature_assets/sky/sky.json"); var sk = {"kloofendal_48d_partly_cloudy_puresky": {"sun": [.55, .62, .56]}} if plain else JSON.parse_string(FileAccess.get_file_as_string("res://nature_assets/sky/sky.json")); var name: String = J.get("sky", "kloofendal_48d_partly_cloudy_puresky"); var im := Image.create(2, 2, false, Image.FORMAT_RGB8) if plain else Image.load_from_file(ProjectSettings.globalize_path("res://nature_assets/sky/%s.hdr" % name))
	var env := Environment.new(); var sky := Sky.new(); var pm := PanoramaSkyMaterial.new(); pm.panorama = ImageTexture.create_from_image(im); sky.sky_material = pm
	if plain: var ps := ProceduralSkyMaterial.new(); ps.sky_top_color = Color(.16, .32, .62); ps.sky_horizon_color = Color(.62, .72, .82); ps.ground_horizon_color = Color(.5, .5, .46); ps.ground_bottom_color = Color(.22, .22, .2); ps.energy_multiplier = 2.4; sky.sky_material = ps          # no downloaded sky on this machine
	sky.radiance_size = Sky.RADIANCE_SIZE_128; env.background_mode = Environment.BG_SKY; env.sky = sky; env.background_energy_multiplier = J.get("sky_e", .38)
	env.sky_rotation = Vector3(0, deg_to_rad(J.get("sky_rot", 0.)), 0); env.ambient_light_source = Environment.AMBIENT_SOURCE_SKY; env.tonemap_mode = Environment.TONE_MAPPER_AGX; env.tonemap_exposure = J.get("exposure", 1.); env.ssao_enabled = true; env.ssao_radius = .8; env.ssao_intensity = 1.6
	if J.has("fog"): env.fog_enabled = true; env.fog_density = J.fog; env.fog_aerial_perspective = .7; env.fog_sky_affect = 0.
	var we := WorldEnvironment.new(); we.environment = env; add_child(we)
	var s := DirectionalLight3D.new(); var d := Vector3(sk[name].sun[0], sk[name].sun[1], sk[name].sun[2]).rotated(Vector3.UP, env.sky_rotation.y); add_child(s); s.look_at_from_position(d * 10, Vector3.ZERO, Vector3.UP if abs(d.y) < .99 else Vector3.RIGHT); s.light_energy = J.get("sun_e", 2.4); s.light_color = Color(1., .95, .87); s.light_angular_distance = .5; s.shadow_enabled = J.get("sun_e", 2.4) > 0; s.directional_shadow_max_distance = J.get("shadow", 90.); s.shadow_blur = 1.
	var w = J.get("wind", [1, .4, 4.]); for g in [["p992_wind", Vector2(w[0], w[1]).normalized() * w[2]], ["p992_snow", J.get("snow", 0.)], ["p992_wetness", J.get("wet", 0.)]]: RenderingServer.global_shader_parameter_set(g[0], g[1])
	place(J.get("groups", []))
	if J.has("terrain"): land = NatureTerrain.new(); add_child(land); land.setup(J.terrain)
	if J.has("nature"): world = load("res://nature/nature_world.gd").new(); add_child(world); world.setup(J.nature)
	if J.has("ground"): ground(J.ground)
	elif land: pass
	else:
		var p := MeshInstance3D.new(); var q := PlaneMesh.new(); q.size = Vector2(3000, 3000); var m := StandardMaterial3D.new(); m.albedo_color = Color(.30, .31, .26); m.roughness = 1.; q.material = m; p.mesh = q; add_child(p)
	for b in J.get("scenes", []): var n: Node3D = load(b[0]).instantiate(); add_child(n); n.transform = xf(b[1])
	get_viewport().use_taa = J.get("taa", true); get_viewport().msaa_3d = {2: Viewport.MSAA_2X, 4: Viewport.MSAA_4X}.get(int(J.get("msaa", 0)), Viewport.MSAA_DISABLED); if J.get("fsr2", false): get_viewport().use_taa = false; get_viewport().scaling_3d_mode = Viewport.SCALING_3D_MODE_FSR2
	print("built ", Time.get_ticks_msec())
	var cam := Camera3D.new(); add_child(cam); cam.current = true; cam.far = J.get("far", 6000.)
	for sh in J.shots:
		cam.fov = sh.get("fov", 45.); cam.look_at_from_position(v3(sh.eye), v3(sh.at)); RenderingServer.global_shader_parameter_set("p992_time", sh.get("t", 10.)); field.follow(cam, Vector3.ZERO, true); if land: land.follow(cam.global_position, Vector3.ZERO, true)
		if world: world.follow(cam, Vector3.ZERO, true)
		get_tree().call_group("nature_follow", "follow", cam.global_position)
		for i in J.get("frames", 9): await RenderingServer.frame_post_draw
		var o: String = a[1] + "/" + sh.name + ".png"; get_viewport().get_texture().get_image().save_png(o); var R := RenderingServer
		print("%s  triangles %.2f M, draws %d, objects %d (all passes)" % [sh.name, R.get_rendering_info(R.RENDERING_INFO_TOTAL_PRIMITIVES_IN_FRAME) / 1e6, R.get_rendering_info(R.RENDERING_INFO_TOTAL_DRAW_CALLS_IN_FRAME), R.get_rendering_info(R.RENDERING_INFO_TOTAL_OBJECTS_IN_FRAME)])
	print("seconds ", Time.get_ticks_msec() / 1000.); get_tree().quit()
func v3(a) -> Vector3: return Vector3(a[0], a[1], a[2])
func xf(a) -> Transform3D: return Transform3D(Basis(Vector3.UP, a[3] if a.size() > 3 else 0.).scaled(Vector3.ONE * (a[4] if a.size() > 4 else 1.)), v3(a))
func place(all: Array):      # items: [x, y, z, yaw, scale, variant, hue, dry]
	var d := {}
	for g in all: for i in g.items: d.get_or_add("%s|%d" % [g.sp, int(i[5])], []).append_array([i[0], i[1], i[2], i[3] if i.size() > 3 else 0., i[4], i[6] if i.size() > 6 else .5, i[7] if i.size() > 7 else 0.])
	field = NatureField.new(); add_child(field); field.add_tile("t", [0., 0., 0.], d)

func ground(g: Dictionary):     # {size, mask: png, wild, base, worn, soil, wear, litter}, corner at (0, 0, 0)
	var im := Image.load_from_file(g.mask); var mt := ImageTexture.create_from_image(im); var n := 129; var h := Image.create(n, n, false, Image.FORMAT_RF); var ht := ImageTexture.create_from_image(h); var z: float = g.size
	var p := MeshInstance3D.new(); var q := PlaneMesh.new(); q.size = Vector2(z, z); q.center_offset = Vector3(z / 2, 0, z / 2); p.mesh = q; add_child(p)
	p.material_override = NatureCover.ground(g.get("base", "lawn"), g.get("worn", "lawn_dry"), g.get("soil", "soil"), g.get("wear", 1.), g.get("litter", .25), mt, Vector4(0, 0, z, z))
	var c := NatureCover.new(); add_child(c); c.add_to_group("nature_follow"); c.add_tile("t", 0., 0., 0., z, mt, ht, z / (n - 1), g.get("wild", "g_dune"), g.get("wear", 1.))
	for b in J.get("boxes", []):
		var m := MeshInstance3D.new(); var bx := BoxMesh.new(); bx.size = v3(b.s); m.mesh = bx; m.position = v3(b.p); var mt2 := StandardMaterial3D.new(); mt2.albedo_color = Color(b.c); mt2.roughness = .9; if b.has("t"): mt2.albedo_texture = ImageTexture.create_from_image(Image.load_from_file(b.t)); mt2.uv1_triplanar = true; mt2.uv1_world_triplanar = true; mt2.uv1_scale = Vector3.ONE * b.get("ts", .4)
		m.material_override = mt2; add_child(m)
