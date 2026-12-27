extends SceneTree
## A made-up street at night to judge lamp light without the city: posts, parked cars, people, palms, plain house fronts, and a car with its beams on.
##   Tools/draw --path Runtime/app -s tests/night.gd -- out=DIR [size=1280x720] [post=post_top|led_warm] [shots=drive,side,far] [real=170: metres of real lamps] [only=scene|count] [wet=0] [names=old,new]
##   ... -- only=dusk out=DIR times=17:12,18:04 [turn=250: the road's heading] [cloud=0.35] [day=0: days after 25 December 2026] [wet=0]      the same street with the real Porsche and the app's own light, weather and evening
## count: per picture pixel, how many real lamps compute it (every light's share is added up as 1), as COUNT mean / 95th percentile / most.
var a := {"out": "/tmp/night", "names": "new", "size": "1280x720", "post": "post_top", "shots": "drive,side,far", "only": "scene", "wet": "0", "frames": "10"}
const SHOTS := {"drive": [Vector3(-0.2, 2.15, 6.4), Vector3(-0.2, 1.1, -8.0), 58.0], "side": [Vector3(-1.2, 1.7, -1.5), Vector3(5.6, 0.5, -7.4), 48.0], "far": [Vector3(0.0, 2.1, 4.0), Vector3(-3.0, 3.0, -100.0), 24.0]}
var rng := RandomNumberGenerator.new()
func _mat(c: Color, rough: float, metal := 0.0, coat := 0.0) -> StandardMaterial3D:
	var m := StandardMaterial3D.new(); m.albedo_color = c; m.roughness = rough; m.metallic = metal; m.clearcoat_enabled = coat > 0.0; m.clearcoat = coat; m.clearcoat_roughness = 0.05; return m
func _rough(c: Color, scale: float, deep: float) -> StandardMaterial3D:      # grain in world metres
	var m := _mat(c, 0.92); var f := FastNoiseLite.new(); f.frequency = 0.09; f.fractal_octaves = 4
	var im := f.get_seamless_image(512, 512); im.convert(Image.FORMAT_RGBA8); var n := im.duplicate() as Image; n.bump_map_to_normal_map(deep); n.generate_mipmaps()
	for y in 512: for x in 512: var v := 0.75 + 0.5 * im.get_pixel(x, y).r; im.set_pixel(x, y, Color(minf(v, 1.0), minf(v, 1.0), minf(v, 1.0)))
	im.generate_mipmaps(); m.albedo_texture = ImageTexture.create_from_image(im); m.normal_enabled = true; m.normal_texture = ImageTexture.create_from_image(n); m.uv1_triplanar = true; m.uv1_world_triplanar = true; m.uv1_scale = Vector3.ONE * scale; m.texture_filter = BaseMaterial3D.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS_ANISOTROPIC; return m
func _add(mesh: Mesh, m: Material, at: Vector3, layers := 1) -> MeshInstance3D:
	var n := MeshInstance3D.new(); n.mesh = mesh; n.material_override = m; n.position = at; n.layers = layers; root.add_child(n); return n
func _box(s: Vector3, m: Material, at: Vector3, layers := 1) -> MeshInstance3D: var b := BoxMesh.new(); b.size = s; return _add(b, m, at, layers)
func _cyl(r: float, h: float, m: Material, at: Vector3, layers := 1) -> MeshInstance3D: var c := CylinderMesh.new(); c.top_radius = r; c.bottom_radius = r * 1.15; c.height = h; c.radial_segments = 14; return _add(c, m, at + Vector3.UP * h * 0.5, layers)
## A smooth car-like body: the stripes of a bad shadow bias show on curved paint first.
func _car(at: Vector3, c: Color, layers := 1) -> void:
	var st := SurfaceTool.new(); st.begin(Mesh.PRIMITIVE_TRIANGLES); st.set_smooth_group(0); var rows := 40; var cols := 28; var p := []
	for i in rows + 1:
		var z := (float(i) / rows - 0.5) * 4.5; var e := pow(1.0 - pow(absf(z) / 2.25, 6.0), 0.35); var cabin := smoothstep(-1.1, -0.2, z) * smoothstep(2.0, 0.9, z)
		for j in cols + 1:
			var t := PI * j / cols; var top := lerpf(0.62, 1.12, cabin) * e; var x := cos(t); var y := sin(t)
			p.append(Vector3(signf(x) * pow(absf(x), 0.55) * lerpf(0.92, 0.80, cabin * y) * lerpf(0.75, 1.0, e), 0.24 + pow(y, 0.6) * top, z))
	for i in rows: for j in cols:
		var q := i * (cols + 1) + j
		for k in [q, q + 1, q + cols + 1, q + 1, q + cols + 2, q + cols + 1]: st.add_vertex(p[k])
	st.index(); st.generate_normals(); var body := _mat(c, 0.32, 0.35, 1.0); body.cull_mode = BaseMaterial3D.CULL_DISABLED; _add(st.commit(), body, at, layers)
	for x in [-0.82, 0.82]: for z in [-1.35, 1.3]: var w := _cyl(0.33, 0.22, _mat(Color(0.02, 0.02, 0.02), 0.8), at + Vector3(x, 0.33, z), layers); w.rotation.z = PI / 2; w.position.y = 0.33
func _palm(at: Vector3) -> void:
	_cyl(0.16, 6.5, _rough(Color(0.32, 0.27, 0.22), 0.6, 3.0), at); var st := SurfaceTool.new(); st.begin(Mesh.PRIMITIVE_TRIANGLES)
	for i in 26:
		var turn := i * 2.4; var up := rng.randf_range(-0.7, 1.1); var o := at + Vector3.UP * 6.5; var was := o; var way := Vector3(cos(turn) * cos(up), sin(up), sin(turn) * cos(up)); var side := way.cross(Vector3.UP).normalized() * 0.32
		for k in 6:
			var now := was + way * 0.5; way = (way + Vector3.DOWN * 0.22).normalized()
			for v in [was - side, was + side, now + side, was - side, now + side, now - side]: st.set_normal(Vector3.UP); st.add_vertex(v)
			was = now
	var m := _mat(Color(0.07, 0.13, 0.03), 0.6); m.cull_mode = BaseMaterial3D.CULL_DISABLED; _add(st.commit(), m, Vector3.ZERO)
func _init() -> void:
	for s in OS.get_cmdline_user_args(): var k := s.split("=", true, 1); a[k[0]] = k[1]
	rng.seed = 5; var sz: PackedStringArray = a.size.split("x"); DirAccess.make_dir_recursive_absolute(a.out)
	if a.only == "count": await _count_all(); quit(); return
	var rs := RenderingServer; rs.positional_soft_shadow_filter_set_quality(2); rs.directional_shadow_atlas_set_size(512, true)
	var rig := P992Light.new(); rig.quality = "test"; rig.set_place("miami"); rig.set_weather("clear", 0.0); rig.set_time({"year": 2026, "month": 12, "day": 25}, 21.0); rig.night_k = 3900.0
	var cam := Camera3D.new(); cam.near = 0.1; cam.far = 6000; root.add_child(cam); cam.make_current(); cam.position = SHOTS.drive[0]; cam.look_at(SHOTS.drive[1])
	var road := _rough(Color(0.13, 0.13, 0.13), 0.5, 5.0); var walk := _rough(Color(0.42, 0.36, 0.32), 0.4, 2.0)
	_box(Vector3(14, 0.2, 700), road, Vector3(0, -0.1, -300)); for x in [-9.5, 9.5]: _box(Vector3(5, 0.3, 700), walk, Vector3(x, 0.0, -300)); _box(Vector3(300, 0.2, 700), road, Vector3(signf(x) * 160, -0.02, -300))
	for i in 60: _box(Vector3(0.12, 0.01, 3.0), _mat(Color(0.7, 0.7, 0.68), 0.7), Vector3(1.7, 0.003, 20 - i * 9.0))
	var tones := [Color(0.85, 0.72, 0.62), Color(0.62, 0.75, 0.74), Color(0.86, 0.84, 0.76), Color(0.8, 0.6, 0.6), Color(0.6, 0.65, 0.78)]
	for i in 22:
		for x in [-1, 1]:
			var h := rng.randf_range(7, 14); _box(Vector3(10, h, 15.5), _rough(tones[rng.randi() % 5], 0.35, 1.5), Vector3(x * 18.0, h / 2, 12 - i * 17.0))
			for y in int(h / 3.2): for z in 4: _box(Vector3(0.12, 1.5, 1.3), _mat(Color(0.03, 0.035, 0.04), 0.1), Vector3(x * 13.0, 2.0 + y * 3.2, 7 - i * 17.0 + z * 3.4))
	var step := 24.0 if a.post == "post_top" else 38.0; var high := 3.75 if a.post == "post_top" else 9.0; var at: Array[Transform3D] = []
	var glass := StandardMaterial3D.new(); glass.albedo_color = Color.BLACK; glass.emission_enabled = true; glass.emission = P992StreetLamps.kelvin(3000.0).linear_to_srgb(); glass.emission_intensity = P992StreetLamps.glass_nits("lamp_acorn", a.post)
	for i in 26:
		for x in [-7.7, 7.7]:
			var z: float = 9.0 - i * step - (step * 0.45 if x > 0 else 0.0); var p := Vector3(x, 0.15, z); _cyl(0.07, high - 0.2, _mat(Color(0.03, 0.03, 0.03), 0.5), p, P992Light.LAYER_EYE)
			var s := SphereMesh.new(); s.radius = 0.17; s.height = 0.42; _add(s, glass, p + Vector3.UP * (high), P992Light.LAYER_EYE).cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
			at.append(Transform3D(Basis.looking_at(Vector3(signf(x), 0, 0)), p + Vector3.UP * high))
	for i in 16: _palm(Vector3(-10.6 if i % 2 else 10.8, 0.15, 4.0 - i * 11.0))
	if a.only != "dusk": _car(Vector3(0, 0, 0), Color(0.62, 0.63, 0.65), 2)
	var paints := [Color(0.85, 0.85, 0.86), Color(0.75, 0.13, 0.03), Color(0.02, 0.02, 0.025), Color(0.1, 0.16, 0.3), Color(0.5, 0.5, 0.52)]
	for i in 12: _car(Vector3(5.7, 0, -7.0 - i * 6.1), paints[i % 5])
	_car(Vector3(-0.4, 0, -21.0), Color(0.8, 0.8, 0.8)); _box(Vector3(0.6, 0.95, 0.6), _mat(Color(0.05, 0.05, 0.05), 0.5), Vector3(-7.9, 0.6, -6.0)); _box(Vector3(1.6, 0.45, 0.5), _mat(Color(0.3, 0.2, 0.12), 0.7), Vector3(-8.6, 0.4, -9.5))
	for p in [Vector3(-8.4, 0, -11.5), Vector3(-9.2, 0, -13.0), Vector3(8.0, 0, -4.4), Vector3(8.8, 0, -10.0), Vector3(-2.6, -0.15, -13.0), Vector3(9.0, 0, -19.0), Vector3(-8.6, 0, -26.0)]:
		_cyl(0.17, 0.85, _mat(Color(0.05, 0.06, 0.1), 0.9), p + Vector3(0, 0.15, 0)); _cyl(0.2, 0.6, _mat(Color(0.7, 0.68, 0.65), 0.9), p + Vector3(0, 0.98, 0)); var h := SphereMesh.new(); h.radius = 0.12; h.height = 0.27; _add(h, _mat(Color(0.45, 0.3, 0.22), 0.6), p + Vector3(0, 1.72, 0))
	if a.only == "dusk": rig.free(); await _dusk(cam, at, sz); quit(); return
	await process_frame
	root.size = Vector2i(int(sz[0]), int(sz[1])); root.scaling_3d_scale = 1.0; root.use_taa = false; root.msaa_3d = Viewport.MSAA_2X; root.use_debanding = false
	root.positional_shadow_atlas_size = 2048; for q in 4: root.set_positional_shadow_atlas_quadrant_subdiv(q, Viewport.SHADOW_ATLAS_QUADRANT_SUBDIV_1)
	root.add_child(rig); rig.env.ssr_enabled = false; rig.env.ssao_enabled = false; rig.manual = true; rig.moon.shadow_enabled = false; var first := true
	var tile := Node3D.new(); root.add_child(tile)      # hotel fronts with a coloured flood, as facades/godot/pack.gd builds them
	for i in 6:
		var t: Color = [Color(1.0, 0.12, 0.5), Color(0.05, 0.6, 1.0), Color(1.0, 0.4, 0.08), Color(0.45, 0.2, 1.0), Color(0.1, 1.0, 0.5), Color(1.0, 0.12, 0.1)][i]; var fx := Node3D.new(); fx.name = "fx_%d" % i; tile.add_child(fx); fx.position = Vector3(12.6, 0.15, 2.0 - i * 17.0); fx.rotation.y = -PI / 2
		var b := MeshInstance3D.new(); b.name = "b"; var bm := BoxMesh.new(); bm.size = Vector3(9.0, 0.3, 0.12); b.mesh = bm; fx.add_child(b); b.set_instance_shader_parameter("flood", Vector4(t.r, t.g, t.b, 1.0)); b.set_instance_shader_parameter("flood_geo", Vector4(3.6, 3.2, 5.0, 0.0))
		var m := StandardMaterial3D.new(); m.albedo_color = Color.BLACK; m.emission_enabled = true; m.emission = t.linear_to_srgb(); m.emission_intensity = 70.0; b.material_override = m
	var neon := P992Neon.new(); root.add_child(neon); neon.adopt(tile)
	for v: String in a.names.split(","):      # old: res://old/lamp_shadows.gd, a copy of the lamps to compare with, and the beams before 25 December
		var old := v == "old"; neon.most = 0 if old else 3; rig.sky_mat.set_shader_parameter("night_blue", Vector4(0.36, 0.50, 0.92, 0.0 if old else 0.17)); root.positional_shadow_atlas_16_bits = old
		var lamps: Node3D = load("res://old/lamp_shadows.gd" if old else "res://core/lamp_shadows.gd").new(); root.add_child(lamps); await process_frame
		if a.has("real"): lamps.real_range = float(a.real)
		while lamps._pool.size() > 20: lamps._pool.pop_back().free()
		lamps.add_group("street", at, a.post, high); var beams: Array = _old_beams() if old else _beams(float(a.wet))
		for shot: String in a.shots.split(","):
			cam.position = SHOTS[shot][0]; cam.look_at(SHOTS[shot][1]); cam.fov = SHOTS[shot][2]; lamps._tick = 0; lamps._reach = 0.0; lamps.held = {}
			for i in (int(a.frames) if first else 4): rig.step(0.03 if i > 3 else 0.0); lamps.update(cam, 1.0, rig); neon.update(Vector3.ZERO, 1.0, rig); await process_frame
			first = false; await RenderingServer.frame_post_draw; root.get_texture().get_image().save_jpg("%s/%s_%s_%s.jpg" % [a.out, a.post, shot, v], 0.93)
			if a.has("cuts"):      # the same picture as the presets have it by day: with ambient occlusion, then with screen reflections too (core/speed_plan.gd, dark_plain and dry_ssr)
				P992Presets.ssao(rig.env); rs.environment_set_ssao_quality(RenderingServer.ENV_SSAO_QUALITY_LOW, true, 0.5, 2, 50.0, 300.0); rs.environment_set_ssr_half_size(true); rig.env.ssr_max_steps = 48
				for c: String in ["ssao", "ssao_ssr"]:
					rig.env.ssao_enabled = true; rig.env.ssr_enabled = c == "ssao_ssr"
					for i in 3: lamps.update(cam, 1.0, rig); await process_frame
					await RenderingServer.frame_post_draw; root.get_texture().get_image().save_png("%s/%s_%s_%s.png" % [a.out, a.post, shot, c])
				rig.env.ssao_enabled = false; rig.env.ssr_enabled = false
				for i in 3: lamps.update(cam, 1.0, rig); await process_frame
				await RenderingServer.frame_post_draw; root.get_texture().get_image().save_png("%s/%s_%s_plain.png" % [a.out, a.post, shot])
			print("SHOT %s %s ev %.2f lamps %d reach %.0f bias %.5f %.2f, %d s" % [v, shot, rig.ev, lamps._pool.filter(func(l): return l.visible).size(), lamps._reach, lamps._pool[0].shadow_bias, lamps._pool[0].shadow_normal_bias, Time.get_ticks_msec() / 1000])
		for n: Node in beams: n.free()
		lamps.free()
	quit()
func _beams(wet: float) -> Array:
	var H: GDScript = load("res://vehicle/headlamps.gd"); var b: SpotLight3D = H.spot(2, true); b.position.z = -1.8; root.add_child(b); b.light_intensity_lumens = H.PEAK * PI
	var d: Decal = H.patch(1.8, 2); root.add_child(d); d.emission_energy = H.patch_energy(1.0, wet); return [b, d]
class NoRig extends P992Light:      # only what the lamps ask of it; needs no graphics card: run with --headless
	func _init() -> void: ev = 3.5
	func _ready() -> void: pass
	func _process(_d: float) -> void: pass
	func _exit_tree() -> void: pass
func _count_all() -> void:
	var rig := NoRig.new(); rig.physical = true; var cam := Camera3D.new(); root.size = Vector2i(1280, 720); root.add_child(cam); cam.make_current(); await process_frame
	for post: Array in [["post_top", 24.0, 3.75], ["led_warm", 38.0, 9.0]]:
		var lamps: Node3D = load(a.get("lamps", "res://core/lamp_shadows.gd")).new(); root.add_child(lamps); await process_frame; var at: Array[Transform3D] = []
		if a.has("real"): lamps.real_range = float(a.real)
		while lamps._pool.size() > 20: lamps._pool.pop_back().free()
		for i in 26: for x in [-7.7, 7.7]: at.append(Transform3D(Basis(), Vector3(x, post[2] + 0.15, 9.0 - i * post[1] - (post[1] * 0.45 if x > 0 else 0.0))))
		lamps.add_group("street", at, post[0], post[2])
		for shot: String in a.shots.split(","):
			cam.position = SHOTS[shot][0]; cam.look_at(SHOTS[shot][1]); cam.fov = SHOTS[shot][2]; lamps._tick = 0; lamps._reach = 0.0
			for i in 3: lamps._tick = 0; lamps.update(cam, 1.0, rig); await process_frame
			_count(post[0] + " " + shot, lamps, cam)
		lamps.free()
	rig.free()
## By arithmetic, not from the renderer: a grid of rays against the ground and the house fronts, and the lamps whose ball holds the point.
func _count(shot: String, lamps: Node3D, cam: Camera3D) -> void:
	var n := []; var vs := root.get_visible_rect().size
	for y in 45: for x in 80:
		var q := Vector2((x + 0.5) / 80.0, (y + 0.5) / 45.0) * vs; var o := cam.project_ray_origin(q); var d := cam.project_ray_normal(q); var t := 1e9
		if d.y < -1e-4: t = -o.y / d.y
		if absf(d.x) > 1e-4: t = minf(t, (signf(d.x) * 13.0 - o.x) / d.x)
		var p := o + d * t
		if t > 900.0 or p.y > 14.0: continue
		n.append(lamps._pool.filter(func(l: SpotLight3D) -> bool: return l.visible and l.global_position.distance_to(p) < l.spot_range).size())
	n.sort(); print("COUNT %s mean %.2f p95 %d most %d of %d points" % [shot, n.reduce(func(s, v): return s + v, 0) / float(n.size()), n[int(n.size() * 0.95)], n[-1], n.size()])
func _old_beams() -> Array:
	var all := []
	var im := Image.create(256, 256, false, Image.FORMAT_L8)
	for y in 256: for x in 256:
		var u := (x - 127.5) / 127.5; var v := (y - 127.5) / 127.5; var cut := -clampf(u, 0.0, 0.25) * 0.26
		var i := smoothstep(cut - 0.008, cut + 0.012, v) * (exp(-absf(u) * 2.2) * exp(-maxf(v - cut, 0.0) * 7.0) + 0.16 * exp(-u * u * 2.5) * exp(-maxf(v, 0.0) * 2.6)) + 0.004
		im.set_pixel(x, y, Color(i, i, i) * smoothstep(1.0, 0.75, Vector2(u, v).length()))
	im.generate_mipmaps(); var tex := ImageTexture.create_from_image(im)
	for side: float in [1.0, -1.0]:
		var b := SpotLight3D.new(); b.position = Vector3(0.70 * side, 0.685, -1.8); b.rotation = Vector3(deg_to_rad(-1.6), deg_to_rad(-1.5 * side), 0)
		b.spot_range = 90.0; b.spot_angle = 34.0; b.spot_angle_attenuation = 0.8; b.spot_attenuation = 2.0; b.light_color = Color(0.93, 0.965, 1.0); b.light_projector = tex; b.shadow_enabled = side > 0
		b.light_specular = 0.6; b.light_cull_mask = 0xFFFFFFFF & ~2; b.light_intensity_lumens = 78500.0; root.add_child(b); all.append(b)
	return all

func _dusk(cam: Camera3D, at: Array[Transform3D], sz: PackedStringArray) -> void:
	await process_frame; cam.look_at(SHOTS.drive[1])
	var car: Node3D = load("res://vehicle/car.tscn").instantiate(); root.add_child(car); var turn := Node3D.new(); root.add_child(turn)
	for n in root.get_children(): if n is Node3D and n != turn: n.reparent(turn)
	var way := deg_to_rad(float(a.get("turn", "250"))); turn.rotation.y = -way; var lit: Array[Transform3D] = []
	for t in at: lit.append(turn.transform * t)
	var rig := P992AppRig.new(); root.add_child(rig); await process_frame
	root.size = Vector2i(int(sz[0]), int(sz[1])); root.use_debanding = false; RenderingServer.directional_shadow_atlas_set_size(2048, true)
	rig.env.ssr_enabled = false; rig.lamps.real_lights = 14; rig.add_child(rig.lamps); rig.lamps.add_group("row", lit, a.post)
	for time: String in a.get("times", "17:12").split(","):
		var utc := 1766620800.0 + (float(a.get("day", "0")) * 24.0 + 5.0 + float(time.get_slice(":", 0)) + float(time.get_slice(":", 1)) / 60.0) * 3600.0
		for i in int(a.frames):
			rig.update(utc + i / 30.0, 25.78, -80.13, {"cloud": float(a.get("cloud", "0.35")), "rain": 0.0, "fog": 0.0, "humidity": 0.55, "wetness": float(a.wet)}, 0.0 if i < 3 else 0.033)
			if "eye" in car: car.eye = rig.kcd_to_picture() / 1000.0
			car.drive({"speed": 13.0, "night": maxf(rig.night, rig.car_lamps) if "car_lamps" in rig else rig.night, "wetness": float(a.wet)}, 1.0 / 30.0); rig.lamps.update(cam, rig.lamp_level, rig); await process_frame
		await RenderingServer.frame_post_draw
		root.get_texture().get_image().save_jpg("%s/%s_%s.jpg" % [a.out, a.names, time.replace(":", "")], 0.9); print("DUSK ", time, " sun ", snappedf(rad_to_deg(rig.state.sun_alt), 0.1), " EV ", snappedf(rig.ev, 0.01), " cirrus ", snappedf(rig.weather.ci_cover, 0.01), " beams ", car.channels.head)
