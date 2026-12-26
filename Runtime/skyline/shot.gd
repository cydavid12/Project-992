extends SceneTree
## Stills and a shimmer count, one process:   Tools/draw --path Runtime/skyline -s res://shot.gd -- <outdir> <w> <h>
##   SHOTS=km06-day,bay-night   only these      WARM=18   frames before each still      FLICKER=12 FSHOTS=km06-day   afterwards drive 12 frames at 25 m/s without any smoothing and count pixels that jump and return
## The far city, the sky and the air of the light rig, a plain bay and a plain road: nothing else of Miami is here.
const PLACES := {                                    # eye and target, Godot metres: the chase camera on the set drive
	"km04": [Vector3(1218.4, 3.3, 521.5), Vector3(1208.8, 2.5, 521.1)],
	"km06": [Vector3(-737, 3.5, -353), Vector3(-746, 2.9, -357.2)],
	"km46": [Vector3(977.1, 4.1, 461.3), Vector3(968.0, 3.5, 457.2)],
	"km55": [Vector3(160.3, 4.3, 72.0), Vector3(151.2, 3.6, 67.7)],
	"km65": [Vector3(-741.6, 3.9, -357.2), Vector3(-750.7, 3.3, -361.5)],
	"km80": [Vector3(-1864.4, 23.8, -1199.7), Vector3(-1874.4, 23.5, -1200.2)],
	"teleb": [Vector3(-741.6, 5.9, -357.2), Vector3(-2741.6, 130, 642.8)],
	"tele": [Vector3(-737, 3.5, -353), Vector3(-1737, 60, -90)],           # the same spot through a long lens, toward the middle of the city
	"tuttle": [Vector3(1731.7, 3.9, -3730.7), Vector3(1741.3, 3.1, -3730.2)],
	"bay": [Vector3(-1500, 9, -3755), Vector3(-2140, 45, -2700)]}          # from the Julia Tuttle bridge over the rail, south-west
const HOURS := {"day": 10.0, "low": 16.9, "dusk": 17.95, "night": 21.0}
func _init() -> void:
	var a := OS.get_cmdline_user_args(); var out := a[0] if a.size() > 0 else "/tmp"; root.size = Vector2i(int(a[1]) if a.size() > 1 else 1920, int(a[2]) if a.size() > 2 else 1080)
	var count := int(OS.get_environment("FLICKER")); root.msaa_3d = Viewport.MSAA_2X; DisplayServer.window_set_size(root.size)
	DirAccess.make_dir_recursive_absolute(out); var sky: Node3D = load("res://skyline.gd").new(); root.add_child(sky)
	if not sky.setup(null): print("FAIL setup"); quit(1); return
	var rig := P992Light.new(); rig.quality = "test" if OS.get_environment("Q") == "" else OS.get_environment("Q"); root.add_child(rig)
	for l: Light3D in [rig.sun, rig.moon, rig.sun_for_probes]: l.shadow_enabled = false
	for k: String in ["ssr_enabled", "ssao_enabled", "ssil_enabled"]: rig.env.set(k, false)
	_box(Vector3(0, .47, 0), Vector3(26000, 1.36, 26000), _mat(Color(.05, .08, .09), .22)); var road := _box(Vector3.ZERO, Vector3(16, .18, 42), _mat(Color(.22, .22, .21), .86))
	var cam := Camera3D.new(); cam.keep_aspect = Camera3D.KEEP_WIDTH; cam.near = .15; cam.far = 14000.0; root.add_child(cam); cam.make_current(); await process_frame
	var warm := int(OS.get_environment("WARM")) if OS.has_environment("WARM") else 14; var only := OS.get_environment("SHOTS")
	for stage in (2 if count else 1): for place: String in PLACES: for when: String in HOURS:
		if stage: only = OS.get_environment("FSHOTS"); root.msaa_3d = Viewport.MSAA_DISABLED
		if only != "" and not ("%s-%s" % [place, when]) in only.split(","): continue
		var eye: Vector3 = PLACES[place][0]; var at: Vector3 = PLACES[place][1]; cam.fov = (30.0 if place == "teleb" else 17.0) if place.begins_with("tele") else 54.0; cam.look_at_from_position(eye, at)
		var fwd := Vector3(at.x - eye.x, 0, at.z - eye.z).normalized(); road.position = Vector3(eye.x, eye.y - 1.75, eye.z) + fwd * 20.0; road.basis = Basis.looking_at(fwd)
		rig.set_time({"year": 2026, "month": 12, "day": 25}, HOURS[when]); rig.utc = -1.0; rig.set_weather("clear", 0.0); rig.snap()
		for i in warm: _tell(rig, sky, 4.0 + i * .033); await process_frame
		if stage == 0: await _save(out.path_join("%s-%s.jpg" % [place, when])); print(place, "-", when, " sun ", snappedf(rig.state.sun_dir.y, .001), " ev ", snappedf(rig.ev, .01)); continue
		var last: Image; var prev: Image; var jump := 0; var all := 0
		for i in count:
			cam.look_at_from_position(eye + fwd * i * .83, at + fwd * i * .83); _tell(rig, sky, 4.0); await process_frame; await RenderingServer.frame_post_draw
			var img := root.get_texture().get_image(); img.convert(Image.FORMAT_L8)
			if prev:
				var p := last.get_data(); var q := prev.get_data(); var r := img.get_data(); var w := img.get_width()
				for k in range(int(img.get_height() * .22) * w, int(img.get_height() * .36) * w):      # the band of the towers
					var d1 := q[k] - p[k]; var d2 := r[k] - q[k]; all += 1
					if absi(d1) > 6 and absi(d2) > 6 and (d1 > 0) != (d2 > 0): jump += 1
			last = prev if prev else img; prev = img
			if i == 0: last = img
		print("flicker ", place, "-", when, " ", snappedf(100.0 * jump / maxi(all, 1), .001), " % of the band jumps and returns")
	quit()

func _tell(rig: P992Light, sky: Node3D, t: float) -> void:
	var h: float = rig.hour; var n: float = rig.lamp_level
	for g: Array in [["p992_night", n], ["p992_time", t], ["p992_lit_home", (.62 if h > 17.0 else .2) * n], ["p992_lit_office", (.3 if h > 19.0 else .6) * maxf(n, .35)]]: RenderingServer.global_shader_parameter_set(g[0], g[1])
	if rig.state.has("sun_dir"): sky._mat.set_shader_parameter("sun_dir", rig.state.sun_dir)

func _save(path: String) -> void:
	await RenderingServer.frame_post_draw; root.get_texture().get_image().save_jpg(path, .9)
func _mat(col: Color, rough: float) -> StandardMaterial3D: var s := StandardMaterial3D.new(); s.albedo_color = col; s.roughness = rough; return s
func _box(at: Vector3, size: Vector3, mat: Material) -> MeshInstance3D:
	var m := BoxMesh.new(); m.size = size; var n := MeshInstance3D.new(); n.mesh = m; n.position = at; n.material_override = mat; n.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF; root.add_child(n); return n
