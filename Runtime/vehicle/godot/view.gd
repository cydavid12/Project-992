extends Node3D
## Test stage for the vehicles: a sky photograph, a sun, a road, a fixed camera. Same numbers as test/reference.py, which draws the Cycles picture.
## godot --path Runtime/app res://vehicle/view.tscn -- --out=/abs/x --shots=chase,rear,... --hdri=/abs/a.hdr [--sun=az,el,power] [--set=wet:1,speed:20] [--lod=1] [--kind=traffic/sedan] [--beside=sedan,suv:p,...]: traffic ahead, two lanes, one every 5 m; :p is parked at the right [--neon]: coloured sign lamps on both sides
const SHOTS := {"chase": [Vector3(0, 1.75, 6.6), Vector3(0, 0.95, -3.0), 54.0], "chase34": [Vector3(3.3, 1.5, 5.6), Vector3(0, 0.62, -0.1), 40.0], "rear": [Vector3(0.9, 0.95, 4.2), Vector3(0.1, 0.72, 1.0), 38.0],
	"wheel": [Vector3(2.9, 0.75, 2.6), Vector3(0.75, 0.42, 1.15), 30.0], "side": [Vector3(7.2, 1.15, 0.2), Vector3(0, 0.62, 0.05), 38.0], "front": [Vector3(2.6, 1.05, -5.2), Vector3(0, 0.55, -0.6), 38.0], "far": [Vector3(6.0, 2.6, 26.0), Vector3(0, 0.6, 0), 30.0]}
var opt := {}
func _ready() -> void:
	for a in OS.get_cmdline_user_args(): opt[a.trim_prefix("--").get_slice("=", 0)] = a.get_slice("=", 1)
	var env := Environment.new(); var sky := Sky.new(); var pan := PanoramaSkyMaterial.new(); pan.panorama = ImageTexture.create_from_image(Image.load_from_file(opt.hdri)); pan.energy_multiplier = float(opt.get("skygain", "1")); sky.sky_material = pan; sky.radiance_size = Sky.RADIANCE_SIZE_512; sky.process_mode = Sky.PROCESS_MODE_QUALITY
	env.background_mode = Environment.BG_SKY; env.sky = sky; env.ambient_light_source = Environment.AMBIENT_SOURCE_SKY; env.reflected_light_source = Environment.REFLECTION_SOURCE_SKY; env.tonemap_mode = Environment.TONE_MAPPER_AGX; env.tonemap_exposure = float(opt.get("exposure", "1"))
	env.ssao_enabled = true; env.ssao_radius = 0.6; env.ssao_intensity = 1.5; env.ssr_enabled = true; env.ssr_max_steps = 48; env.ssil_enabled = false; env.glow_enabled = true; env.glow_intensity = 0.35; env.glow_hdr_threshold = 1.4; env.glow_blend_mode = Environment.GLOW_BLEND_MODE_MIX; env.glow_mix = 0.04
	var w := WorldEnvironment.new(); w.environment = env; var physical := bool(ProjectSettings.get_setting("rendering/lights_and_shadows/use_physical_light_units"))
	if physical:                   # one unit of the sky photograph is 4000 cd/m2 and is drawn as 1
		var ca := CameraAttributesPhysical.new(); ca.exposure_aperture = 4.0; ca.exposure_shutter_speed = 60.0; ca.exposure_sensitivity = 28.8; ca.frustum_far = 4000.0; w.camera_attributes = ca; env.background_intensity = 4000.0
	add_child(w); get_viewport().msaa_3d = Viewport.MSAA_4X; get_viewport().use_taa = true; get_viewport().mesh_lod_threshold = 0.0
	var su: PackedStringArray = String(opt.get("sun", "40,35,3")).split(","); var az := deg_to_rad(float(su[0])); var el := deg_to_rad(float(su[1]))
	if float(su[2]) > 0.0:
		var sun := DirectionalLight3D.new(); sun.light_energy = float(su[2]) / PI; if physical: sun.light_energy = 1.0; sun.light_intensity_lux = float(su[2]) * 4000.0
		sun.light_color = Color(1.0, 0.97, 0.93).linear_to_srgb(); sun.shadow_enabled = true; sun.light_angular_distance = 0.53; sun.directional_shadow_max_distance = 40.0; sun.directional_shadow_split_1 = 0.2; sun.shadow_bias = 0.03; sun.shadow_normal_bias = 0.8; sun.sky_mode = DirectionalLight3D.SKY_MODE_LIGHT_ONLY; add_child(sun)
		sun.look_at_from_position(Vector3.ZERO, -Vector3(sin(az) * cos(el), sin(el), -cos(az) * cos(el)))
	var g := MeshInstance3D.new(); var pm := PlaneMesh.new(); pm.size = Vector2(400, 400); g.mesh = pm; var m := StandardMaterial3D.new(); m.albedo_color = Color(0.10, 0.10, 0.10).linear_to_srgb(); m.roughness = 0.85 if float(opt.get("road", "0")) == 0.0 else 0.12; g.material_override = m; add_child(g)
	var car: Node3D = (load("res://vehicle/%s.tscn" % opt.get("kind", "car")) as PackedScene).instantiate(); if "probe" in car: car.probe = opt.has("probe")
	add_child(car)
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
	for s: String in String(opt.get("shots", "chase")).split(","):
		var c: Array = SHOTS[s]; cam.fov = c[2]; cam.look_at_from_position(c[0], c[1])
		for i in int(opt.get("frames", "14")): 
			car.drive(st, 1.0 / 30.0)
			for o: Array in others: o[0].drive({"id": o[1], "seed": o[1], "speed": 0.0} if o[2] else {"id": o[1], "seed": o[1], "speed": 12.0, "brake": 0.0, "night": st.get("night", 0.0)}, 1.0 / 30.0)
			await RenderingServer.frame_post_draw
		get_viewport().get_texture().get_image().save_png("%s_%s.png" % [opt.out, s]); print("VIEW ", s)
	get_tree().quit()
