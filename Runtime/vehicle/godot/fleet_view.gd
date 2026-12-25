extends Node3D
## Test street for the service vehicles, no city needed: road, kerbs, plain walls, sun or street lamps. Pictures only; says nothing about speed.
## godot --path Runtime/app res://vehicle/fleet_view.tscn -- --out=/abs/x --row=police:0:-14:2,sedan:3.4:-30 (kind:x:z:call[:turn]) [--cam=x,y,z,tx,ty,tz,fov] [--hour=day|low|night] [--wet=1] [--frames=24] [--n=1] (n pictures, 3 frames apart)
var opt := {}
func _v(a: PackedStringArray, i: int, d: float) -> float: return float(a[i]) if a.size() > i and a[i] != "" else d
func _slab(p: Vector3, s: Vector3, c: Color, r := 0.85) -> void:
	var b := MeshInstance3D.new(); var m := BoxMesh.new(); m.size = s; b.mesh = m; b.position = p; var k := StandardMaterial3D.new(); k.albedo_color = c.linear_to_srgb(); k.roughness = r; b.material_override = k; add_child(b)
func _ready() -> void:
	for a in OS.get_cmdline_user_args(): opt[a.trim_prefix("--").get_slice("=", 0)] = a.get_slice("=", 1)
	var hour := String(opt.get("hour", "day")); var night := hour == "night"; var wet := float(opt.get("wet", "0"))
	var env := Environment.new(); var sky := Sky.new(); var ps := ProceduralSkyMaterial.new(); ps.sky_top_color = Color(0.16, 0.34, 0.66); ps.sky_horizon_color = Color(0.66, 0.76, 0.86); ps.ground_horizon_color = Color(0.5, 0.52, 0.52); ps.ground_bottom_color = Color(0.2, 0.2, 0.2); ps.sun_angle_max = 2.0
	if hour == "low": ps.sky_top_color = Color(0.22, 0.32, 0.55); ps.sky_horizon_color = Color(0.95, 0.66, 0.42)
	sky.sky_material = ps; env.background_mode = Environment.BG_SKY; env.sky = sky; env.tonemap_mode = Environment.TONE_MAPPER_AGX; env.background_intensity = 0.35 if night else 3500.0 if hour == "low" else 7000.0; env.ssao_enabled = true; env.ssao_radius = 0.8; env.glow_enabled = true; env.glow_intensity = 0.3; env.glow_blend_mode = Environment.GLOW_BLEND_MODE_MIX; env.glow_mix = 0.05; env.ssr_enabled = wet > 0.0
	var w := WorldEnvironment.new(); w.environment = env; var ca := CameraAttributesPhysical.new(); ca.exposure_aperture = 2.8 if night else 8.0; ca.exposure_shutter_speed = 30.0 if night else 125.0 if hour == "low" else 250.0; ca.exposure_sensitivity = 1600.0 if night else 100.0; ca.frustum_far = 2000.0; w.camera_attributes = ca; add_child(w)
	get_viewport().msaa_3d = Viewport.MSAA_4X; get_viewport().use_taa = false
	if not night:
		var sun := DirectionalLight3D.new(); sun.light_intensity_lux = 90000.0 if hour == "day" else 38000.0; sun.light_color = Color(1, 0.96, 0.90) if hour == "day" else Color(1, 0.72, 0.45); sun.shadow_enabled = true; sun.light_angular_distance = 0.5; sun.directional_shadow_max_distance = 70.0; add_child(sun); sun.rotation_degrees = Vector3(-52 if hour == "day" else -14, 35 if hour == "day" else 62, 0)
	else:
		for i in 7:
			var o := SpotLight3D.new(); o.position = Vector3(-7.5 if i % 2 else 7.5, 8.5, 6.0 - 16.0 * i); o.rotation_degrees.x = -90; o.spot_angle = 68; o.spot_range = 24.0; o.light_color = Color(1.0, 0.78, 0.52); o.light_intensity_lumens = 9000.0; add_child(o); _slab(o.position + Vector3(0, 0.1, 0), Vector3(0.3, 0.08, 0.7), Color(0.1, 0.1, 0.1))
	_slab(Vector3(0, -0.1, -60), Vector3(11.6, 0.2, 200), Color(0.075, 0.075, 0.078), 0.82 - 0.62 * wet)
	for s in [-1.0, 1.0]:
		_slab(Vector3(s * 7.8, -0.03, -60), Vector3(4.0, 0.36, 200), Color(0.34, 0.33, 0.31)); _slab(Vector3(s * 14.0, 4.5, -60), Vector3(8.4, 9.0, 200), Color(0.62, 0.56, 0.48) if s > 0 else Color(0.50, 0.58, 0.58))
	for i in 24: _slab(Vector3(-0.1, 0.002, 20.0 - 9.0 * i), Vector3(0.12, 0.006, 3.0), Color(0.62, 0.62, 0.60))
	var cars := []
	for r in String(opt.get("row", "police:0:-10:2")).split(",", false):
		var q := r.split(":"); var c: Node3D = (load("res://vehicle/traffic/%s.tscn" % q[0]) as PackedScene).instantiate(); add_child(c); c.position = Vector3(_v(q, 1, 0), 0.0, _v(q, 2, -10)); c.rotation_degrees.y = _v(q, 4, 0); cars.append([c, int(_v(q, 3, 0)), cars.size() * 37 + int(opt.get("seed", "5"))])
		if opt.has("lod"): c.set_lod(int(opt.lod))
	if night:                                                          # our own dipped beam, from where the Porsche would be
		var b := SpotLight3D.new(); b.position = Vector3(0, 0.65, -1.5); b.rotation_degrees.x = -3.0; b.spot_range = 70.0; b.spot_angle = 30.0; b.light_intensity_lumens = 9000.0; b.spot_attenuation = 1.0; add_child(b)
	var at := String(opt.get("cam", "0,1.75,6.6,0,1.0,-8,54")).split(","); var cam := Camera3D.new(); cam.keep_aspect = Camera3D.KEEP_WIDTH; cam.fov = _v(at, 6, 54); add_child(cam); cam.current = true; cam.look_at_from_position(Vector3(_v(at, 0, 0), _v(at, 1, 1.75), _v(at, 2, 6.6)), Vector3(_v(at, 3, 0), _v(at, 4, 1), _v(at, 5, -8)))
	for k in int(opt.get("n", "1")):
		for i in int(opt.get("frames", "20")) if k == 0 else 3:
			for c: Array in cars: c[0].drive({"id": c[2], "seed": c[2], "speed": 0.001, "brake": 0.0, "night": 1.0 if night else 0.0, "wetness": wet, "call": c[1], "indicator": 0}, 1.0 / 30.0)
			await RenderingServer.frame_post_draw
		get_viewport().get_texture().get_image().save_png("%s%s.png" % [opt.out, "" if k == 0 else "_%d" % k]); print("VIEW ", k)
	get_tree().quit()
