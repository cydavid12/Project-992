extends SceneTree
## Boxes, a lamp and the sun. `before` is what ships today: lamp bias left at the engine default, sun blur 1.
## A stripe score is printed down the van's rear (smooth paint scores near 0). Debanding is off so the bands stay visible.

var out := ""
var env: Environment
var attr: CameraAttributesPhysical
var cam: Camera3D
var lamp: SpotLight3D
var sun: DirectionalLight3D
var far_posts: Array = []
var face: MeshInstance3D
var post: MeshInstance3D
var bench: MeshInstance3D
var planter: MeshInstance3D
var person: MeshInstance3D

func _init():
	var a := OS.get_cmdline_user_args()
	out = a[0] if a.size() > 0 else "/tmp/gw/ground/Handoff/renders/light"
	DirAccess.make_dir_recursive_absolute(out)
	root.size = Vector2i(1280, 720)
	if "use_debanding" in root: root.use_debanding = false
	root.msaa_3d = Viewport.MSAA_DISABLED
	root.screen_space_aa = Viewport.SCREEN_SPACE_AA_DISABLED
	root.use_taa = false
	var rs := RenderingServer
	rs.positional_soft_shadow_filter_set_quality(rs.SHADOW_QUALITY_SOFT_LOW)   # app balanced: soft 2
	rs.directional_soft_shadow_filter_set_quality(rs.SHADOW_QUALITY_SOFT_LOW)
	rs.directional_shadow_atlas_set_size(1024, false)   # app is 32-bit and larger; 1024 keeps this lavapipe pass short. Normal bias is already in texels.
	rs.environment_set_ssao_quality(rs.ENV_SSAO_QUALITY_LOW, true, 0.5, 2, 50.0, 300.0)
	var probe := SpotLight3D.new(); var sun0 := DirectionalLight3D.new()
	print("NODE_DEFAULT spot bias %.4f normal %.4f blur %.3f size %.4f contact %s" % [probe.shadow_bias, probe.shadow_normal_bias, probe.shadow_blur, probe.light_size, probe.shadow_contact_shadows_allow])
	print("NODE_DEFAULT sun bias %.4f normal %.4f blur %.3f angular %.3f contact %s" % [sun0.shadow_bias, sun0.shadow_normal_bias, sun0.shadow_blur, sun0.light_angular_distance, sun0.shadow_contact_shadows_allow])
	print("RENDER ", RenderingServer.get_current_rendering_method(), " ", RenderingServer.get_video_adapter_name())
	if RenderingServer.get_current_rendering_method() != "forward_plus":
		print("ABORT renderer"); quit(); return
	var bias0 := probe.shadow_bias; var norm0 := probe.shadow_normal_bias
	env = Environment.new()
	env.background_mode = Environment.BG_COLOR
	env.background_color = Color(0.012, 0.014, 0.018)
	env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.ambient_light_color = Color(0.72, 0.78, 0.9)
	env.ambient_light_energy = 1.8
	env.tonemap_mode = Environment.TONE_MAPPER_AGX
	env.tonemap_exposure = 1.0
	env.ssao_enabled = false; env.ssil_enabled = false; env.ssr_enabled = false; env.glow_enabled = false
	attr = CameraAttributesPhysical.new()
	attr.auto_exposure_enabled = false
	attr.exposure_sensitivity = 1600.0
	attr.exposure_shutter_speed = 30.0
	attr.exposure_aperture = 2.8
	var we := WorldEnvironment.new(); we.environment = env; we.camera_attributes = attr; root.add_child(we)
	cam = Camera3D.new(); cam.fov = 38.0; cam.far = 200.0; root.add_child(cam); cam.make_current()
	var yard := Node3D.new(); root.add_child(yard)
	var ground := _box(yard, Vector3(60, 0.08, 60), Vector3(0, -0.04, 0), Color(0.22, 0.22, 0.23), 0.92, 0.0)
	_box(yard, Vector3(1.9, 1.5, 4.4), Vector3(0, 0.75, 0), Color(0.62, 0.64, 0.66), 0.36, 0.55)
	post = _cyl(yard)
	bench = _box(yard, Vector3(1.55, 0.46, 0.48), Vector3(-2.7, 0.23, 0.9), Color(0.42, 0.38, 0.32), 0.75, 0.0)
	planter = _box(yard, Vector3(0.7, 0.62, 0.7), Vector3(2.05, 0.31, 2.45), Color(0.45, 0.4, 0.34), 0.85, 0.0)
	person = _person(yard)
	for z in [-3.0, -10.0, -24.0]: far_posts.append(_box(yard, Vector3(0.4, 1.7, 0.4), Vector3(0.2, 0.85, z), Color(0.55, 0.55, 0.56), 0.6, 0.0))
	face = _box(yard, Vector3(2.4, 1.5, 0.5), Vector3(-1.2, 0.75, -3.2), Color(0.7, 0.7, 0.72), 0.45, 0.2)
	lamp = SpotLight3D.new()
	lamp.spot_range = 42.0; lamp.spot_angle = 72.0; lamp.spot_attenuation = 2.0; lamp.light_size = 0.0; lamp.shadow_blur = 1.4; lamp.shadow_enabled = true
	lamp.light_color = Color(1.0, 0.93, 0.8); lamp.light_intensity_lumens = 16000.0
	lamp.transform = Transform3D(Basis(Vector3.RIGHT, -PI / 2.0), Vector3(0.25, 8.6, 4.15))   # straight down, like a street lamp; the rear is grazed
	root.add_child(lamp)
	sun = DirectionalLight3D.new(); sun.visible = false; sun.shadow_enabled = false; root.add_child(sun)
	ground.visible = true
	# Lamp stripes. SSAO and screen-space contact stay off, so the shadow map is what lands on the paint.
	_far(false)
	cam.fov = 38.0; cam.position = Vector3(1.55, 1.12, 5.55); cam.look_at(Vector3(0.0, 0.65, 1.5))
	var phase := a[1] if a.size() > 1 else "full"
	if phase == "tune":
		await _tune(bias0, norm0)
		print("DONE"); quit(); return
	if phase == "after":
		await _after(bias0, norm0)
		print("DONE"); quit(); return
	if phase == "day":
		await _day()
		print("DONE"); quit(); return
	_slot(1024); lamp.shadow_bias = bias0; lamp.shadow_normal_bias = norm0; lamp.shadow_contact_shadows_allow = false
	var img := await _shot("contact_before_lamp1024.jpg")
	var rear := _luma(img, Vector3(0.05, 0.8, 2.22))
	if rear >= 0.0 and rear < 0.07: attr.exposure_sensitivity *= 4.0; print("EXPOSE up ", attr.exposure_sensitivity); img = await _shot("contact_before_lamp1024.jpg")
	elif rear > 0.88: attr.exposure_sensitivity = maxf(attr.exposure_sensitivity * 0.25, 50.0); print("EXPOSE down ", attr.exposure_sensitivity); img = await _shot("contact_before_lamp1024.jpg")
	_report("before1024", img)
	_slot(512); img = await _shot("contact_before_lamp512.jpg"); _report("before512", img)
	for b in [0.02, 0.4, 1.0]:
		lamp.shadow_bias = b; lamp.shadow_normal_bias = norm0
		img = await _shot("contact_try_512_b%03d.jpg" % int(round(b * 100.0))); _report("b%.2f" % b, img)
	lamp.shadow_bias = bias0
	for nrm in [0.4, 4.0]:
		lamp.shadow_normal_bias = nrm
		img = await _shot("contact_try_512_n%03d.jpg" % int(round(nrm * 100.0))); _report("n%.1f" % nrm, img)
	lamp.shadow_bias = bias0; lamp.shadow_normal_bias = norm0; _slot(256)
	img = await _shot("contact_try_lamp256.jpg"); _report("slot256", img)
	# Sun. blur 1 is today's value (presets never set it). The second frame is the sharper candidate.
	lamp.visible = false; _far(true); env.ambient_light_energy = 7000.0; env.ambient_light_color = Color(0.85, 0.9, 1.0)
	attr.exposure_sensitivity = 100.0; attr.exposure_shutter_speed = 250.0; attr.exposure_aperture = 8.0
	sun.visible = true; sun.shadow_enabled = true; sun.light_angular_distance = 0.53
	sun.shadow_blur = 1.0; sun.shadow_bias = 0.04; sun.shadow_normal_bias = 1.2; sun.shadow_contact_shadows_allow = true
	sun.light_intensity_lux = 80000.0; sun.light_color = Color(1, 1, 1)
	sun.directional_shadow_mode = DirectionalLight3D.SHADOW_PARALLEL_2_SPLITS
	sun.directional_shadow_max_distance = 80.0; sun.directional_shadow_blend_splits = true
	sun.directional_shadow_split_1 = 12.0 / 80.0; sun.directional_shadow_split_2 = 28.0 / 80.0; sun.directional_shadow_split_3 = 50.0 / 80.0
	var el := deg_to_rad(22.0); sun.look_at(Vector3(0, -sin(el), -cos(el)))
	cam.fov = 32.0; cam.position = Vector3(11.0, 4.2, 2.0); cam.look_at(Vector3(0.0, 0.4, -12.0))
	img = await _shot("contact_before_sun.jpg"); print("METRIC sun_before face %.3f near %.3f far %.3f" % [_luma(img, Vector3(-1.2, 0.8, -2.92)), _luma(img, Vector3(1.0, 0.02, -4.2)), _luma(img, Vector3(1.0, 0.02, -26.0))])
	sun.shadow_blur = 0.42; sun.shadow_bias = 0.05; sun.shadow_normal_bias = 0.8
	img = await _shot("contact_try_sun_pcss.jpg"); print("METRIC sun_pcss face %.3f near %.3f far %.3f" % [_luma(img, Vector3(-1.2, 0.8, -2.92)), _luma(img, Vector3(1.0, 0.02, -4.2)), _luma(img, Vector3(1.0, 0.02, -26.0))])
	# Night and closed cloud, no contact quad. SSAO radius 5 is today's (too wide for a foot).
	_far(false); sun.visible = false; lamp.visible = true; lamp.shadow_contact_shadows_allow = probe.shadow_contact_shadows_allow
	lamp.shadow_bias = bias0; lamp.shadow_normal_bias = norm0; _slot(1024)
	env.ssao_enabled = true; env.ssao_radius = 5.0; env.ssao_intensity = 2.6; env.ambient_light_energy = 1.8; env.ambient_light_color = Color(0.72, 0.78, 0.9)
	attr.exposure_sensitivity = 1600.0; attr.exposure_shutter_speed = 30.0; attr.exposure_aperture = 2.8
	cam.fov = 42.0; cam.position = Vector3(7.4, 2.6, 8.0); cam.look_at(Vector3(0.2, 0.35, 0.5))
	img = await _shot("contact_before_night.jpg"); _report("night", img); _passes()
	sun.visible = true; sun.shadow_enabled = true; sun.light_intensity_lux = 6000.0; sun.shadow_blur = 1.0; sun.shadow_bias = 0.04; sun.shadow_normal_bias = 1.2
	lamp.visible = false; env.ambient_light_energy = 8000.0
	attr.exposure_sensitivity = 100.0; attr.exposure_shutter_speed = 60.0; attr.exposure_aperture = 5.6
	img = await _shot("contact_before_cloud.jpg"); _report("cloud", img)
	var pad = load("res://light/contact.gd").new(); root.add_child(pad)
	await process_frame
	pad.open()
	pad.put(Vector3(0, 0.03, 0), Vector2(3.1, 5.6), 0.0, 0.2, 1.0, Vector2(1.9 / 3.1, 4.4 / 5.6))
	pad.put(post.position + Vector3(0, -1.37, 0), Vector2(1.5, 1.5), 0.0, 1.0, 0.0, Vector2(0.2, 0.2))
	pad.put(bench.position + Vector3(0, -0.2, 0), Vector2(2.4, 1.3), 0.0, 1.0, 1.0, Vector2(1.55 / 2.4, 0.48 / 1.3))
	pad.put(planter.position + Vector3(0, -0.28, 0), Vector2(1.6, 1.6), 0.0, 1.0, 0.0, Vector2(0.4, 0.4))
	pad.put(person.position + Vector3(0, -0.82, 0), Vector2(1.3, 1.3), 0.0, 1.0, 0.0, Vector2(0.4, 0.4))
	pad.close()
	img = await _shot("contact_try_shade_cloud.jpg"); print("METRIC shade gap %.3f open %.3f" % [_luma(img, Vector3(0.0, 0.02, 2.55)), _luma(img, Vector3(3.2, 0.02, 3.5))])
	_passes(); print("TRIS visible ", _tris(rs.VIEWPORT_RENDER_INFO_TYPE_VISIBLE), " shadow ", _tris(rs.VIEWPORT_RENDER_INFO_TYPE_SHADOW)); print("DONE"); quit()

## Bias steps the first pass skipped, then sun and cloud at an exposure that keeps the ground, then the contact quad.
func _tune(bias0: float, norm0: float) -> void:
	lamp.shadow_contact_shadows_allow = false
	var img: Image
	_slot(512); lamp.shadow_normal_bias = norm0
	for b in [0.10, 0.18, 0.25]:
		lamp.shadow_bias = b
		img = await _shot("contact_try_512_b%03d.jpg" % int(round(b * 100.0)))
		_report("b%.2f" % b, img)
	_slot(256)
	for b in [0.20, 0.40]:
		lamp.shadow_bias = b; lamp.shadow_normal_bias = norm0
		img = await _shot("contact_try_256_b%03d.jpg" % int(round(b * 100.0)))
		_report("s256_b%.2f" % b, img)
	if ClassDB.class_exists("P992StreetLamps"):
		for px in [1024, 512, 256]:
			print("FIT ", px, " ", P992StreetLamps.shadow_fit(72.0, 9.5, px, 1.4, 2))
	else:
		print("FIT missing")
	lamp.visible = false; _far(true); env.ambient_light_energy = 7000.0; env.ambient_light_color = Color(0.85, 0.9, 1.0)
	attr.exposure_sensitivity = 100.0; attr.exposure_shutter_speed = 250.0; attr.exposure_aperture = 8.0
	sun.visible = true; sun.shadow_enabled = true; sun.light_angular_distance = 0.53
	sun.shadow_blur = 1.0; sun.shadow_bias = 0.04; sun.shadow_normal_bias = 1.2; sun.shadow_contact_shadows_allow = true
	sun.light_intensity_lux = 80000.0; sun.light_color = Color(1, 1, 1)
	sun.directional_shadow_mode = DirectionalLight3D.SHADOW_PARALLEL_2_SPLITS
	sun.directional_shadow_max_distance = 80.0; sun.directional_shadow_blend_splits = true
	sun.directional_shadow_split_1 = 12.0 / 80.0; sun.directional_shadow_split_2 = 28.0 / 80.0; sun.directional_shadow_split_3 = 50.0 / 80.0
	var el := deg_to_rad(22.0); sun.look_at(Vector3(0, -sin(el), -cos(el)))
	cam.fov = 32.0; cam.position = Vector3(11.0, 4.2, 2.0); cam.look_at(Vector3(0.0, 0.4, -12.0))
	img = await _hold("contact_before_sun.jpg", Vector3(6.0, 0.02, 2.0))
	print("METRIC sun_before face %.3f near %.3f far %.3f" % [_luma(img, Vector3(-1.2, 0.8, -2.92)), _luma(img, Vector3(1.0, 0.02, -4.2)), _luma(img, Vector3(1.0, 0.02, -26.0))])
	sun.shadow_blur = 0.42; sun.shadow_bias = 0.05; sun.shadow_normal_bias = 0.8
	img = await _shot("contact_try_sun_pcss.jpg")
	print("METRIC sun_pcss face %.3f near %.3f far %.3f iso %.1f" % [_luma(img, Vector3(-1.2, 0.8, -2.92)), _luma(img, Vector3(1.0, 0.02, -4.2)), _luma(img, Vector3(1.0, 0.02, -26.0)), attr.exposure_sensitivity])
	_passes()

## Sun, cloud and night with the contact quad. Exposure multiplier is walked down until the ground is inside the picture.
func _after(bias0: float, norm0: float) -> void:
	var fit512 := Vector2(0.20, 1.0)
	var lamps := load("res://light/street_lamps.gd")
	if lamps != null and lamps.has_method("shadow_fit"):
		fit512 = lamps.shadow_fit(72.0, 9.5, 512, 1.4, 2)
		print("FIT 1024 ", lamps.shadow_fit(72.0, 9.5, 1024, 1.4, 2), " 512 ", fit512, " 256 ", lamps.shadow_fit(72.0, 9.5, 256, 1.4, 2))
	await process_frame
	# Close lamp: fitted bias, stripes should be gone. Same frame as the before shots.
	_far(false); lamp.visible = true; sun.visible = false
	env.ssao_enabled = false; env.ambient_light_energy = 1.8; env.ambient_light_color = Color(0.72, 0.78, 0.9)
	attr.exposure_multiplier = 1.0; attr.exposure_sensitivity = 1600.0; attr.exposure_shutter_speed = 30.0; attr.exposure_aperture = 2.8
	cam.fov = 38.0; cam.position = Vector3(1.55, 1.12, 5.55); cam.look_at(Vector3(0.0, 0.65, 1.5))
	_slot(512); lamp.shadow_bias = fit512.x; lamp.shadow_normal_bias = fit512.y; lamp.shadow_contact_shadows_allow = false
	var img := await _shot("contact_after_lamp512.jpg"); _report("after512", img)
	_slot(1024)
	var fit1024: Vector2 = lamps.shadow_fit(72.0, 9.5, 1024, 1.4, 2)
	lamp.shadow_bias = fit1024.x; lamp.shadow_normal_bias = fit1024.y
	img = await _shot("contact_after_lamp1024.jpg"); _report("after1024", img)
	# Wide night, new SSAO, fitted bias, then the same frame with the contact quad.
	cam.fov = 42.0; cam.position = Vector3(7.4, 2.6, 8.0); cam.look_at(Vector3(0.2, 0.35, 0.5))
	env.ssao_enabled = true; env.ssao_radius = 1.15; env.ssao_intensity = 2.1; env.ssao_power = 1.5
	env.ssao_detail = 0.85; env.ssao_horizon = 0.05; env.ssao_sharpness = 0.98; env.ssao_light_affect = 0.0
	_slot(1024); lamp.shadow_contact_shadows_allow = true
	img = await _shot("contact_after_night_noshade.jpg"); _report("night_ssao", img)
	var pad = load("res://light/contact.gd").new(); root.add_child(pad)
	await process_frame
	_place(pad, 0.25)
	img = await _shot("contact_after_night.jpg")
	print("METRIC night_shade gap %.3f open %.3f" % [_luma(img, Vector3(0.0, 0.02, 0.4)), _luma(img, Vector3(4.5, 0.02, 4.0))])
	_passes()
	# Sun. Multiplier starts at 1 and drops until open ground is not clipped.
	pad.visible = false; lamp.visible = false; _far(true)
	env.ssao_enabled = false; env.ambient_light_energy = 7000.0; env.ambient_light_color = Color(0.85, 0.9, 1.0)
	attr.exposure_sensitivity = 100.0; attr.exposure_shutter_speed = 250.0; attr.exposure_aperture = 8.0; attr.exposure_multiplier = 1.0
	sun.visible = true; sun.shadow_enabled = true; sun.light_angular_distance = 0.53; sun.light_intensity_lux = 80000.0; sun.light_color = Color(1, 1, 1)
	sun.directional_shadow_mode = DirectionalLight3D.SHADOW_PARALLEL_2_SPLITS
	sun.directional_shadow_max_distance = 80.0; sun.directional_shadow_blend_splits = true
	sun.directional_shadow_split_1 = 12.0 / 80.0; sun.directional_shadow_split_2 = 28.0 / 80.0
	sun.shadow_blur = 1.0; sun.shadow_bias = 0.04; sun.shadow_normal_bias = 1.2; sun.shadow_contact_shadows_allow = true
	var el := deg_to_rad(22.0); sun.look_at_from_position(Vector3.ZERO, Vector3(0, -sin(el), -cos(el)))
	cam.fov = 32.0; cam.position = Vector3(9.0, 3.2, 7.0); cam.look_at(Vector3(0.0, 0.5, -6.0))
	img = await _dim("contact_before_sun.jpg", Vector3(5.0, 0.02, 4.0))
	print("METRIC sun_before face %.3f near %.3f far %.3f mul %.5f" % [_luma(img, Vector3(-1.2, 0.9, -3.0)), _luma(img, Vector3(0.6, 0.02, -4.0)), _luma(img, Vector3(0.6, 0.02, -22.0)), attr.exposure_multiplier])
	sun.shadow_blur = 0.42; sun.shadow_bias = 0.05; sun.shadow_normal_bias = 0.8
	img = await _shot("contact_after_sun.jpg")
	print("METRIC sun_after face %.3f near %.3f far %.3f" % [_luma(img, Vector3(-1.2, 0.9, -3.0)), _luma(img, Vector3(0.6, 0.02, -4.0)), _luma(img, Vector3(0.6, 0.02, -22.0))])
	# Cloud, same exposure scale, contact on for the after frame.
	sun.light_intensity_lux = 6000.0; sun.shadow_blur = 1.0; sun.shadow_bias = 0.04; sun.shadow_normal_bias = 1.2
	env.ambient_light_energy = 8000.0
	_far(false)
	cam.fov = 42.0; cam.position = Vector3(7.4, 2.6, 8.0); cam.look_at(Vector3(0.2, 0.35, 0.5))
	img = await _dim("contact_before_cloud.jpg", Vector3(4.5, 0.02, 4.0))
	print("METRIC cloud_before gap %.3f open %.3f mul %.5f" % [_luma(img, Vector3(0.0, 0.02, 0.4)), _luma(img, Vector3(4.5, 0.02, 4.0)), attr.exposure_multiplier])
	sun.shadow_blur = 0.42; sun.shadow_bias = 0.05; sun.shadow_normal_bias = 0.8
	env.ssao_enabled = true
	pad.visible = true; _place(pad, 1.0)
	img = await _shot("contact_after_cloud.jpg")
	print("METRIC cloud_after gap %.3f open %.3f" % [_luma(img, Vector3(0.0, 0.02, 0.4)), _luma(img, Vector3(4.5, 0.02, 4.0))])
	_passes()
	print("TRIS visible ", _tris(RenderingServer.VIEWPORT_RENDER_INFO_TYPE_VISIBLE), " shadow ", _tris(RenderingServer.VIEWPORT_RENDER_INFO_TYPE_SHADOW))

func _place(pad, car_wide: float) -> void:
	pad.open()
	pad.put(Vector3(0, 0.03, 0), Vector2(3.1, 5.6), 0.0, car_wide, 1.0, Vector2(1.9 / 3.1, 4.4 / 5.6))
	pad.put(post.position + Vector3(0, -1.37, 0), Vector2(1.5, 1.5), 0.0, 1.0, 0.0, Vector2(0.22, 0.22))
	pad.put(bench.position + Vector3(0, -0.2, 0), Vector2(2.4, 1.3), 0.0, 1.0, 0.0, Vector2(0.45, 0.45))
	pad.put(planter.position + Vector3(0, -0.28, 0), Vector2(1.6, 1.6), 0.0, 1.0, 0.0, Vector2(0.45, 0.45))
	pad.put(person.position + Vector3(0, -0.82, 0), Vector2(1.3, 1.3), 0.0, 1.0, 0.0, Vector2(0.4, 0.4))
	pad.close()

## Daylight at the night exposure, with the sun turned down until the ground sits in range. Shadow edges do not depend on the lux.
func _day() -> void:
	await process_frame
	attr.exposure_multiplier = 1.0; attr.exposure_sensitivity = 1600.0; attr.exposure_shutter_speed = 30.0; attr.exposure_aperture = 2.8
	env.ssao_enabled = false; env.ambient_light_color = Color(0.85, 0.9, 1.0)
	lamp.visible = false; _far(true)
	sun.visible = true; sun.shadow_enabled = true; sun.light_angular_distance = 0.53; sun.light_color = Color(1, 1, 1)
	sun.light_energy = 1.0
	sun.directional_shadow_mode = DirectionalLight3D.SHADOW_PARALLEL_2_SPLITS
	sun.directional_shadow_max_distance = 80.0; sun.directional_shadow_blend_splits = true
	sun.directional_shadow_split_1 = 12.0 / 80.0; sun.directional_shadow_split_2 = 28.0 / 80.0
	sun.shadow_contact_shadows_allow = true
	var el := deg_to_rad(22.0); sun.look_at_from_position(Vector3.ZERO, Vector3(0, -sin(el), -cos(el)))
	cam.fov = 34.0; cam.position = Vector3(8.0, 2.6, 6.5); cam.look_at(Vector3(0.2, 0.4, -8.0))
	var lux := 80.0; var amb := 18.0
	sun.shadow_blur = 1.0; sun.shadow_bias = 0.04; sun.shadow_normal_bias = 1.2
	var img: Image
	for i in 5:
		sun.light_intensity_lux = lux; env.ambient_light_energy = amb
		img = await _shot("contact_before_sun.jpg")
		var y := _luma(img, Vector3(4.0, 0.02, 3.0))
		print("DAY ", snappedf(y, 0.001), " lux ", lux)
		if y < 0.0: break
		if y <= 0.72: break
		lux *= 0.5; amb *= 0.5
	print("METRIC sun_before face %.3f near %.3f far %.3f" % [_luma(img, Vector3(-1.2, 0.9, -3.0)), _luma(img, Vector3(0.5, 0.02, -3.5)), _luma(img, Vector3(0.5, 0.02, -20.0))])
	sun.shadow_blur = 0.42; sun.shadow_bias = 0.05; sun.shadow_normal_bias = 0.8
	img = await _shot("contact_after_sun.jpg")
	print("METRIC sun_after face %.3f near %.3f far %.3f" % [_luma(img, Vector3(-1.2, 0.9, -3.0)), _luma(img, Vector3(0.5, 0.02, -3.5)), _luma(img, Vector3(0.5, 0.02, -20.0))])
	# Closed cloud: sun weak against the sky, contact quad fills what the shadow map misses under the bodies.
	sun.light_intensity_lux = lux * 0.35; env.ambient_light_energy = amb * 2.2
	sun.shadow_blur = 1.0; sun.shadow_bias = 0.04; sun.shadow_normal_bias = 1.2
	_far(false)
	cam.fov = 42.0; cam.position = Vector3(7.4, 2.6, 8.0); cam.look_at(Vector3(0.2, 0.35, 0.5))
	img = await _shot("contact_before_cloud.jpg")
	print("METRIC cloud_before gap %.3f open %.3f" % [_luma(img, Vector3(0.2, 0.02, 1.6)), _luma(img, Vector3(4.5, 0.02, 4.0))])
	var pad = load("res://light/contact.gd").new(); root.add_child(pad)
	await process_frame
	sun.shadow_blur = 0.42; sun.shadow_bias = 0.05; sun.shadow_normal_bias = 0.8
	env.ssao_enabled = true; env.ssao_radius = 1.15; env.ssao_intensity = 2.1; env.ssao_power = 1.5
	env.ssao_detail = 0.85; env.ssao_horizon = 0.05; env.ssao_sharpness = 0.98; env.ssao_light_affect = 0.0
	_place(pad, 0.55)
	img = await _shot("contact_after_cloud.jpg")
	print("METRIC cloud_after gap %.3f open %.3f" % [_luma(img, Vector3(0.2, 0.02, 1.6)), _luma(img, Vector3(4.5, 0.02, 4.0))])
	_passes()

func _dim(name: String, p: Vector3) -> Image:
	var img := await _shot(name)
	for i in 8:
		var y := _luma(img, p)
		print("EXPOSE ", name, " ", snappedf(y, 0.001), " mul ", attr.exposure_multiplier, " iso ", attr.exposure_sensitivity)
		if y < 0.0 or y <= 0.72: return img
		attr.exposure_multiplier = maxf(attr.exposure_multiplier * 0.25, 0.00001)
		img = await _shot(name)
	return img

func _hold(name: String, p: Vector3) -> Image:
	var img := await _shot(name)
	for i in 6:
		var y := _luma(img, p)
		print("EXPOSE ", name, " ", snappedf(y, 0.001), " iso ", attr.exposure_sensitivity)
		if y < 0.0: return img
		if y > 0.78 and attr.exposure_sensitivity > 2.0: attr.exposure_sensitivity *= 0.5
		elif y < 0.22: attr.exposure_sensitivity = minf(attr.exposure_sensitivity * 2.0, 6400.0)
		else: return img
		img = await _shot(name)
	return img

func _box(yard: Node3D, sz: Vector3, at: Vector3, col: Color, rough: float, metal: float) -> MeshInstance3D:
	var m := MeshInstance3D.new(); var b := BoxMesh.new(); b.size = sz; m.mesh = b; m.position = at
	var s := StandardMaterial3D.new(); s.albedo_color = col; s.roughness = rough; s.metallic = metal; m.material_override = s
	yard.add_child(m); return m

func _cyl(yard: Node3D) -> MeshInstance3D:
	var m := MeshInstance3D.new(); var c := CylinderMesh.new(); c.top_radius = 0.09; c.bottom_radius = 0.1; c.height = 2.8
	m.mesh = c; m.position = Vector3(2.55, 1.4, -0.3)
	var s := StandardMaterial3D.new(); s.albedo_color = Color(0.35, 0.35, 0.36); s.roughness = 0.7; s.metallic = 0.1; m.material_override = s
	yard.add_child(m); return m

func _person(yard: Node3D) -> MeshInstance3D:
	var m := MeshInstance3D.new(); var c := CapsuleMesh.new(); c.radius = 0.22; c.height = 1.7; m.mesh = c; m.position = Vector3(-1.45, 0.85, 2.7)
	var s := StandardMaterial3D.new(); s.albedo_color = Color(0.25, 0.28, 0.34); s.roughness = 0.8; m.material_override = s
	yard.add_child(m); return m

func _far(on: bool) -> void:
	for n in far_posts: n.visible = on
	face.visible = on

func _slot(px: int) -> void:
	root.positional_shadow_atlas_size = px * 2   # every quadrant SUBDIV_1: slot = atlas / 2, which is how balanced few_lamps is built
	for q in 4: root.set_positional_shadow_atlas_quadrant_subdiv(q, Viewport.SHADOW_ATLAS_QUADRANT_SUBDIV_1)

func _shot(name: String) -> Image:
	for i in 3: await process_frame
	await RenderingServer.frame_post_draw
	var img := root.get_texture().get_image()
	if img.get_format() != Image.FORMAT_RGB8: img.convert(Image.FORMAT_RGB8)
	img.save_jpg(out.path_join(name), 0.85)
	print("WROTE ", name, " ", img.get_width(), "x", img.get_height())
	return img

func _luma(img: Image, p: Vector3) -> float:
	if cam.is_position_behind(p): return -1.0
	var s := cam.unproject_position(p)
	return img.get_pixel(clampi(int(s.x), 0, img.get_width() - 1), clampi(int(s.y), 0, img.get_height() - 1)).get_luminance()

## Sign changes along a line. Horizontal stripes on a flat panel raise the vertical score and leave the horizontal one small.
func _score(img: Image, p0: Vector3, p1: Vector3) -> Vector2:
	var n := 48; var prev := 0.0; var prev_d := 0.0; var flips := 0; var energy := 0.0
	for i in n:
		var p := p0.lerp(p1, float(i) / float(n - 1))
		if cam.is_position_behind(p): continue
		var s := cam.unproject_position(p); var x := clampi(int(s.x), 2, img.get_width() - 3); var y := clampi(int(s.y), 0, img.get_height() - 1)
		var v := 0.0
		for k in range(-2, 3): v += img.get_pixel(x + k, y).get_luminance()
		v /= 5.0
		if i > 0:
			var d := v - prev; energy += absf(d)
			if absf(d) > 0.01 and absf(prev_d) > 0.01 and signf(d) != signf(prev_d): flips += 1
			prev_d = d
		prev = v
	return Vector2(flips, energy)

func _report(tag: String, img: Image) -> void:
	var mid := _score(img, Vector3(0.05, 0.28, 2.22), Vector3(0.05, 1.32, 2.22))
	var left := _score(img, Vector3(-0.5, 0.28, 2.22), Vector3(-0.5, 1.32, 2.22))
	var across := _score(img, Vector3(-0.7, 0.8, 2.22), Vector3(0.7, 0.8, 2.22))
	print("METRIC %s bias %.3f normal %.3f flips_v %.0f energy_v %.3f flips_h %.0f energy_h %.3f rear %.3f gap %.3f open %.3f atlas %d subdiv %d" % [tag, lamp.shadow_bias, lamp.shadow_normal_bias, mid.x + left.x, mid.y + left.y, across.x, across.y, _luma(img, Vector3(0.05, 0.8, 2.22)), _luma(img, Vector3(0.0, 0.02, 2.55)), _luma(img, Vector3(3.2, 0.02, 3.5)), root.positional_shadow_atlas_size, root.get_positional_shadow_atlas_quadrant_subdiv(0)])

func _tris(kind: int) -> int:
	return RenderingServer.viewport_get_render_info(root.get_viewport_rid(), kind, RenderingServer.VIEWPORT_RENDER_INFO_PRIMITIVES_IN_FRAME)

func _passes() -> void:
	var rd := RenderingServer.get_rendering_device()
	if rd == null or rd.get_captured_timestamps_count() < 4: print("PASSES none"); return
	var sum := {}
	for i in rd.get_captured_timestamps_count() - 1:
		var k := rd.get_captured_timestamp_name(i).trim_prefix("> ")
		if k.begins_with("vp_") or k.begins_with("< "): continue
		var low := k.to_lower()
		if not ("ssao" in low or "ssil" in low or "shadow" in low or "contact" in low): continue
		sum[k] = sum.get(k, 0.0) + (rd.get_captured_timestamp_gpu_time(i + 1) - rd.get_captured_timestamp_gpu_time(i)) / 1e6
	for k in sum: print("PASS ", k, " ", snappedf(sum[k], 0.01), " ms")
