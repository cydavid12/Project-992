extends SceneTree
## One process, every still. xvfb godot --path Runtime/skyline -s res://shot.gd -- <outdir> <w> <h>
## Before is the same camera with the far city hidden. The air of the light rig is the haze.
func _init() -> void:
	var a := OS.get_cmdline_user_args()
	var out := a[0] if a.size() > 0 else ProjectSettings.globalize_path("res://").path_join("../../Handoff/renders/skyline")
	root.size = Vector2i(int(a[1]) if a.size() > 1 else 1280, int(a[2]) if a.size() > 2 else 720)
	root.msaa_3d = Viewport.MSAA_2X   # stills only; the drive does not pay this
	DirAccess.make_dir_recursive_absolute(out)
	var meta: Dictionary = JSON.parse_string(FileAccess.get_file_as_string("res://meta.json"))
	var sky: Node3D = (load("res://skyline.gd") as GDScript).new()
	sky.name = "Skyline"
	root.add_child(sky)
	if not sky.setup(null): print("FAIL setup"); quit(1); return
	var rig := P992Light.new()
	rig.quality = "test"
	root.add_child(rig)
	rig.sun.shadow_enabled = false
	rig.moon.shadow_enabled = false
	rig.sun_for_probes.shadow_enabled = false
	rig.env.ssr_enabled = false
	rig.env.ssao_enabled = false
	rig.env.ssil_enabled = false
	var water := _mat(Color(0.11, 0.16, 0.18), 0.45, 0.0)
	var deck := _mat(Color(0.22, 0.22, 0.21), 0.86, 0.0)
	# top sits just under the wall bases (1.4 m). The ground cells are 380 m and read as broken white blocks.
	_box(Vector3(0, 0.67, 0), Vector3(16000, 1.36, 16000), water)
	var cam := Camera3D.new()
	cam.fov = 54.0
	cam.keep_aspect = Camera3D.KEEP_WIDTH
	cam.near = 0.15
	cam.far = 12000.0
	root.add_child(cam)
	cam.make_current()
	var road := _box(Vector3.ZERO, Vector3(16, 0.18, 42), deck)   # a short deck; the bay stays the foreground
	await process_frame   # global look_at is a no-op until the nodes are in the tree
	var jobs := []
	for place in ["causeway", "ocean", "tuttle"]:
		for when in [["day", 10.0], ["dusk", 17.67], ["night", 21.0]]:
			jobs.append([place, when[0], when[1]])
	var warm := int(OS.get_environment("WARM") if OS.has_environment("WARM") else "18")
	var only := OS.get_environment("SHOTS") if OS.has_environment("SHOTS") else ""
	for job in jobs:
		if only != "" and not only.contains("%s-%s" % [job[0], job[1]]): continue
		var c: Dictionary = meta.cameras[job[0]]
		var eye := Vector3(c.eye[0], c.eye[1], c.eye[2])
		var at := Vector3(c.at[0], c.at[1], c.at[2])
		cam.look_at_from_position(eye, at, Vector3.UP)
		var fwd := Vector3(at.x - eye.x, 0.0, at.z - eye.z).normalized()
		road.position = Vector3(eye.x, eye.y - 1.75, eye.z) + fwd * 20.0
		road.basis = Basis.looking_at(fwd, Vector3.UP)
		sky.visible = true
		rig.set_time({"year": 2026, "month": 12, "day": 25}, job[2])
		rig.utc = -1.0
		rig.set_weather("clear", 0.0)
		rig.snap()
		await _warm(rig, sky, warm)
		await _save(out.path_join("%s-%s-after.jpg" % [job[0], job[1]]))
		sky.visible = false
		await _warm(rig, sky, 2)
		await _save(out.path_join("%s-%s-before.jpg" % [job[0], job[1]]))
		print("shot", job[0], job[1], "lamp", snappedf(rig.lamp_level, 0.01), "sun_y", snappedf(rig.state.sun_dir.y, 0.001), "ev", snappedf(rig.ev, 0.01))
	quit()

func _warm(rig: P992Light, sky: Node3D, n: int) -> void:
	for i in n:
		var home := 0.22 if rig.hour < 17.0 else 0.62
		var office := 0.35 if rig.hour < 17.0 else (0.28 if rig.hour > 19.0 else 0.58)
		RenderingServer.global_shader_parameter_set("p992_night", rig.lamp_level)
		RenderingServer.global_shader_parameter_set("p992_time", 4.0 + float(i) * 0.05)
		RenderingServer.global_shader_parameter_set("p992_lit_home", home)
		RenderingServer.global_shader_parameter_set("p992_lit_office", office)
		# state is filled by the rig's own frame, so the first pass may not have a sun yet
		var st: Dictionary = rig.state
		if sky.get("_mat") != null and st.has("sun_dir"): sky._mat.set_shader_parameter("sun_dir", st.sun_dir)
		await process_frame

func _save(path: String) -> void:
	await RenderingServer.frame_post_draw
	var img := root.get_texture().get_image()
	img.save_jpg(path, 0.82)
	print("wrote", path, img.get_width(), img.get_height())

func _mat(col: Color, rough: float, metal: float) -> StandardMaterial3D:
	var s := StandardMaterial3D.new()
	s.albedo_color = col
	s.roughness = rough
	s.metallic = metal
	return s

func _box(at: Vector3, size: Vector3, mat: Material) -> MeshInstance3D:
	var m := BoxMesh.new(); m.size = size
	var n := MeshInstance3D.new(); n.mesh = m; n.position = at; n.material_override = mat
	n.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	root.add_child(n)
	return n
