extends SceneTree
## Sun shadows of the rig's settings against a computed truth (hard shadows of 64 points on the sun's disc, averaged). Prints the error per setting and writes pictures.
##   Tools/draw --path Runtime/light/test -s sun_shadow.gd -- /tmp/out [size=960x540] [truth=48] [frames=12] [only=now,old] [hours=6,20,50]
## hours are heights of the sun in degrees. The scene holds what the drive holds: car, posts, rail, palms, a leafy crown, a house and a tower that lie far outside the near shadow maps.
var cam: Camera3D; var sun: DirectionalLight3D; var out := "/tmp/shade"; var size := Vector2i(960, 540); var taps := 48; var frames := 12; var white: StandardMaterial3D; var only := []; var heights := [7.0, 22.0, 50.0]
const FAR := 220.0
## name: [angle, blur, bias, normal bias, pancake, quality, blend]
const TRY := {
	"old": [0.53, 0.42, 0.05, 0.8, 20.0, 2, true],
	"pcss_far": [0.53, 0.42, 0.005, 0.8, 400.0, 2, true],
	"pcss_far_soft3": [0.53, 0.42, 0.005, 0.8, 400.0, 3, false],
	"pcf1": [0.0, 1.0, 0.05, 0.8, 20.0, 2, true],
	"pcf2": [0.0, 2.0, 0.025, 1.2, 20.0, 2, true],
	"pcf2_nb": [0.0, 2.0, 0.025, 1.2, 20.0, 2, false],
	"pcf3": [0.0, 3.0, 0.015, 1.6, 20.0, 2, true]}

func _initialize() -> void: _go.call_deferred()

func _box(s: Vector3, at: Vector3, yaw := 0.0, tilt := 0.0) -> void:
	var m := MeshInstance3D.new(); var b := BoxMesh.new(); b.size = s; m.mesh = b; m.material_override = white; m.position = at; m.rotation = Vector3(tilt, yaw, 0); root.add_child(m)

func _leaves(at: Vector3, r: float, n: int, seed_: int) -> void:
	var g := RandomNumberGenerator.new(); g.seed = seed_; var mm := MultiMesh.new(); mm.transform_format = MultiMesh.TRANSFORM_3D; var q := QuadMesh.new(); q.size = Vector2(0.32, 0.2); mm.mesh = q; mm.instance_count = n
	for i in n:
		var p := Vector3(g.randfn(), g.randfn() * 0.6, g.randfn()) * r * 0.45
		mm.set_instance_transform(i, Transform3D(Basis.from_euler(Vector3(g.randf() * TAU, g.randf() * TAU, 0)), at + p))
	var x := MultiMeshInstance3D.new(); x.multimesh = mm; var mat := white.duplicate(); mat.cull_mode = BaseMaterial3D.CULL_DISABLED; x.material_override = mat; root.add_child(x)

func _palm(at: Vector3, h: float) -> void:
	_box(Vector3(0.32, h, 0.32), at + Vector3.UP * h * 0.5)
	for i in 14:
		var a := i * TAU / 14.0; for k in 5: _box(Vector3(0.34 - k * 0.05, 0.02, 0.62), at + Vector3(sin(a), 0, cos(a)) * (0.3 + k * 0.6) + Vector3.UP * (h + 0.5 * sin(k * 0.8) - k * 0.12), a, 0.12 * k)

func _scene() -> void:
	white = StandardMaterial3D.new(); white.albedo_color = Color(0.5, 0.5, 0.5); white.roughness = 1.0; white.metallic_specular = 0.0
	_box(Vector3(600, 0.1, 900), Vector3(0, -0.05, -300))
	_box(Vector3(1.85, 0.62, 4.5), Vector3(0, 0.45, 0)); _box(Vector3(1.4, 0.5, 2.2), Vector3(0, 1.0, 0.1)); _box(Vector3(1.8, 0.03, 0.35), Vector3(0, 1.32, 2.1))       # the car
	for x in [-0.8, 0.8]: for z in [-1.3, 1.3]: _box(Vector3(0.28, 0.66, 0.66), Vector3(x, 0.33, z))
	for i in 5:
		_box(Vector3(1.8, 0.8, 4.4), Vector3(5.4, 0.62, -9.0 - 8.0 * i)); _box(Vector3(1.5, 0.6, 2.4), Vector3(5.4, 1.2, -9.0 - 8.0 * i))
		for x in [4.6, 6.2]: for z in [-1.3, 1.3]: _box(Vector3(0.24, 0.6, 0.6), Vector3(x, 0.3, -9.0 - 8.0 * i + z))
	for i in 24: _box(Vector3(0.1, 0.75, 0.15), Vector3(-5.0, 0.37, 4.0 - i * 4.0))
	_box(Vector3(0.05, 0.3, 100.0), Vector3(-4.95, 0.6, -45.0))
	for i in 5: _box(Vector3(0.16, 9.0, 0.16), Vector3(-6.0, 4.5, -6.0 - i * 28.0)); _box(Vector3(2.4, 0.1, 0.12), Vector3(-4.9, 9.0, -6.0 - i * 28.0))
	for i in 7: _palm(Vector3(8.2, 0, -3.0 - i * 14.0), 7.5 + (i % 3))
	_box(Vector3(0.5, 5.0, 0.5), Vector3(-11.0, 2.5, -14.0)); _leaves(Vector3(-11.0, 7.0, -14.0), 6.5, 4200, 1); _leaves(Vector3(11.5, 6.0, -52.0), 6.0, 3000, 2)
	for i in 3: _box(Vector3(0.36, 1.7, 0.28), Vector3(7.4, 0.85, -5.0 - 2.2 * i))        # people
	_box(Vector3(18, 12, 26), Vector3(22, 6, -36)); _box(Vector3(24, 60, 24), Vector3(46, 30, -78)); _box(Vector3(30, 130, 30), Vector3(120, 65, -100)); _box(Vector3(26, 90, 26), Vector3(150, 45, -20))

func _grab(n: int) -> Image:
	for i in n: await process_frame
	RenderingServer.force_draw(); return root.get_texture().get_image()

func _use(p: Array) -> void:
	sun.light_angular_distance = p[0]; sun.shadow_blur = p[1]; sun.shadow_bias = p[2]; sun.shadow_normal_bias = p[3]; sun.directional_shadow_pancake_size = p[4]; sun.directional_shadow_blend_splits = p[6]
	RenderingServer.directional_soft_shadow_filter_set_quality(p[5])

func _go() -> void:
	for a in OS.get_cmdline_user_args():
		if a.begins_with("size="): size = Vector2i(int(a.get_slice("=", 1).get_slice("x", 0)), int(a.get_slice("x", 1)))
		elif a.begins_with("truth="): taps = int(a.get_slice("=", 1))
		elif a.begins_with("frames="): frames = int(a.get_slice("=", 1))
		elif a.begins_with("only="): only = a.get_slice("=", 1).split(",")
		elif a.begins_with("heights="): heights = Array(a.get_slice("=", 1).split(",")).map(func(s): return float(s))
		else: out = a
	DirAccess.make_dir_recursive_absolute(out); root.size = size; _scene()
	var env := Environment.new(); env.background_mode = Environment.BG_COLOR; env.background_color = Color(0.4, 0.5, 0.6); env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR; env.ambient_light_color = Color.WHITE; env.ambient_light_energy = 0.25; env.tonemap_mode = Environment.TONE_MAPPER_LINEAR
	var we := WorldEnvironment.new(); we.environment = env; root.add_child(we)
	cam = Camera3D.new(); cam.fov = 40.0; cam.far = 3000.0; cam.position = Vector3(0.4, 2.3, 7.4); root.add_child(cam); cam.look_at(Vector3(0, 0.6, -6)); cam.make_current()
	sun = DirectionalLight3D.new(); sun.shadow_enabled = true; root.add_child(sun); sun.directional_shadow_mode = DirectionalLight3D.SHADOW_PARALLEL_4_SPLITS; sun.directional_shadow_max_distance = FAR; sun.shadow_contact_shadows_allow = false
	sun.directional_shadow_split_1 = 12.0 / FAR; sun.directional_shadow_split_2 = 38.0 / FAR; sun.directional_shadow_split_3 = 110.0 / FAR
	for h: float in heights:
		var b := Basis.from_euler(Vector3(deg_to_rad(-h), deg_to_rad(68.0), 0)); sun.basis = b; sun.light_energy = 0.55 * PI / maxf(sin(deg_to_rad(h)), 0.3) / PI
		root.scaling_3d_mode = Viewport.SCALING_3D_MODE_BILINEAR; root.scaling_3d_scale = 1.0; root.msaa_3d = Viewport.MSAA_DISABLED
		RenderingServer.directional_shadow_atlas_set_size(8192, false); _use([0.0, 1.0, 0.004, 0.6, 500.0, 0, false])
		var sum := PackedFloat32Array(); var n := size.x * size.y; sum.resize(n)
		for t in taps:
			var r := sqrt((t + 0.5) / taps) * deg_to_rad(0.265); var a := t * 2.39996; sun.basis = Basis(b.y, cos(a) * r) * Basis(b.x, sin(a) * r) * b
			var im: Image = await _grab(2); im.convert(Image.FORMAT_L8); var d := im.get_data()
			for i in n: sum[i] += d[i]
		var ref := PackedByteArray(); ref.resize(n)
		for i in n: ref[i] = roundi(sum[i] / taps)
		Image.create_from_data(size.x, size.y, false, Image.FORMAT_L8, ref).save_png("%s/h%02d_truth.png" % [out, h])
		sun.basis = b; RenderingServer.directional_shadow_atlas_set_size(4096, false); root.scaling_3d_mode = Viewport.SCALING_3D_MODE_FSR2; root.scaling_3d_scale = 0.67
		for k: String in TRY:
			if not only.is_empty() and not k in only: continue
			_use(TRY[k]); var im: Image = await _grab(frames); im.convert(Image.FORMAT_L8); im.save_png("%s/h%02d_%s.png" % [out, h, k])
		print("height ", h, " done")
	quit()
