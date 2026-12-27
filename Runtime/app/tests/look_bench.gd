extends Node3D
## Small stage for what is seen right behind the Porsche: light bar, spray, rain. The app's own car, fall pass, chase lens, tone curve and glow, on a plain road; no city (needs 1.5 GB instead of 11).
## Tools/draw --path Runtime/app --resolution 1280x720 res://tests/look_bench.tscn -- --out=/abs/x "--shots=night,brake/night:1/brake:1,rain/night:1/wet:1/rain:0.8/speed:25/behind:1"
## Each shot: a name and its own state. night 0..1, wet, rain, speed m/s, brake, ev (exposure value of the camera), behind:1 a car with head lamps follows 14 m behind the camera, near:1 looks closely at the tail.
class Rig extends Node:
	var world_env: WorldEnvironment; var night := 0.0; var ev := 13.5; var lens: Object = null; var lamps: Variant = null; var physical := true; var sun_dir := Vector3(0.3, 0.6, 0.5)
	func kcd_to_picture() -> float: return 1000.0 / (1.2 * pow(2.0, ev))
var car: Node3D; var rig := Rig.new(); var fall: Fall; var opt := {}; var _traffic := {}
func _ready() -> void:
	for a in OS.get_cmdline_user_args(): opt[a.trim_prefix("--").get_slice("=", 0)] = a.substr(a.find("=") + 1)
	var vp := get_viewport(); vp.scaling_3d_mode = Viewport.SCALING_3D_MODE_FSR2; vp.scaling_3d_scale = 0.67; vp.mesh_lod_threshold = 0.0
	var we := WorldEnvironment.new(); var env: Environment = Environment.new(); we.environment = env
	env.background_mode = Environment.BG_SKY; env.sky = Sky.new(); var ps := ProceduralSkyMaterial.new(); env.sky.sky_material = ps; env.sky.radiance_size = Sky.RADIANCE_SIZE_128; env.ambient_light_source = Environment.AMBIENT_SOURCE_SKY; env.reflected_light_source = Environment.REFLECTION_SOURCE_SKY
	ps.sky_top_color = Color(0.45, 0.5, 0.58); ps.sky_horizon_color = Color(0.75, 0.78, 0.8); ps.ground_horizon_color = Color(0.5, 0.5, 0.5); ps.ground_bottom_color = Color(0.2, 0.2, 0.2); ps.sun_angle_max = 0.0
	env.tonemap_mode = Environment.TONE_MAPPER_AGX; env.glow_enabled = true; env.glow_blend_mode = Environment.GLOW_BLEND_MODE_MIX; env.glow_bloom = 1.0; env.glow_intensity = 1.0; env.glow_normalized = true; env.glow_hdr_luminance_cap = 16.0
	for i in 7: env.set("glow_levels/%d" % (i + 1), [0.0, 0.6, 0.8, 1.0, 1.0, 0.8, 0.6][i])
	env.ssr_enabled = true; env.ssr_max_steps = 48; RenderingServer.environment_set_ssr_half_size(true)
	var ca := CameraAttributesPhysical.new(); ca.exposure_aperture = 4.0; ca.exposure_shutter_speed = 60.0; ca.frustum_far = 4000.0; we.camera_attributes = ca; we.compositor = Compositor.new(); add_child(we); rig.world_env = we; add_child(rig)
	var road := MeshInstance3D.new(); var pm := PlaneMesh.new(); pm.size = Vector2(300, 300); road.mesh = pm; var rm := StandardMaterial3D.new(); road.material_override = rm; add_child(road)
	var sun := DirectionalLight3D.new(); sun.rotation_degrees = Vector3(-38, 40, 0); sun.shadow_enabled = true; add_child(sun)
	var posts := []
	for i in 6: var o := OmniLight3D.new(); o.position = Vector3(-7.0 if i % 2 else 7.0, 5.5, 4.0 - 9.0 * i); o.omni_range = 22.0; o.light_color = Color(1.0, 0.82, 0.62); o.light_intensity_lumens = 9000.0; add_child(o); posts.append(o)
	car = (load("res://vehicle/car.tscn") as PackedScene).instantiate(); add_child(car); if car.has_method("no_ssr"): car.no_ssr(we.compositor)
	var cam := Camera3D.new(); cam.keep_aspect = Camera3D.KEEP_WIDTH; cam.near = 0.15; cam.far = 3000.0; add_child(cam); cam.current = true
	fall = Fall.new(); add_child(fall); var n := 0
	for take: String in String(opt.shots).split(","):
		var st := {"night": 0.0, "wet": 0.0, "rain": 0.0, "speed": 0.0, "brake": 0.0, "ev": -1.0, "near": 0.0, "behind": 0.0}
		for kv in take.split("/").slice(1): st[kv.get_slice(":", 0)] = float(kv.get_slice(":", 1))
		var dark: bool = st.night > 0.5; rig.night = st.night; rig.ev = st.ev if st.ev >= 0.0 else 4.0 if dark else 12.2 if st.rain > 0.0 else 14.0; ca.exposure_sensitivity = 100.0 * 16.0 * 60.0 / pow(2.0, rig.ev)
		env.background_energy_multiplier = 1.0; env.background_intensity = 0.6 if dark else 3500.0 if st.rain > 0.0 else 7000.0; sun.visible = not dark and st.rain <= 0.0; sun.light_intensity_lux = 70000.0
		env.tonemap_agx_contrast = 1.25 if dark else 1.45; env.tonemap_agx_white = 16.29 if dark else 6.0; env.glow_mix = 0.05 if dark else 0.02
		for o: OmniLight3D in posts: o.visible = dark
		rm.albedo_color = Color(0.09, 0.09, 0.09).lerp(Color(0.04, 0.04, 0.04), st.wet).linear_to_srgb(); rm.roughness = lerpf(0.9, 0.2, st.wet)
		if st.behind > 0.0 and _traffic.is_empty():
			var b := Node3D.new(); b.position = Vector3(-0.4, 0, 20.0); add_child(b); _traffic[1] = b
			for x: float in [-0.7, 0.7]: var s := SpotLight3D.new(); s.position = Vector3(x, 0.7, -2.2); s.spot_angle = 40.0; s.spot_range = 60.0; s.light_intensity_lumens = 30000.0; b.add_child(s)
		cam.fov = 28.0 if st.near > 0.0 else 54.0 + 6.0 * clampf(st.speed / 45.0, 0.0, 1.0); cam.look_at_from_position(Vector3(0.0, 1.25, 5.6) if st.near > 0.0 else Vector3(0.0, 1.75, 6.6), Vector3(0, 0.72, 0.9) if st.near > 0.0 else Vector3(0, 0.95, -3.0))
		if "eye" in car: car.eye = rig.kcd_to_picture() / 1000.0
		var go := Vector3(0, 0, -st.speed); var at := Vector3.ZERO; var w := {"rain": st.rain, "wetness": st.wet, "wind_x": 1.5, "wind_z": 0.5, "gust": 3.0, "temperature": 26.0, "cloud": 0.9 if st.rain > 0.0 else 0.1}
		var white := Color(1, 1, 1) * (rig.kcd_to_picture() * (0.004 if dark else 3.5 if st.rain > 0.0 else 7.0))
		for i in int(opt.get("frames", "20")):
			var dt := 1.0 / 30.0; at += go * dt; car.drive({"speed": st.speed, "brake": st.brake, "night": st.night, "wetness": st.wet, "rain": st.rain, "lights": dark}, dt)
			for o: Node3D in [car] + _traffic.values(): if fall._was.has(o.get_instance_id()): fall._was[o.get_instance_id()] = [o.global_position - go * dt, go]          # the stage stands still: told as if it moved
			fall.follow(cam, at + cam.position, go, w, white, dt); await RenderingServer.frame_post_draw
		vp.get_texture().get_image().save_png("%s_%d_%s.png" % [opt.out, n, take.get_slice("/", 0)]); print("LOOK ", take, " ", fall.numbers, " ", Time.get_ticks_msec() / 1000, " s"); n += 1
	get_tree().quit()
