extends SceneTree
## A wet street in a box, without the city: rain, splashes, spray and wipers in seconds instead of minutes. Pictures of a software renderer prove looks, not speed.
## Tools/draw --path Runtime/app -s tests/weather_view.gd -- out=/abs/a.png rain=0.8 speed=14 night=1 frames=14 size=1280x832 scale=0.67 [brake=1 wind=4 wet=1 cars=1 fog=0 cloud=1 on=1 old=0 shot=chase|side]
var a := {"out": "/tmp/weather.png", "rain": "0.8", "speed": "14", "night": "1", "frames": "14", "size": "1280x832", "scale": "0.67", "brake": "0", "wind": "3", "wet": "1", "cars": "1", "fog": "0", "cloud": "1", "on": "1", "old": "0", "shot": "chase", "snow": "0", "grab": "1"}
class Rig extends Node3D:
	var world_env := WorldEnvironment.new(); var lens := P992LensEffect.new(); var lamps := Node3D.new(); var night := 0.0; var physical := false; var sun_dir := Vector3(0.3, 0.5, 0.2); var kp := 1.0
	func kcd_to_picture() -> float: return kp * 1000.0
class Lamps extends Node3D:
	var _pool: Array[SpotLight3D] = []
class Stage extends Node3D:
	var rig: Rig; var car: Node3D; var _traffic := {}

func _mat(c: Color, r: float, glow := 0.0) -> StandardMaterial3D:
	var m := StandardMaterial3D.new(); m.albedo_color = c.linear_to_srgb(); m.roughness = r
	if glow > 0.0: m.emission_enabled = true; m.emission = c; m.emission_energy_multiplier = glow
	return m
func _box(p: Node3D, s: Vector3, at: Vector3, m: Material) -> void:
	var b := BoxMesh.new(); b.size = s; b.material = m; var n := MeshInstance3D.new(); n.mesh = b; n.position = at; p.add_child(n)

func _init() -> void: _all.call_deferred()
## Several pictures in one start: words with + between them, one picture each: out=/abs/a.png+rain=0.3+night=0
func _all() -> void:
	var first := a.duplicate(); var many := []
	for s in OS.get_cmdline_user_args():
		if "+" in s: many.append(s)
		else: var k := s.split("=", true, 1); first[k[0]] = k[1]
	if many.is_empty(): many = [""]
	for m: String in many:
		a = first.duplicate()
		for s in m.split("+", false): var k := s.split("=", true, 1); a[k[0]] = k[1]
		await _go()
	quit()
func _go() -> void:
	var sz: PackedStringArray = a.size.split("x"); root.size = Vector2i(int(sz[0]), int(sz[1])); root.scaling_3d_mode = Viewport.SCALING_3D_MODE_FSR2 if float(a.scale) < 1.0 else Viewport.SCALING_3D_MODE_BILINEAR; root.scaling_3d_scale = float(a.scale); root.use_taa = float(a.scale) >= 1.0
	var night := float(a.night); var g := Stage.new(); root.add_child(g); var rig := Rig.new(); g.rig = rig; rig.night = night; rig.kp = 0.012 if night > 0.5 else 0.00002; g.add_child(rig)
	var env := Environment.new(); env.background_mode = Environment.BG_COLOR; var sky := Color(0.035, 0.030, 0.028) if night > 0.5 else Color(0.42, 0.46, 0.50); env.background_color = sky.linear_to_srgb(); env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR; env.ambient_light_color = sky.linear_to_srgb(); env.ambient_light_energy = 1.0
	env.tonemap_mode = Environment.TONE_MAPPER_AGX; env.ssr_enabled = true; env.ssr_max_steps = 48; env.glow_enabled = true; env.glow_bloom = 0.04; env.glow_hdr_threshold = 1.5; rig.world_env.environment = env; rig.world_env.compositor = Compositor.new(); rig.world_env.compositor.compositor_effects = [rig.lens]; rig.add_child(rig.world_env)
	var sun := DirectionalLight3D.new(); sun.rotation_degrees = Vector3(-50, 40, 0); sun.light_energy = 0.0 if night > 0.5 else 1.4 * (1.0 - float(a.cloud)); sun.shadow_enabled = true; rig.add_child(sun)
	var lamps := Lamps.new(); rig.lamps = lamps; rig.add_child(lamps)
	_box(g, Vector3(14, 0.2, 400), Vector3(0, -0.1, -120), _mat(Color(0.045, 0.045, 0.047), 0.22 if float(a.wet) > 0.3 else 0.85)); _box(g, Vector3(8, 0.35, 400), Vector3(11.0, -0.02, -120), _mat(Color(0.16, 0.12, 0.09), 0.35)); _box(g, Vector3(30, 0.3, 400), Vector3(-22, -0.03, -120), _mat(Color(0.05, 0.07, 0.03), 0.9))
	for i in 60: _box(g, Vector3(0.12, 0.012, 3.0), Vector3(-1.8, 0.004, 20 - i * 6.0), _mat(Color(0.6, 0.6, 0.56), 0.5))
	var r := RandomNumberGenerator.new(); r.seed = 5
	for i in 14:
		var h := r.randf_range(9, 26); var z := 10.0 - i * 21.0; _box(g, Vector3(14, h, 18), Vector3(22, h / 2, z), _mat(Color(0.42, 0.36, 0.30), 0.9))
		for fy in int(h / 3.2): for k in 5: if r.randf() < 0.35: _box(g, Vector3(0.1, 1.5, 2.0), Vector3(14.96, 2.0 + fy * 3.2, z - 7 + k * 3.4), _mat(Color(1.0, 0.75, 0.45), 0.4, 0.9 * night))
	if night > 0.5: for i in 9: for sd: float in [-1.0, 1.0]:
		var l := SpotLight3D.new(); l.position = Vector3(sd * 6.8, 5.2, 4.0 - i * 22.0 + sd * 5.0); l.rotation_degrees.x = -90; l.spot_angle = 78; l.spot_range = 40; l.spot_attenuation = 2.0; l.light_color = Color(1.0, 0.78, 0.52); l.light_energy = 1100.0 * rig.kp / PI; l.spot_angle_attenuation = 0.3; lamps.add_child(l); lamps._pool.append(l)
		_box(g, Vector3(0.12, 5.3, 0.12), Vector3(sd * 7.1, 2.6, l.position.z), _mat(Color(0.02, 0.02, 0.02), 0.6)); _box(g, Vector3(0.35, 0.4, 0.35), l.position + Vector3(0, 0.35, 0), _mat(Color(1.0, 0.72, 0.42), 0.5, 22.0))
	var Car: GDScript = load("res://standin/car.gd"); g.car = Car.new(); g.add_child(g.car); var fleet := [g.car]
	if a.cars == "1":
		for q: Array in [[3.2, -13.0, 1.0], [-4.4, -30.0, -1.0], [3.3, -34.0, 1.0], [-4.6, -11.0, -1.0]]: var c: Node3D = Car.new(); c.set("paint", Color.from_hsv(0.55 + q[1] * 0.02, 0.35, 0.3)); c.position = Vector3(q[0], 0, q[1]); c.set_meta("way", q[2]); if q[2] < 0: c.rotation.y = PI; g.add_child(c); g._traffic[c] = c; fleet.append(c)
	var cam := ChaseCamera.new(); g.add_child(cam); cam.make_current(); var side: bool = a.shot == "side"
	var fall: Node3D = load("res://tests/old/fall.gd" if a.old == "1" else "res://core/fall.gd").new(); g.add_child(fall); if a.old != "1": fall.on = a.on == "1"
	var v := float(a.speed); var w := {"rain": float(a.rain), "snowfall": float(a.snow), "wetness": float(a.wet), "wind_x": float(a.wind) * 0.8, "wind_z": float(a.wind) * 0.5, "fog": float(a.fog), "cloud": float(a.cloud)}; var last := Vector3.ZERO; var dt := 1.0 / 30.0; var amb := sky; var wip: Node3D = null
	wip = load("res://core/wipers.gd").new(); g.add_child(wip)
	for i in int(a.frames):
		for c: Node3D in fleet: c.position.z -= v * dt * float(c.get_meta("way", 1.0)) * (1.0 if c == g.car else 0.97); c.drive({"speed": v, "night": night, "brake": float(a.brake)}, dt)
		cam.follow(g.car.transform, v, 0.0, dt)
		if side: cam.look_at_from_position(g.car.position + Vector3(-5.5, 1.3, 5.0), g.car.position + Vector3(0, 0.6, 2.0))
		var p := cam.global_position; fall.follow(cam, p, (p - last) / dt if i > 0 else Vector3(0, 0, -v), w, amb, dt if i > 0 else 0.0); last = p
		if wip: wip.follow(g, cam, w, dt)
		await process_frame
		if int(a.grab) > 1 and i >= int(a.frames) - int(a.grab): await RenderingServer.frame_post_draw; root.get_texture().get_image().save_png(String(a.out).get_basename() + "_%02d.png" % i)
	if DisplayServer.get_name() == "headless": print("P992 weather no picture (headless) ", fall.get("numbers"), " mist ", fall.get("_veil"), " wipers ", wip.shown); g.free(); return
	await RenderingServer.frame_post_draw; root.get_texture().get_image().save_png(a.out); print("P992 weather ", a.out, " ", fall.get("numbers"), " passes ", fall.effect.runs if fall.get("effect") else 0); g.free(); await process_frame
