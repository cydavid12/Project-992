extends Node3D
## Causeway stand-in, no city. before: a dolphin at the water, hidden by the wall. after: MiamiLife over the same wall, same late-day sky.
## xvfb-run -a -s "-screen 0 1920x1080x24" godot --path Runtime/app --audio-driver Dummy --rendering-driver vulkan --resolution 1920x1080 res://cast/miami_shot.tscn -- --mode=after --out=/abs/a.jpg
func arg(k: String, d := "") -> String:
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--" + k):
			return a.get_slice("=", 1) if "=" in a else "1"
	return d

func _ready() -> void:
	var env := Environment.new()
	var sky := Sky.new()
	var sm := ProceduralSkyMaterial.new()
	sm.sky_top_color = Color(0.28, 0.42, 0.62)
	sm.sky_horizon_color = Color(0.93, 0.58, 0.34)
	sm.ground_horizon_color = Color(0.40, 0.28, 0.20)
	sm.ground_bottom_color = Color(0.07, 0.06, 0.05)
	sm.sun_angle_max = 18.0
	sky.sky_material = sm
	env.background_mode = Environment.BG_SKY
	env.sky = sky
	env.ambient_light_source = Environment.AMBIENT_SOURCE_SKY
	env.tonemap_mode = Environment.TONE_MAPPER_AGX
	env.ssao_enabled = true
	env.ssao_radius = 0.5
	env.ssao_intensity = 0.35 ## a deep wall shadow was crushing the deck to black
	var world := WorldEnvironment.new()
	world.environment = env
	if ProjectSettings.get_setting("rendering/lights_and_shadows/use_physical_light_units"):
		var ca := CameraAttributesPhysical.new()
		ca.exposure_aperture = 4.0
		ca.exposure_shutter_speed = 60.0
		ca.exposure_sensitivity = 28.8
		ca.frustum_far = 8000.0
		world.camera_attributes = ca
		env.background_intensity = 2800.0
	add_child(world)
	var sun := DirectionalLight3D.new()
	sun.light_color = Color(1.0, 0.78, 0.52)
	sun.light_energy = 1.0
	sun.light_intensity_lux = 9000.0
	sun.shadow_enabled = true
	sun.directional_shadow_max_distance = 160.0
	sun.directional_shadow_blend_splits = true
	sun.shadow_bias = 0.04
	sun.light_angular_distance = 0.5
	var el := deg_to_rad(22.0)
	var az := deg_to_rad(-48.0) ## sun over the left shoulder, so the rail's shadow falls on the water, not across the lane
	sun.look_at_from_position(Vector3.ZERO, -Vector3(sin(az) * cos(el), sin(el), -cos(az) * cos(el)))
	add_child(sun)
	_slab(Vector3(-1.5, 0.08, -80.0), Vector3(13.2, 0.16, 180.0), Color(0.20, 0.20, 0.21), 0.88) ## deck
	_slab(Vector3(5.2, 1.3, -110.0), Vector3(0.42, 2.6, 200.0), Color(0.55, 0.52, 0.48), 0.78) ## solid rail, near end beside the camera, same in both pictures
	_slab(Vector3(-7.4, 0.28, -80.0), Vector3(0.35, 0.45, 170.0), Color(0.46, 0.44, 0.40), 0.8)
	var water := _slab(Vector3(80.0, -0.15, -120.0), Vector3(160.0, 0.2, 400.0), Color(0.07, 0.20, 0.28), 0.18)
	(water.material_override as StandardMaterial3D).metallic = 0.06
	for i in 7:
		_slab(Vector3(-1.2, 0.18, -18.0 - float(i) * 14.0), Vector3(0.16, 0.02, 3.2), Color(0.72, 0.68, 0.48), 0.7)
	var cam := Camera3D.new()
	cam.fov = 54.0
	cam.far = 8000.0
	cam.current = true
	add_child(cam)
	cam.look_at_from_position(Vector3(0, 1.5, 6), Vector3(0, 1.35, -36))
	get_viewport().msaa_3d = Viewport.MSAA_4X
	if arg("mode", "before") == "before":
		_slab(Vector3(16.0, 0.35, -60.0), Vector3(0.55, 0.4, 2.2), Color(0.50, 0.56, 0.58), 0.55) ## water-level dolphin, behind the wall
	else:
		var life = preload("res://cast/miami.gd").new()
		add_child(life)
		life.step(0.05, {"hour": 17.0, "rain": 0.7, "state": "storm", "km": 5200.0, "fwd": Vector2(0, -1), "seed": 7}, null, 1.0)
		print("MIAMI life ", life.get_child_count())
	for i in 5:
		await RenderingServer.frame_post_draw
	var img := get_viewport().get_texture().get_image()
	var out := arg("out", "user://miami_shot.jpg")
	img.save_jpg(out, 0.82)
	print("MIAMI shot ", out, " ", img.get_width(), "x", img.get_height())
	get_tree().quit()

func _slab(at: Vector3, size: Vector3, color: Color, rough: float) -> MeshInstance3D:
	var m := MeshInstance3D.new()
	var b := BoxMesh.new()
	b.size = size
	m.mesh = b
	var mat := StandardMaterial3D.new()
	mat.albedo_color = color
	mat.roughness = rough
	m.material_override = mat
	m.position = at
	add_child(m)
	return m
