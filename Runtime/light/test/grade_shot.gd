extends SceneTree
## A drive in simple shapes, so that exposure and grade can be judged without the city: open causeway (z 60 .. -150), a street between towers under
## crowns (-150 .. -400), open again. Shapes are plain on purpose; judge light and tone only.
## Every view is drawn twice: _old without grade and meter, then _new. args: out=dir size=WxH q=test only=name,name   drive=1: rides through at 15 m/s and prints exposure every half second
var a := {"out": "/tmp/grade", "size": "1280x720", "q": "test", "only": "", "drive": "0"}
const SHOTS := [["noon_open", "2026-06-21", 13.0, "clear", 0], ["noon_shade", "2026-06-21", 13.0, "clear", -200], ["morning_open", "2026-12-25", 10.0, "broken", 0], ["morning_shade", "2026-12-25", 10.0, "clear", -200],
	["late_open", "2026-12-25", 16.9, "clear", 0], ["late_shade", "2026-12-25", 16.9, "clear", -200], ["dusk_open", "2026-12-25", 17.75, "clear", 0], ["dusk_shade", "2026-12-25", 17.75, "clear", -200],
	["rain_open", "2026-12-25", 13.0, "storm", 0], ["rain_shade", "2026-12-25", 13.0, "storm", -200], ["haze_open", "2026-12-25", 12.0, "haze", 0], ["night_open", "2026-12-25", 21.0, "clear", 0]]
var rig: P992Light; var cam: Camera3D; var car: Node3D; var probes: P992StreetProbes
func _init():
	for s in OS.get_cmdline_user_args(): var k := s.split("=", true, 1); a[k[0]] = k[1]
	DirAccess.make_dir_recursive_absolute(a.out)
	var sz: PackedStringArray = a.size.split("x")
	await process_frame
	cam = Camera3D.new(); cam.fov = 54; cam.keep_aspect = Camera3D.KEEP_WIDTH; cam.near = 0.15; cam.far = 20000; root.add_child(cam); cam.make_current()
	rig = P992Light.new(); rig.quality = a.q; rig.manual = true; rig.use_meter = true; root.add_child(rig)
	RenderingServer.directional_shadow_atlas_set_size(2048, true); _street(); _porsche(); print("built ", Time.get_ticks_msec(), " ms")
	probes = P992StreetProbes.new(); probes.ahead = 1; probes.behind = 0; root.add_child(probes)
	if a.drive == "1": await _drive(); quit(); return
	for s in SHOTS:
		if a.only != "" and not s[0] in a.only.split(","): continue
		var d: PackedStringArray = s[1].split("-")
		root.size = Vector2i(160, 90)
		rig.set_time({"year": int(d[0]), "month": int(d[1]), "day": int(d[2])}, s[2])
		rig.set_weather(s[3], 0.0); rig.snap(); _at(s[4]); probes.cut()
		var way := PackedVector3Array()
		for i in 40: way.append(car.position + Vector3(0, 0, -8.0 * i))
		for i in 26: rig.step(0.05); probes.update(car.position, way, 0.12); await process_frame
		root.size = Vector2i(int(sz[0]), int(sz[1]))
		for tag in ["old", "new"]:
			rig.use_meter = tag == "new"; rig.grade_on = tag == "new"
			for i in (12 if tag == "new" else 3): rig.step(0.8 if i < 9 and tag == "new" else 0.0); await process_frame   # the eye comes to rest at the real size
			await RenderingServer.frame_post_draw
			var img := root.get_texture().get_image(); img.save_png("%s/%s_%s.png" % [a.out, s[0], tag])
			var q := _tones(img)
			print("%-14s %s sun %5.1f  ev %5.2f eye %+.2f (met %.3f)  contrast %.2f  tones: dark %.2f middle %.2f bright %.2f   %d s" % [s[0], tag, rad_to_deg(rig.state.sun_alt), rig.ev, rig.eye, pow(2.0, rig.air.met.x), rig.env.tonemap_agx_contrast, q[0], q[1], q[2], Time.get_ticks_msec() / 1000])
	quit()

func _drive() -> void:
	root.size = Vector2i(160, 90); rig.set_time({"year": 2026, "month": 12, "day": 25}, 10.0); rig.set_weather("clear", 0.0)
	var z := -40.0; var worst := 0.0; var last := INF; var back := 0; var dir := 0.0; var n := 0
	_at(z)
	for i in 30: rig.step(1.0 / 30.0); await process_frame
	while z > -470.0:
		z -= 0.5; _at(z); rig.step(1.0 / 30.0); await process_frame; n += 1
		if last != INF:
			worst = maxf(worst, absf(rig.ev - last))
			if absf(rig.ev - last) > 0.002 and signf(rig.ev - last) != dir: dir = signf(rig.ev - last); back += 1
		last = rig.ev
		if n % 45 == 0: print("z %5.0f  eye %+.2f (wants %+.2f)  ev %.2f" % [z, rig.eye, rig.eye_target, rig.ev])
	print("largest step in one picture %.3f stops, turns round %d times in %.0f s" % [worst, back, n / 30.0])

func _tones(img: Image) -> Array:
	var i := img.duplicate() as Image; i.convert(Image.FORMAT_RGB8); i.resize(320, 180, Image.INTERPOLATE_TRILINEAR); var v := []
	for y in 180: for x in 320: var c := i.get_pixel(x, y); v.append(0.2126 * c.r + 0.7152 * c.g + 0.0722 * c.b)
	v.sort(); return [v[int(v.size() * 0.05)], v[v.size() / 2], v[int(v.size() * 0.95)]]

func _at(z: float) -> void:
	car.position = Vector3(1.8, 0, z); cam.position = car.position + Vector3(0, 2.0, 6.6); cam.look_at(car.position + Vector3(0, 0.95, -3.0))

func _mat(alb: Color, rough := 0.9, metal := 0.0) -> StandardMaterial3D:
	var s := StandardMaterial3D.new(); s.albedo_color = alb.linear_to_srgb(); s.roughness = rough; s.metallic = metal; return s
func _speckle(s: StandardMaterial3D, amount: float, scale: float) -> StandardMaterial3D:   # patches and grain, so that a flat colour does not read as fog
	var f := FastNoiseLite.new(); f.frequency = 0.02; f.fractal_octaves = 6; f.seed = 5
	var t := NoiseTexture2D.new(); t.noise = f; t.seamless = true; t.width = 512; t.height = 512; t.generate_mipmaps = true; var g := Gradient.new(); g.set_color(0, Color.WHITE * (1.0 - amount)); g.set_color(1, Color.WHITE); g.colors[0].a = 1.0; t.color_ramp = g
	s.albedo_texture = t; s.uv1_triplanar = true; s.uv1_world_triplanar = true; s.uv1_scale = Vector3.ONE * scale; return s
func _box(at: Vector3, sz: Vector3, m: Material, up: Node = null) -> void:
	var n := MeshInstance3D.new(); var b := BoxMesh.new(); b.size = sz; n.mesh = b; n.position = at; n.material_override = m; (up if up else root).add_child(n)

func _porsche() -> void:
	car = Node3D.new(); root.add_child(car)
	var paint := _mat(Color(0.55, 0.57, 0.60), 0.28, 0.6); paint.clearcoat_enabled = true; var black := _mat(Color(0.025, 0.025, 0.027), 0.5); var glass := _mat(Color(0.01, 0.012, 0.015), 0.06)
	_box(Vector3(0, 0.62, -0.1), Vector3(1.88, 0.5, 4.3), paint, car); _box(Vector3(0, 1.05, -0.5), Vector3(1.35, 0.42, 1.9), glass, car); _box(Vector3(0, 0.36, 2.0), Vector3(1.8, 0.34, 0.3), black, car); _box(Vector3(0, 1.28, 1.75), Vector3(1.85, 0.04, 0.35), black, car)
	for x in [-0.82, 0.82]: for z in [-1.4, 1.3]: _box(Vector3(x, 0.34, z), Vector3(0.3, 0.68, 0.68), black, car)
	for c in car.get_children(): c.layers = 2

func _street() -> void:
	var road := _speckle(_mat(Color(0.17, 0.165, 0.155), 0.9), 0.45, 0.12); var grass := _speckle(_mat(Color(0.07, 0.10, 0.03)), 0.6, 0.2); var pave := _speckle(_mat(Color(0.36, 0.34, 0.31)), 0.35, 0.3); var white := _mat(Color(0.7, 0.7, 0.68), 0.7); var yellow := _mat(Color(0.6, 0.36, 0.05), 0.7)
	_box(Vector3(0, -0.5, -300), Vector3(18, 1, 900), road); _box(Vector3(0, -0.62, -300), Vector3(70, 1, 900), grass)
	_box(Vector3(0, -1.6, -2000), Vector3(9000, 1, 9000), _mat(Color(0.02, 0.05, 0.06), 0.12))
	for i in 90:
		for x in [-4.6, 4.6]: _box(Vector3(x, 0.005, 140 - i * 10), Vector3(0.12, 0.02, 3), white)
	for x in [-0.15, 0.15]: _box(Vector3(x, 0.005, -300), Vector3(0.12, 0.02, 900), yellow)
	for sd in [-1, 1]:
		_box(Vector3(sd * 9.4, 0.4, 0), Vector3(0.4, 0.85, 300), _speckle(_mat(Color(0.42, 0.40, 0.37)), 0.4, 0.3))
		_box(Vector3(sd * 12.0, 0.0, -300), Vector3(6, 0.3, 300), pave)
	var fronts := [Color(0.62, 0.58, 0.50), Color(0.35, 0.36, 0.38), Color(0.66, 0.64, 0.60), Color(0.55, 0.36, 0.28), Color(0.5, 0.56, 0.5)]
	var glass := _mat(Color(0.015, 0.02, 0.025), 0.08); var rnd := RandomNumberGenerator.new(); rnd.seed = 4
	for i in 7:
		for sd in [-1, 1]:
			var h := rnd.randf_range(25, 80); var w := 32.0; var z := -165.0 - i * 36.0; var x: float = sd * 27.0
			var wall := _speckle(_mat(fronts[(i * 2 + sd + 5) % 5]), 0.3, 0.1)
			_box(Vector3(x, h * 0.5, z), Vector3(23, h, w), glass)
			for f in int(h / 3.4): _box(Vector3(x, f * 3.4 + 0.7, z), Vector3(24, 1.5, w + 0.6), wall)
			for f in 9: _box(Vector3(x, h * 0.5, z - w * 0.5 + f * 4.0), Vector3(24.1, h, 0.9), wall)
	for i in 14:   # a far skyline for the haze
		_box(Vector3(rnd.randf_range(-1800, 1800), 60, -rnd.randf_range(2500, 7000)), Vector3(60, rnd.randf_range(80, 420), 60), _mat(Color(0.4, 0.4, 0.4)))
	var leaf := _mat(Color(0.045, 0.085, 0.02), 0.6); leaf.cull_mode = BaseMaterial3D.CULL_DISABLED; leaf.backlight_enabled = true; leaf.backlight = Color(0.12, 0.2, 0.03)
	var q := QuadMesh.new(); q.size = Vector2(0.62, 0.45); q.material = leaf; var bark := _mat(Color(0.13, 0.10, 0.08))
	for i in 26:
		var sd: int = -1 if i % 2 else 1; var open := i > 19; var at := Vector3(sd * (13.0 if open else 9.8), 0, -160.0 - (i / 2) * 22.0 if not open else 40.0 - (i - 20) * 26.0); var r := 3.6 if open else 6.5
		_box(at + Vector3.UP * 3, Vector3(0.6, 6, 0.6), bark)
		var mm := MultiMesh.new(); mm.transform_format = MultiMesh.TRANSFORM_3D; mm.mesh = q; mm.instance_count = 1500 if not open else 700
		for k in mm.instance_count:
			var v := Vector3(rnd.randfn(), rnd.randfn(), rnd.randfn()).normalized() * r * pow(rnd.randf(), 0.45); v.y *= 0.5
			mm.set_instance_transform(k, Transform3D(Basis.from_euler(Vector3(rnd.randf() * TAU, rnd.randf() * TAU, 0)), v))
		var n := MultiMeshInstance3D.new(); n.multimesh = mm; n.position = at + Vector3.UP * (6.0 + r * 0.45); root.add_child(n)
