extends Node3D
## Test stage for the vehicles: a sky photograph, a sun, a road, a fixed camera. Same numbers as test/reference.py, which draws the Cycles picture.
## godot --path Runtime/app res://vehicle/view.tscn -- --out=/abs/x --shots=chase,rear,... --hdri=/abs/a.hdr [--sun=az,el,power] [--set=wet:1,speed:20] [--lod=1] [--kind=traffic/sedan] [--beside=sedan,suv:p,...]: traffic ahead, two lanes, one every 5 m; :p is parked at the right [--street[=metres]]: houses, trees, pavements and the app's kind of travelling probes, moved back by so many metres (without --hdri a plain sky) [--taa]: as the app, 0.67 of the size and FSR 2 [--quick]: no multisampling [--lite]: one probe, small sky, no occlusion, no glow, for a crowded machine [--ssr=old]: reflections from the screen on the car too [--neon]: coloured sign lamps on both sides
const SHOTS := {"chase": [Vector3(0, 1.75, 6.6), Vector3(0, 0.95, -3.0), 54.0], "chase34": [Vector3(3.3, 1.5, 5.6), Vector3(0, 0.62, -0.1), 40.0], "rear": [Vector3(0.9, 0.95, 4.2), Vector3(0.1, 0.72, 1.0), 38.0],
	"wheel": [Vector3(2.9, 0.75, 2.6), Vector3(0.75, 0.42, 1.15), 30.0], "side": [Vector3(7.2, 1.15, 0.2), Vector3(0, 0.62, 0.05), 38.0], "front": [Vector3(2.6, 1.05, -5.2), Vector3(0, 0.55, -0.6), 38.0], "lid": [Vector3(0.35, 1.5, 3.9), Vector3(0.1, 0.8, 1.8), 34.0], "pipes": [Vector3(0.25, 0.62, 3.6), Vector3(0.0, 0.3, 2.3), 26.0], "haunch": [Vector3(1.7, 1.5, 4.2), Vector3(0.8, 0.75, 1.3), 30.0], "back": [Vector3(0, 1.0, 5.0), Vector3(0, 0.6, 0), 30.0], "nose": [Vector3(0, 1.0, -6.6), Vector3(0, 0.5, 0), 26.0], "left": [Vector3(-7.2, 1.15, 0.2), Vector3(0, 0.62, 0.05), 38.0], "far": [Vector3(6.0, 2.6, 26.0), Vector3(0, 0.6, 0), 30.0]}
var opt := {}
func _ready() -> void:
	for a in OS.get_cmdline_user_args(): opt[a.trim_prefix("--").get_slice("=", 0)] = a.get_slice("=", 1)
	var env := Environment.new(); var sky := Sky.new(); 
	if opt.has("hdri"): var pan := PanoramaSkyMaterial.new(); pan.panorama = ImageTexture.create_from_image(Image.load_from_file(opt.hdri)); pan.energy_multiplier = float(opt.get("skygain", "1")); sky.sky_material = pan
	else:
		var ps := ProceduralSkyMaterial.new(); ps.sky_top_color = Color(0.24, 0.42, 0.70); ps.sky_horizon_color = Color(0.74, 0.85, 0.95); ps.ground_horizon_color = Color(0.45, 0.45, 0.44); ps.ground_bottom_color = Color(0.2, 0.2, 0.2); ps.energy_multiplier = float(opt.get("skygain", "1")); ps.sun_angle_max = 0.0; sky.sky_material = ps
	sky.radiance_size = Sky.RADIANCE_SIZE_128 if opt.has("lite") else Sky.RADIANCE_SIZE_512; sky.process_mode = Sky.PROCESS_MODE_QUALITY
	env.background_mode = Environment.BG_SKY; env.sky = sky; env.ambient_light_source = Environment.AMBIENT_SOURCE_SKY; env.reflected_light_source = Environment.REFLECTION_SOURCE_SKY; env.tonemap_mode = Environment.TONE_MAPPER_AGX; env.tonemap_exposure = float(opt.get("exposure", "1"))
	env.ssao_enabled = true; env.ssao_radius = 0.6; env.ssao_intensity = 1.5; env.ssr_enabled = true; env.ssr_max_steps = 48; env.ssil_enabled = false; env.glow_enabled = true; env.glow_intensity = 0.35; env.glow_hdr_threshold = 1.4; env.glow_blend_mode = Environment.GLOW_BLEND_MODE_MIX; env.glow_mix = 0.04
	if opt.has("lite"): env.ssao_enabled = false; env.glow_enabled = false
	var w := WorldEnvironment.new(); w.environment = env; var physical := bool(ProjectSettings.get_setting("rendering/lights_and_shadows/use_physical_light_units"))
	if physical:                   # one unit of the sky photograph is 4000 cd/m2 and is drawn as 1
		var ca := CameraAttributesPhysical.new(); ca.exposure_aperture = 4.0; ca.exposure_shutter_speed = 60.0; ca.exposure_sensitivity = 28.8; ca.frustum_far = 4000.0; w.camera_attributes = ca; env.background_intensity = 4000.0
	add_child(w); 
	if opt.has("taa"): get_viewport().scaling_3d_mode = Viewport.SCALING_3D_MODE_FSR2; get_viewport().scaling_3d_scale = 0.67
	else: get_viewport().msaa_3d = Viewport.MSAA_DISABLED if opt.has("quick") else Viewport.MSAA_4X; get_viewport().use_taa = not opt.has("lite")
	RenderingServer.environment_set_ssr_half_size(true); w.compositor = Compositor.new()
	get_viewport().mesh_lod_threshold = 0.0
	var su: PackedStringArray = String(opt.get("sun", "40,35,3")).split(","); var az := deg_to_rad(float(su[0])); var el := deg_to_rad(float(su[1]))
	var sun_: DirectionalLight3D; var sun_power := 0.0
	if float(su[2]) > 0.0:
		var sun := DirectionalLight3D.new(); sun_ = sun; sun.light_energy = float(su[2]) / PI; if physical: sun.light_energy = 1.0; sun.light_intensity_lux = float(su[2]) * 4000.0
		sun.light_color = Color(1.0, 0.97, 0.93).linear_to_srgb(); sun.shadow_enabled = true; sun.light_angular_distance = 0.53; sun.directional_shadow_max_distance = 220.0; sun.directional_shadow_split_1 = 12.0 / 220.0; sun.directional_shadow_split_2 = 38.0 / 220.0; sun.directional_shadow_split_3 = 0.5; sun.directional_shadow_blend_splits = true; sun.shadow_blur = 0.42; sun.shadow_bias = 0.05; sun.shadow_normal_bias = 0.8; sun.sky_mode = DirectionalLight3D.SKY_MODE_LIGHT_ONLY; add_child(sun); sun_power = sun.light_energy
		sun.look_at_from_position(Vector3.ZERO, -Vector3(sin(az) * cos(el), sin(el), -cos(az) * cos(el)))
	var g := MeshInstance3D.new(); var pm := PlaneMesh.new(); pm.size = Vector2(400, 400); g.mesh = pm; var m := StandardMaterial3D.new(); m.albedo_color = Color(0.10, 0.10, 0.10).linear_to_srgb(); m.roughness = 0.85 if float(opt.get("road", "0")) == 0.0 else 0.12; g.material_override = m; add_child(g)
	var car: Node3D = (load("res://vehicle/%s.tscn" % opt.get("kind", "car")) as PackedScene).instantiate(); if "probe" in car: car.probe = opt.has("probe")
	add_child(car); if car is PorscheCar and opt.get("ssr", "") != "old": car.no_ssr(w.compositor)
	if opt.has("street"): _street(float(opt.street) if opt.street else 0.0)
	if opt.has("neon"):
		for i in 14: var o := OmniLight3D.new(); o.position = Vector3(-7.0 if i % 2 else 7.0, 2.6 + (i % 3), 6.0 - 2.2 * i); o.light_color = [Color(1, 0.05, 0.5), Color(0.1, 1, 0.2), Color(0.2, 0.4, 1)][i % 3]; o.omni_range = 14.0; o.light_intensity_lumens = 9000.0; add_child(o)
	var others := []; var row := String(opt.get("beside", "")).split(",", false)
	for i in row.size():
		var c: Node3D = (load("res://vehicle/traffic/%s.tscn" % row[i].get_slice(":", 0)) as PackedScene).instantiate(); var still := row[i].ends_with(":p"); add_child(c); c.position = Vector3(6.4 if still else [-3.5, 0.0, 3.3][i % 3], 0, 0.5 - 5.0 * i); others.append([c, i * 31 + 5, still])
	if opt.has("lod"): car.set_lod(int(opt.lod))
	if opt.has("only"):            # one material class alone, to find a fault
		for q: MeshInstance3D in car.find_children("*_Mesh*", "MeshInstance3D", true, false):
			var a := ArrayMesh.new(); for i in q.mesh.get_surface_count():
				if String(q.mesh.surface_get_material(i).resource_name).get_slice("|", 0) == opt.only: a.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, q.mesh.surface_get_arrays(i)); a.surface_set_material(a.get_surface_count() - 1, q.get_surface_override_material(i))
			for i in q.mesh.get_surface_count(): q.set_surface_override_material(i, null)
			q.mesh = a
	var st := {"speed": 0.0}
	for kv in String(opt.get("set", "")).split(",", false): st[kv.get_slice(":", 0)] = float(kv.get_slice(":", 1))
	var cam := Camera3D.new(); cam.keep_aspect = Camera3D.KEEP_WIDTH; cam.near = 0.05; add_child(cam); cam.current = true
	var plain := st.duplicate(); var at := 0
	for take: String in String(opt.get("shots", "chase")).split(","):          # chase/wetness:1/rain:0.6 : a shot with its own state; _sun and _sky dim the day, _gain is the camera's sensitivity, _own_body:0 puts reflections back that shine through the car, _az and _el turn the sun (azimuth from straight ahead to the right)
		var s := take.get_slice("/", 0); st = plain.duplicate()
		for kv in take.split("/").slice(1): st[kv.get_slice(":", 0)] = float(kv.get_slice(":", 1))
		if sun_: sun_.light_energy = sun_power * float(st.get("_sun", 1.0)); sun_.visible = sun_.light_energy > 0.0
		if sun_ and (st.has("_az") or st.has("_el")): var a2 := deg_to_rad(float(st.get("_az", su[0]))); var e2 := deg_to_rad(float(st.get("_el", su[1]))); sun_.look_at_from_position(Vector3.ZERO, -Vector3(sin(a2) * cos(e2), sin(e2), -cos(a2) * cos(e2)))
		if physical: env.background_intensity = 4000.0 * float(st.get("_sky", 1.0)); (w.camera_attributes as CameraAttributesPhysical).exposure_sensitivity = 28.8 * float(st.get("_gain", 1.0))
		for q: ReflectionProbe in find_children("*", "ReflectionProbe", true, false): q.position.y += 0.002          # moved: drawn anew in this light
		env.ssr_enabled = float(st.get("_ssr", 1.0)) > 0.0
		if car is PorscheCar:
			_debug(car, int(st.get("_debug", 0)))
			for q: ShaderMaterial in car._mats:
				for k in ["coat", "coat_soft", "own_body"]: if st.has("_" + k): q.set_shader_parameter(k, st["_" + k])
		var c: Array = SHOTS[s]; cam.fov = c[2]; cam.look_at_from_position(c[0], c[1])
		for i in int(opt.get("frames", "14")):
			car.drive(st, 1.0 / 30.0)
			for o: Array in others: o[0].drive({"id": o[1], "seed": o[1], "speed": 0.0} if o[2] else {"id": o[1], "seed": o[1], "speed": 12.0, "brake": 0.0, "night": st.get("night", 0.0)}, 1.0 / 30.0)
			await RenderingServer.frame_post_draw
		get_viewport().get_texture().get_image().save_png("%s_%d_%s.png" % [opt.out, at, s]); print("VIEW ", take, " ", Time.get_ticks_msec() / 1000, " s"); at += 1
	get_tree().quit()

## haunch/_debug:1 zebra: stripes by the direction in which a panel mirrors, the car makers' test of its shape. haunch/_debug:2: what the lacquer alone reflects, at full strength.
var _plain: Shader
func _debug(car: PorscheCar, what: int) -> void:
	for q: ShaderMaterial in car._mats:
		if q.get_shader_parameter("kind") != 1: continue
		if _plain == null: _plain = q.shader
		if what == 0: q.shader = _plain; continue
		var sh := Shader.new(); var code := _plain.code.replace("void fragment() {", "void fragment() { vec3 gn = normalize(NORMAL);").replace("\"surface.gdshaderinc\"", "\"res://vehicle/shaders/surface.gdshaderinc\""); var k := code.rfind("}")
		sh.code = code.substr(0, k) + ("vec3 q = mat3(INV_VIEW_MATRIX) * reflect(-VIEW, gn); ALBEDO = vec3(0.0); SPECULAR = 0.0; METALLIC = 0.0; CLEARCOAT = 0.0; EMISSION = vec3(3000.0 * smoothstep(0.45, 0.55, abs(fract(q.y * 14.0) * 2.0 - 1.0)));" if what == 1 else "ALBEDO = vec3(0.0); SPECULAR = 0.0; METALLIC = 0.0; CLEARCOAT = 8.0; EMISSION = vec3(0.0);") + code.substr(k)
		q.shader = sh

## A street to be mirrored: fronts with windows, trees, pavements, lane lines, a post every 20 m, and probes like those of P992StreetProbes.
func _street(back: float) -> void:
	var r := RandomNumberGenerator.new(); r.seed = 7; var st := Node3D.new(); add_child(st)
	var wall := Shader.new(); wall.code = """shader_type spatial; uniform vec3 tint = vec3(0.7); varying vec3 p; varying vec3 n; void vertex() { p = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz; n = NORMAL; }
void fragment() { float u = abs(n.x) > 0.5 ? p.z : p.x; vec2 c = vec2(u / 3.2, p.y / 3.4); vec2 f = fract(c); float in_ = step(0.18, f.x) * step(f.x, 0.82) * step(0.28, f.y) * step(f.y, 0.86) * step(abs(n.y), 0.5);
	ALBEDO = mix(tint, vec3(0.03, 0.04, 0.05), in_) * (p.y < 0.5 ? 0.6 : 1.0); ROUGHNESS = mix(0.9, 0.12, in_); METALLIC = 0.0; }"""
	var box := func(at: Vector3, size: Vector3, m: Material) -> void: var q := MeshInstance3D.new(); var b := BoxMesh.new(); b.size = size; b.material = m; q.mesh = b; q.position = at; st.add_child(q)
	var plain := func(c: Color, rough := 0.9) -> StandardMaterial3D: var m := StandardMaterial3D.new(); m.albedo_color = c; m.roughness = rough; return m
	var white: Material = plain.call(Color(0.75, 0.75, 0.72)); var pave: Material = plain.call(Color(0.62, 0.52, 0.47)); var bark: Material = plain.call(Color(0.35, 0.3, 0.25)); var leaf: Material = plain.call(Color(0.16, 0.26, 0.09)); var dark: Material = plain.call(Color(0.08, 0.08, 0.08), 0.4)
	for side: float in [-1.0, 1.0]:
		box.call(Vector3(side * 9.0, 0.07, back - 80.0), Vector3(5.0, 0.14, 320.0), pave); var z := 90.0
		while z > -220.0:
			var len_ := r.randf_range(12.0, 26.0); var h := r.randf_range(7.0, 17.0) if r.randf() > 0.12 else r.randf_range(25.0, 60.0); var m := ShaderMaterial.new(); m.shader = wall; var c := Color.from_hsv(r.randf_range(0.02, 0.6), r.randf_range(0.05, 0.4), r.randf_range(0.55, 0.92)).srgb_to_linear(); m.set_shader_parameter("tint", Vector3(c.r, c.g, c.b))
			box.call(Vector3(side * 17.5, h / 2, back + z - len_ / 2), Vector3(12.0, h, len_ - 0.6), m); z -= len_ + (r.randf_range(3.0, 9.0) if r.randf() > 0.6 else 0.0)
		for i in 26:
			var tz := back + 85.0 - i * 11.0 + r.randf_range(-2, 2); box.call(Vector3(side * 8.0, 2.8, tz), Vector3(0.26, 5.6, 0.26), bark); var q := MeshInstance3D.new(); var sp := SphereMesh.new(); sp.radius = 2.1; sp.height = 2.8; sp.material = leaf; q.mesh = sp; q.position = Vector3(side * 8.0, 6.3, tz); st.add_child(q)
			if i % 2: box.call(Vector3(side * 6.8, 2.2, tz + 5.0), Vector3(0.12, 4.4, 0.12), dark)
	for i in 70: box.call(Vector3(-1.75, 0.004, fposmod(back, 9.0) + 80.0 - i * 9.0), Vector3(0.12, 0.008, 3.0), white)
	for x: float in [-6.2, 5.4]: box.call(Vector3(x, 0.004, back - 80.0), Vector3(0.12, 0.008, 320.0), white)
	for i in ([1] if opt.has("lite") else [0, 1, 2]):
		var p := ReflectionProbe.new(); p.size = Vector3(64, 110, 54); p.blend_distance = 9.0; p.max_distance = 220.0; p.box_projection = true; p.cull_mask = 0xFFFFF & ~2; p.enable_shadows = true; p.ambient_mode = ReflectionProbe.AMBIENT_ENVIRONMENT; p.update_mode = ReflectionProbe.UPDATE_ONCE; p.position = Vector3(0, 4, fposmod(back, 30.0) + 30.0 - i * 30.0); add_child(p)
