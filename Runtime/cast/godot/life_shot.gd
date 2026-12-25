extends SceneTree
## Close look at the models of life_mesh.gd, no city.
## Tools/draw --path Runtime/app --rendering-driver vulkan --resolution 1280x720 --script res://cast/life_shot.gd -- --sheet=gull,pelican --out=/abs/a.jpg [--night] [--pose=0.4] [--view=side|front|top|back] [--dist=20]
## godot --headless --path Runtime/app --script res://cast/life_shot.gd -- --count
const Fleet = preload("res://cast/life_fleet.gd")
const LifeMesh = preload("res://cast/life_mesh.gd")
const SIZE := {"gull": 1.1, "pelican": 2.1, "frigate": 2.4, "pigeon": 0.7, "dolphin": 2.9, "speedboat": 9.5, "sail": 17.0, "yacht": 28.0, "taxi": 15.5, "ski": 4.2, "cruise": 330.0, "airliner": 41.0, "banner": 11.5, "heli": 12.0, "kite": 5.0, "scooter": 2.3, "litter": 1.0, "officer": 2.1, "busker": 2.3, "splash": 3.0, "steam": 4.0, "moths": 1.6}
var _job := {}                          # --jobs=file.json: a list of option sets, many pictures from one start
func arg(k: String, d := "") -> String:
	if _job.has(k): return str(_job[k])
	for a in OS.get_cmdline_user_args(): if a == "--" + k or a.begins_with("--" + k + "="): return a.get_slice("=", 1) if "=" in a else "1"
	return d

func _init() -> void:
	if arg("count") != "":
		for k: String in SIZE: print("LIFE %-10s %5d hard %4d soft" % [k, LifeMesh.make(k).tris(), LifeMesh.soft(k).tris()])
		quit(); return
	_all.call_deferred()

func _all() -> void:
	if arg("jobs") == "": await _go()
	else: for j: Dictionary in JSON.parse_string(FileAccess.get_file_as_string(arg("jobs"))): _job = j; await _go()
	quit()

func _go() -> void:
	for n in root.get_children(): n.free()
	var night := arg("night") != ""; var env := Environment.new(); var sm := ProceduralSkyMaterial.new(); sm.sky_top_color = Color(0.20, 0.38, 0.66); sm.sky_horizon_color = Color(0.62, 0.72, 0.80); sm.ground_horizon_color = Color(0.45, 0.50, 0.52); sm.ground_bottom_color = Color(0.12, 0.17, 0.19); env.sky = Sky.new(); env.sky.sky_material = sm; env.background_mode = Environment.BG_SKY; env.tonemap_mode = Environment.TONE_MAPPER_AGX; env.background_intensity = 9000.0 if not night else 6.0
	var ca := CameraAttributesPhysical.new(); ca.exposure_aperture = 11.0 if not night else 2.0; ca.exposure_shutter_speed = 250.0 if not night else 30.0; ca.exposure_sensitivity = 100.0 if not night else 1600.0; ca.frustum_far = 9000.0; ca.frustum_focal_length = 50.0
	var we := WorldEnvironment.new(); we.environment = env; we.camera_attributes = ca; root.add_child(we); var sun := DirectionalLight3D.new(); sun.light_intensity_lux = 85000.0 if not night else 0.3; sun.light_color = Color(1, 0.94, 0.85); sun.look_at_from_position(Vector3.ZERO, Vector3(-0.55, -0.62, -0.45)); sun.shadow_enabled = true; root.add_child(sun)
	RenderingServer.global_shader_parameter_set("p992_night", 1.0 if night else 0.0); root.msaa_3d = Viewport.MSAA_4X
	var kinds := arg("sheet", "gull,pelican").split(","); var crew := []; for i in kinds.size(): crew.append([kinds[i], int(arg("k", str(i))), "street"])
	var f := Fleet.new(crew); root.add_child(f); var cam := Camera3D.new(); cam.keep_aspect = Camera3D.KEEP_WIDTH; cam.fov = 30.0; cam.near = 0.05; cam.far = 9000.0; root.add_child(cam); cam.current = true
	var cols := int(arg("cols", str(ceili(sqrt(kinds.size()))))); var rows := ceili(float(kinds.size()) / cols); var cell := 10.0; var asp := float(root.size.x) / root.size.y; var dist := cols * cell * 0.5 / tan(deg_to_rad(15.0)); var pose := float(arg("pose", "0.35")); var view := arg("view", "three")
	cam.position = Vector3(0, 0, dist); print("LIFE triangles ", f.tris)
	var turn := Basis(); match view:
		"side": turn = Basis(Vector3.UP, PI * 0.5)
		"front": turn = Basis(Vector3.RIGHT, 0.12) * Basis(Vector3.UP, PI)
		"back": turn = Basis(Vector3.RIGHT, 0.12)
		"top": turn = Basis(Vector3.RIGHT, PI * 0.5)
		"under": turn = Basis(Vector3.RIGHT, -0.7) * Basis(Vector3.UP, PI * 0.8)
		_: turn = Basis(Vector3.RIGHT, 0.22) * Basis(Vector3.UP, PI * 0.72)
	for frame in 6:
		for i in kinds.size():
			var s: float = cell * 0.9 / float(arg("fit", str(SIZE[kinds[i]]))); var mid := Vector3(0, 28 if kinds[i] == "cruise" else 7.3 if kinds[i] == "sail" else 4.0 if kinds[i] == "yacht" else 1.1 if kinds[i] in ["scooter", "officer", "busker", "splash", "speedboat", "steam", "taxi"] else 0.6 if kinds[i] == "ski" else -1.0 if kinds[i] == "kite" else 0.0, 0)
			var at := Vector3((i % cols - (cols - 1) * 0.5) * cell, -((i / cols) - (rows - 1) * 0.5) * cell * cols / rows / asp, 0); var b := turn.scaled(Vector3.ONE * s)
			var bird: bool = kinds[i] in ["gull", "pelican", "frigate", "pigeon"]; var fold := float(arg("fold", "0"))
			f.put(i, Transform3D(b, at - b * mid), Vector4(pose, pose * 0.7 - 0.25, fold, 0.0) if bird else Vector4(pose, 0, 0, 1), Vector4(float(arg("tint", str(i * 0.13))), 1.0 if night else 0.0, 1.7 + frame * 0.033, 0), frame == 0)
		f.flush([0]); await process_frame
	await RenderingServer.frame_post_draw; root.get_texture().get_image().save_jpg(arg("out", "/tmp/life.jpg"), 0.9); print("LIFE shot ", arg("out"))
