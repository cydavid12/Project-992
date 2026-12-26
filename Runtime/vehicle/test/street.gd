extends Node3D
## Bench street for the traffic: a sky photograph, sun, asphalt, cars at the kerb and in the lanes, seen from the chase camera's height.
## Runtime/vehicle/test/bench.sh DIR --shots=chase,near --out=/abs/x [--row=suv,pickup:3,...]  (kind[:id]); --set=night:1,wetness:1; --dirt; --lod=N; --at=x,y,z --to=x,y,z --fov=
const SHOTS := {"chase": [Vector3(0, 2.0, 7.4), Vector3(0.6, 0.85, -4.0), 58.0], "near": [Vector3(0.2, 1.6, 3.4), Vector3(3.2, 0.72, -1.2), 42.0], "tail": [Vector3(2.4, 1.35, 4.6), Vector3(3.5, 0.75, 0.0), 40.0], "nose": [Vector3(0.2, 1.4, -6.8), Vector3(-3.6, 0.65, -1.0), 42.0], "wheel": [Vector3(0.4, 0.9, 1.6), Vector3(2.8, 0.45, -1.0), 30.0], "far": [Vector3(0, 2.2, 60.0), Vector3(2.5, 0.8, 0.0), 12.0], "farther": [Vector3(0, 3.0, 110.0), Vector3(2.5, 0.8, 0.0), 8.0]}
var opt := {}
func _ready() -> void:
	for a in OS.get_cmdline_user_args(): opt[a.trim_prefix("--").get_slice("=", 0)] = a.get_slice("=", 1)
	var st := {}; for kv in String(opt.get("set", "")).split(",", false): st[kv.get_slice(":", 0)] = float(kv.get_slice(":", 1))
	var night := float(st.get("night", 0.0)); var env := Environment.new(); var sky := Sky.new(); var pan := PanoramaSkyMaterial.new(); pan.panorama = ImageTexture.create_from_image(Image.load_from_file(opt.hdri)); sky.sky_material = pan; sky.radiance_size = Sky.RADIANCE_SIZE_512; sky.process_mode = Sky.PROCESS_MODE_QUALITY
	env.background_mode = Environment.BG_SKY; env.sky = sky; env.sky_rotation.y = deg_to_rad(float(opt.get("turn", "0"))); env.ambient_light_source = Environment.AMBIENT_SOURCE_SKY; env.reflected_light_source = Environment.REFLECTION_SOURCE_SKY; env.tonemap_mode = Environment.TONE_MAPPER_AGX
	env.ssao_enabled = true; env.ssao_radius = 1.0; env.ssao_intensity = 1.6; env.ssr_enabled = true; env.ssr_max_steps = 48; env.glow_enabled = true; env.glow_intensity = 0.35; env.glow_hdr_threshold = 1.4; env.glow_blend_mode = Environment.GLOW_BLEND_MODE_MIX; env.glow_mix = 0.04
	var w := WorldEnvironment.new(); w.environment = env; var ca := CameraAttributesPhysical.new(); ca.exposure_aperture = 4.0; ca.exposure_shutter_speed = 60.0; ca.exposure_sensitivity = float(opt.get("iso", "28.8")) * (1.0 if night < 0.5 else 24.0); ca.frustum_far = 4000.0; w.camera_attributes = ca; env.background_intensity = 4000.0 if night < 0.5 else 12.0; add_child(w)
	get_viewport().msaa_3d = Viewport.MSAA_4X; get_viewport().use_taa = true; get_viewport().mesh_lod_threshold = 0.0
	var su: PackedStringArray = String(opt.get("sun", "210,42,3")).split(","); var az := deg_to_rad(float(su[0])); var el := deg_to_rad(float(su[1]))
	if night < 0.5 and float(su[2]) > 0.0:
		var sun := DirectionalLight3D.new(); sun.light_intensity_lux = float(su[2]) * 4000.0; sun.light_color = Color(1.0, 0.95, 0.88); sun.shadow_enabled = true; sun.light_angular_distance = 0.53; sun.directional_shadow_max_distance = 60.0; sun.directional_shadow_split_1 = 0.12; sun.directional_shadow_split_2 = 0.3; sun.shadow_bias = 0.05; sun.shadow_normal_bias = 0.8; sun.shadow_blur = 0.42; sun.sky_mode = DirectionalLight3D.SKY_MODE_LIGHT_ONLY; add_child(sun)
		sun.look_at_from_position(Vector3.ZERO, -Vector3(sin(az) * cos(el), sin(el), -cos(az) * cos(el)))
	if night >= 0.5:
		for i in 6: var l := SpotLight3D.new(); l.position = Vector3(5.5 if i % 2 else -5.5, 8.5, 4.0 - 14.0 * i); l.rotation.x = -PI / 2; l.spot_range = 22.0; l.spot_angle = 68.0; l.light_color = Color(1.0, 0.86, 0.68); l.light_intensity_lumens = 14000.0; l.shadow_enabled = i < 2; add_child(l)
	var g := MeshInstance3D.new(); var pm := PlaneMesh.new(); pm.size = Vector2(400, 400); g.mesh = pm; var m := StandardMaterial3D.new(); m.albedo_color = Color(0.13, 0.128, 0.122).linear_to_srgb(); m.roughness = 0.9 if not st.has("wetness") else 0.18; var no := NoiseTexture2D.new(); no.seamless = true; no.width = 512; no.height = 512; var fn := FastNoiseLite.new(); fn.frequency = 0.05; fn.fractal_octaves = 5; no.noise = fn; var ramp := Gradient.new(); ramp.set_color(0, Color(0.72, 0.72, 0.72)); ramp.set_color(1, Color(1, 1, 1)); no.color_ramp = ramp; m.albedo_texture = no; m.uv1_scale = Vector3(130, 130, 1); g.material_override = m; add_child(g)
	var row := String(opt.get("row", "suv,pickup,sedan,hatch,sedan_old,suv_large,estate,van")).split(",", false); var cars := []; var z := {-1: -1.0, 1: 0.0, 0: -13.0}
	var side := [1, -1, 1, -1, 0]
	for i in row.size():
		var c := TrafficCar.new(); c.kinds = PackedStringArray([row[i].get_slice(":", 0)]); var id := int(row[i].get_slice(":", 1)) if ":" in row[i] else i * 13 + 4; var s: int = side[i % 5]; add_child(c)
		var len_: float = c._now.info.L; c.position = Vector3([-3.7, 0.4, 3.5][s + 1], 0, z[s] - len_ * 0.5 + 2.3); if s < 0: c.rotation.y = PI
		z[s] -= len_ + (1.1 if s else 9.0); cars.append([c, id, s == 0]); if opt.has("lod"): c.set_lod(int(opt.lod))
	var cam := Camera3D.new(); cam.keep_aspect = Camera3D.KEEP_WIDTH; cam.near = 0.05; add_child(cam); cam.current = true
	if opt.has("sheet"): await _sheet(cam, cars, night); return
	for s: String in String(opt.get("shots", "chase")).split(","):
		var c: Array = SHOTS.get(s, SHOTS.chase); cam.fov = c[2]; cam.look_at_from_position(c[0], c[1])
		if opt.has("at"): cam.fov = float(opt.get("fov", "40")); cam.look_at_from_position(_v(opt.at), _v(opt.to))
		for i in int(opt.get("frames", "16")):
			for o: Array in cars:
				var d := {"id": o[1], "seed": o[1], "speed": 9.0 if o[2] else 0.0, "night": night if o[2] else 0.0, "wetness": st.get("wetness", 0.0)}
				if o[2]: d.brake = st.get("brake", 0.0)
				if st.has("dirt"): d.dirt = st.dirt
				o[0].drive(d, 1.0 / 30.0)
			await RenderingServer.frame_post_draw
		get_viewport().get_texture().get_image().save_jpg("%s_%s.jpg" % [opt.out, s], 0.92); print("VIEW ", s)
	get_tree().quit()
## --sheet: every car of the row alone, tail and nose from 6 m, tail from 25 m, side from 6 m (all with the chase camera's lens), four pictures side by side per kind.
func _sheet(cam: Camera3D, cars: Array, night: float) -> void:
	for o: Array in cars: o[0].hide()
	cam.fov = 58.0 if not opt.has("fov") else float(opt.fov)
	for o: Array in cars:
		var c: TrafficCar = o[0]; c.show(); c.position = Vector3.ZERO; c.rotation = Vector3.ZERO; var out: Image = null; var l: float = c._now.info.L * 0.5
		for v: Array in [[24.0, 6.0], [205.0, 6.0], [90.0, 6.0], [15.0, 25.0]]:
			var a := deg_to_rad(v[0]); var d := Vector3(sin(a), 0, cos(a)); var gap: float = v[1] + absf(d.z) * l * 0.6; cam.look_at_from_position(d * gap + Vector3(0, 1.75, 0), Vector3(0, 0.75, 0))
			for i in int(opt.get("frames", "10")):
				var q := {"id": o[1], "seed": o[1], "speed": 0.0, "night": night}; if night > 0.5: q.brake = 0.0
				c.drive(q, 1.0 / 30.0); await RenderingServer.frame_post_draw
			var im := get_viewport().get_texture().get_image(); im.convert(Image.FORMAT_RGB8); var w := im.get_width(); var h := im.get_height(); if out == null: out = Image.create(w * 2, h * 2, false, Image.FORMAT_RGB8)
			var n := [24.0, 205.0, 90.0, 15.0].find(v[0]); out.blit_rect(im, Rect2i(0, 0, w, h), Vector2i(w * (n % 2), h * (n / 2)))
		out.save_jpg("%s_%s.jpg" % [opt.out, c._now.root.name], 0.9); c.hide(); print("VIEW ", c._now.root.name)
	get_tree().quit()
func _v(s: String) -> Vector3: var p := s.split(","); return Vector3(float(p[0]), float(p[1]), float(p[2]))
