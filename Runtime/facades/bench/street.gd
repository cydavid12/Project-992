extends SceneTree
## Pictures of the bench street (bench/street.py, then godot/pack.gd) with the app's own sky, light and exposure.
##   Tools/draw --path Runtime/app --resolution 1280x720 -s <abs>/Runtime/facades/bench/street.gd -- <out prefix> <km:HH[:look degrees[:height[:rain]]] ...>
## Ground, kerb and lane lines are plain stand-ins; so are the grey blocks that stand for parked cars.
func _init() -> void: _run.call_deferred()
func _box(p: Vector3, s: Vector3, c: Color, r := 0.9, yaw := 0.0) -> void:
	var m := MeshInstance3D.new(); var b := BoxMesh.new(); b.size = s; m.mesh = b; var k := StandardMaterial3D.new(); k.albedo_color = c; k.roughness = r; m.material_override = k; m.position = p; m.rotation.y = yaw; root.add_child(m)
func _run() -> void:
	var a := OS.get_cmdline_user_args(); var dir := "user://worlds/bench/"; var line: Array = JSON.parse_string(FileAccess.get_file_as_string(dir + "line.json")); var top := (get_script() as Script).resource_path.get_base_dir().path_join("../../..").simplify_path(); var src := top.path_join("cache/facades/bench")
	var P := func(k: float) -> Vector3: var i := clampf((k - 25.4) * 200.0, 0.0, line.size() - 2.0); var j := int(i); return Vector3(line[j][0], 0.95, -line[j][1]).lerp(Vector3(line[j + 1][0], 0.95, -line[j + 1][1]), i - j)
	var rig := SkyRig.new(); root.add_child(rig); var cam := Camera3D.new(); root.add_child(cam); cam.current = true; cam.near = 0.15; cam.far = 14000.0; cam.keep_aspect = Camera3D.KEEP_WIDTH; cam.fov = 58.0
	Presets.apply("high", root, rig, Streamer.new(), "taa"); root.scaling_3d_mode = Viewport.SCALING_3D_MODE_BILINEAR; root.scaling_3d_scale = 1.0; root.use_taa = false; root.msaa_3d = Viewport.MSAA_4X; rig.env.sdfgi_enabled = false; Engine.max_fps = 0
	_box(Vector3(3300, 0.45, -3000), Vector3(2600, 1, 5200), Color(0.42, 0.40, 0.37)); var i := 0
	while i < line.size() - 1:
		var p := Vector3(line[i][0], 0, -line[i][1]); var q := Vector3(line[i + 1][0], 0, -line[i + 1][1]); var yaw := atan2(q.x - p.x, q.z - p.z); var km := 25.4 + i * 0.005; var half := 10.5 if km < 26.62 else 6.5; var r := Vector3(cos(yaw), 0, -sin(yaw))
		_box((p + q) / 2 + Vector3(0, 0.455, 0), Vector3(half * 2, 1.0, 5.3), Color(0.115, 0.115, 0.118), 0.85, yaw)
		for s in [-1.0, 1.0]: _box((p + q) / 2 + r * s * (half + 0.1) + Vector3(0, 0.5, 0), Vector3(0.2, 1.05, 5.3), Color(0.46, 0.45, 0.42), 0.9, yaw)
		if i % 3 == 0: _box((p + q) / 2 + r * 3.3 + Vector3(0, 0.46, 0), Vector3(0.12, 1.0, 3.0), Color(0.62, 0.62, 0.6), 0.8, yaw)
		if i % 2 == 0 and absf(sin(i * 12.9898) * 43758.5 - floorf(sin(i * 12.9898) * 43758.5)) > 0.45: _box((p + q) / 2 + r * (half - 1.2) + Vector3(0, 1.55, 0), Vector3(1.8, 1.0, 4.3), Color(0.12, 0.13, 0.15).lerp(Color(0.6, 0.6, 0.6), absf(sin(i * 3.7))), 0.3, yaw)
		i += 1
	var H: Array = []
	for f in DirAccess.get_files_at(src):
		if f.ends_with(".json"): var o: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(src.path_join(f))); H.append(o)
	var shown := {}
	for s: String in a.slice(1):
		var q := s.split(":"); var km := float(q[0]); var eye: Vector3 = P.call(km) + Vector3(0, float(q[3]) if q.size() > 3 and q[3] != "" else 2.35, 0); var to: Vector3 = P.call(km + 0.03); var tri := 0; var dirn := (to - eye).normalized(); dirn.y = 0.0; var turn := deg_to_rad(float(q[2]) if q.size() > 2 else 0.0)
		for o: Dictionary in H:
			var at := Vector3(o.origin[0], o.origin[1], o.origin[2]); var d := maxf(at.distance_to(eye) - 25.0, 0.0); var lod := 0 if d < 170 else 1 if d < 620 else 2
			if shown.has(o.id) and shown[o.id][0] == lod: continue
			if shown.has(o.id): shown[o.id][1].queue_free()
			var n: Node3D = (load(dir + "facades/%s_lod%d.scn" % [o.id, lod]) as PackedScene).instantiate(); n.position = at; n.rotation.y = o.yaw; root.add_child(n); shown[o.id] = [lod, n]
		cam.look_at_from_position(eye, eye + dirn.rotated(Vector3.UP, -turn) * 30.0 + Vector3(0, 1.6 if absf(turn) < 0.6 else 1.2, 0)); var hour := q[1]; var ts := "2026-03-21T%s:00" % (hour if hour.contains(".") else hour + ".00").replace(".", ":")
		var utc := Time.get_unix_time_from_datetime_string(ts) + 4.0 * 3600.0; var w := {"cloud": 0.3} if q.size() < 5 else {"cloud": 0.9, "rain": 0.5, "wetness": 1.0}
		for k in 10: rig.update(utc, 25.78, -80.16, w, 6.0)
		for k in 6: rig.update(utc, 25.78, -80.16, w, 0.03); await RenderingServer.frame_post_draw
		var name := "km%s_%s%s" % [q[0], hour, "" if q.size() < 3 or q[2] == "0" else "_" + q[2]]
		root.get_texture().get_image().save_png(a[0] + name + ".png"); print(name, " triangles ", RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_PRIMITIVES_IN_FRAME), " draws ", RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_DRAW_CALLS_IN_FRAME), " ev ", snappedf(rig.ev, 0.1))
	quit()
