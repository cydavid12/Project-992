extends SceneTree
## Lab capture. Runs any Godot project's main scene from the command line, puts fixed cameras in it and writes pictures, sequences, geometry and metadata.
## Started by lab.py; hooks the project may offer are described in API.md. Nothing here is specific to one build.
var job: Dictionary
var out: String
var hook: Node
var cam: Camera3D
var mesh_ids := {}
var meshes_file: FileAccess
var mesh_index := []
var tri_cache := {}
var notes := []

func _initialize() -> void:
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--lab-job="): job = JSON.parse_string(FileAccess.get_file_as_string(a.trim_prefix("--lab-job=")))
	if job.is_empty(): printerr("LAB no job"); quit(2); return
	out = job.out; _run()

## Logic only, nothing drawn: warm-up and traffic logs do not need pictures. The last frames before a picture are always drawn.
func blind(n: int) -> void:
	RenderingServer.render_loop_enabled = false
	for i in n: await process_frame
	RenderingServer.render_loop_enabled = true

func say(s: String) -> void: print("LAB ", s)

func _run() -> void:
	var path: String = job.get("scene", ProjectSettings.get_setting("application/run/main_scene"))
	var ps: PackedScene = load(path)
	if ps == null: printerr("LAB cannot load ", path); quit(3); return
	var main := ps.instantiate(); 
	for n in get_nodes_in_group("lab"): hook = n
	if main.has_method("lab_setup") : hook = main
	if hook and hook == main: pass
	root.add_child(main); current_scene = main
	await process_frame
	if hook == null:
		for n in get_nodes_in_group("lab"): hook = n
	var p992: GDScript = load(job.lab_dir + "/p992.gd")
	if p992.fits(main): hook = p992.new(); hook.main = main; root.add_child(hook)
	if hook and hook.has_method("lab_setup"): await hook.lab_setup(job)
	else: notes.append("no lab_setup hook: place, condition and seed could not be requested")
	var t0 := Time.get_ticks_msec(); var limit: float = job.get("ready_timeout", 600)
	for i in 3: await process_frame                            # the sea and other passes on the graphics chip start with drawn frames
	RenderingServer.render_loop_enabled = false               # nothing to see while the city loads
	if hook and hook.has_method("lab_ready"):
		while not hook.lab_ready():
			await process_frame
			if (Time.get_ticks_msec() - t0) / 1000.0 > limit: notes.append("lab_ready stayed false for %d s" % limit); break
	else: notes.append("no lab_ready hook: waited a fixed number of frames")
	RenderingServer.render_loop_enabled = true
	await blind(int(job.get("warmup", 30)))
	say("ready after %.1f s" % ((Time.get_ticks_msec() - t0) / 1000.0))
	meshes_file = FileAccess.open(out + "/meshes.bin", FileAccess.WRITE)
	var shots := []
	for s in job.shots:
		shots.append(await shot(s)); meshes_file.flush(); write_json("meshes.json", mesh_index); write_run(shots)      # finished views survive if the run is stopped later
	meshes_file.close()
	say("done"); quit(0)

func write_run(shots: Array) -> void:
	write_json("run.json", {"job": job, "engine": Engine.get_version_info(), "adapter": RenderingServer.get_video_adapter_name(), "adapter_type": RenderingServer.get_video_adapter_type(), "api": RenderingServer.get_video_adapter_api_version(),
		"method": ProjectSettings.get_setting("rendering/renderer/rendering_method"), "size": [root.size.x, root.size.y], "scale_3d": root.scaling_3d_scale, "taa": root.use_taa, "msaa": root.msaa_3d, "hooks": hook != null, "notes": notes, "shots": shots, "os": OS.get_name()})

func write_json(nm: String, v) -> void:
	var f := FileAccess.open(out + "/" + nm, FileAccess.WRITE); f.store_string(JSON.stringify(v)); f.close()

func own_camera() -> void:
	if cam == null: cam = Camera3D.new(); cam.name = "LabCamera"; root.add_child(cam); cam.process_mode = Node.PROCESS_MODE_ALWAYS
	cam.make_current()

func vec(a) -> Vector3: return Vector3(a[0], a[1], a[2])

func ground_y(x: float, z: float, top := 4000.0) -> float:
	var best := -INF
	for mi in visuals(root):
		if not mi is MeshInstance3D or mi.mesh == null or agent_of(mi) != "": continue
		var bb: AABB = mi.global_transform * mi.mesh.get_aabb()
		if x < bb.position.x or x > bb.end.x or z < bb.position.z or z > bb.end.z or bb.end.y < best or bb.position.y > top: continue
		var tm: TriangleMesh = tri_cache.get(mi.mesh)
		if tm == null: tm = mi.mesh.generate_triangle_mesh(); tri_cache[mi.mesh] = tm
		if tm == null: continue
		var inv: Transform3D = mi.global_transform.affine_inverse(); var hit := tm.intersect_segment(inv * Vector3(x, minf(top, bb.end.y + 1), z), inv * Vector3(x, bb.position.y - 1, z))
		if not hit.is_empty(): best = maxf(best, (mi.global_transform * (hit.position as Vector3)).y)
	return best

func visuals(n: Node, acc := []) -> Array:
	if n is Node3D and not n.visible: return acc
	if n is MeshInstance3D or n is MultiMeshInstance3D: acc.append(n)
	for c in n.get_children(): visuals(c, acc)
	return acc

func main_camera() -> void:
	if hook.main.get("cam") is Camera3D: hook.main.cam.make_current()

func place_camera(s: Dictionary) -> void:
	var fov: float = s.get("fov", 58.0)                      # horizontal, as in the offline scenes
	var app: bool = hook != null and hook.has_method("go")
	if s.get("camera", "") == "app":
		if app:
			hook.follow(); main_camera()
			await blind(int(s.get("after", 30)))                 # so many frames of the app's own drive
		var a := root.get_camera_3d()
		if a == null: notes.append(s.id + ": the app has no current camera"); own_camera(); return
		if a != cam:
			var x := a.global_transform; var f := a.fov; var ka := a.keep_aspect; var n := a.near; var fr := a.far; var at := a.attributes; var ev := a.environment; own_camera(); cam.global_transform = x; cam.fov = f; cam.keep_aspect = ka; cam.near = n; cam.far = fr; cam.attributes = at; cam.environment = ev
		return
	var old := root.get_camera_3d(); own_camera()
	if old and old != cam: cam.attributes = old.attributes; cam.environment = old.environment; cam.near = old.near; cam.far = old.far
	cam.keep_aspect = Camera3D.KEEP_WIDTH; cam.fov = fov
	var p: Vector3; var d: Vector3
	if s.has("route") and not s.has("pos"):
		if hook and hook.has_method("lab_route"):
			var x: Transform3D = hook.lab_route(float(s.route)); p = x * Vector3(s.get("side", 0.0), s.get("height", 1.4), s.get("back", 0.0)); d = (x.basis * Vector3(sin(deg_to_rad(s.get("turn", 0.0))), 0, -cos(deg_to_rad(s.get("turn", 0.0))))).normalized()
		else: notes.append(s.id + ": needs lab_route, not offered; shot skipped"); s["skip"] = true; return
	else:
		p = vec(s.pos)
		if app: hook.go(p.x, p.z); await process_frame; p -= vec(hook.lab_origin())
		var yaw := deg_to_rad(s.get("heading", 0.0)); d = Vector3(sin(yaw), 0, -cos(yaw))        # heading clockwise from north = -Z
	if s.get("above_ground", false):
		var g := ground_y(p.x, p.z, p.y + 2000)
		if g == -INF: notes.append(s.id + ": no ground under the camera"); s["no_ground"] = true
		else: p.y = g + s.get("height", 1.4)
	d = d.rotated(d.cross(Vector3.UP).normalized(), deg_to_rad(s.get("pitch", -2.0))); cam.global_position = p; cam.look_at(p + d)

func xf(t: Transform3D) -> Array: return [t.basis.x.x, t.basis.y.x, t.basis.z.x, t.origin.x, t.basis.x.y, t.basis.y.y, t.basis.z.y, t.origin.y, t.basis.x.z, t.basis.y.z, t.basis.z.z, t.origin.z]

func snap(file: String) -> Dictionary:
	await RenderingServer.frame_post_draw
	var im := root.get_texture().get_image(); im.save_png(out + "/" + file)
	var vp := root.size
	return {"file": file, "camera": xf(cam.global_transform), "fov": cam.fov, "keep_width": cam.keep_aspect == Camera3D.KEEP_WIDTH, "near": cam.near, "far": cam.far, "size": [vp.x, vp.y], "frame": Engine.get_process_frames(), "state": hook.lab_state() if hook and hook.has_method("lab_state") else null}

func freeze(on: bool) -> void: paused = on; Engine.time_scale = 0.0 if on else 1.0

func shot(s: Dictionary) -> Dictionary:
	say("camera " + s.id + " at %d ms" % Time.get_ticks_msec()); await place_camera(s); var r := {"id": s.id, "frames": {}}
	if s.get("skip", false): r["skipped"] = true; return r
	await blind(int(s.get("settle", 12)))                     # streaming, exposure and temporal effects settle on the new view
	if hook and hook.has_method("lab_ready"):
		var t0 := Time.get_ticks_msec()
		RenderingServer.render_loop_enabled = false
		while not hook.lab_ready() and Time.get_ticks_msec() - t0 < 1000 * float(job.get("ready_timeout", 600)): await process_frame
		RenderingServer.render_loop_enabled = true
	if hook and hook.has_method("lab_route") and s.has("route") and not s.has("pos"):
		var line := []
		for i in 21: var q: Vector3 = hook.lab_route(float(s.route) + 3.0 * i).origin; line.append([q.x, q.y, q.z])
		r["path"] = line
	if s.has("exposure_wait"): await create_timer(s.exposure_wait).timeout
	if s.get("camera", "") == "app": await place_camera({"id": s.id, "camera": "app", "after": 0})
	freeze(true)
	for i in int(s.get("still_settle", 12)): await process_frame               # the upscaler builds its history up again after the change of camera
	r["origin"] = hook.lab_origin() if hook and hook.has_method("lab_origin") else [0, 0, 0]
	if hook and hook.has_method("tag"): hook.tag()
	r["geometry"] = dump_geometry(s)
	var base := cam.global_transform; r.frames["track"] = []
	for i in int(s.get("track", 0)):                          # slow, steady travel: history for the picture and the frames in which shimmer is measured
		cam.global_transform = base.translated_local(Vector3(0, 0, -float(s.get("track_step", .03)) * (i + 1))); cam.global_position.y = base.origin.y
		await process_frame; r.frames.track.append(await snap("%s_track%02d.png" % [s.id, i]))
	r["history"] = int(s.get("still_settle", 12)) + int(s.get("track", 0))
	if hook and hook.has_method("quality"): r["quality"] = hook.quality()
	r.frames["still"] = [await snap(s.id + "_still0.png")]
	for i in range(1, int(s.get("still", 0))): await process_frame; r.frames.still.append(await snap("%s_still%d.png" % [s.id, i]))
	base = cam.global_transform; r.frames["drive"] = []
	for i in int(s.get("drive", 0)):
		cam.global_transform = base.translated_local(Vector3(0, 0, -float(s.get("step", .5)) * i)); cam.global_position.y = base.origin.y
		if hook and hook.has_method("lab_frozen_step"): hook.lab_frozen_step(cam)
		await process_frame; r.frames.drive.append(await snap("%s_drive%02d.png" % [s.id, i]))
	cam.global_transform = base; freeze(false); r["sim"] = []
	if s.get("camera", "") == "app" and hook and hook.has_method("go"): main_camera()
	RenderingServer.render_loop_enabled = false
	for i in int(s.get("sim", 0)):
		await process_frame
		if hook and hook.has_method("lab_state"): r.sim.append(hook.lab_state())
	RenderingServer.render_loop_enabled = true
	say("shot " + s.id); return r

func tex_info(t: Texture2D) -> Dictionary: return {} if t == null else {"path": t.resource_path, "w": t.get_width(), "h": t.get_height()}

func mat_info(m: Material) -> Dictionary:
	if m == null: return {"type": "none"}
	var d := {"type": m.get_class(), "path": m.resource_path, "name": m.resource_name}
	if m is BaseMaterial3D:
		d["albedo"] = [m.albedo_color.r, m.albedo_color.g, m.albedo_color.b, m.albedo_color.a]; d["tex"] = tex_info(m.albedo_texture); d["normal"] = m.normal_enabled and m.normal_texture != null; d["rough"] = m.roughness; d["rough_tex"] = m.roughness_texture != null; d["alpha"] = m.transparency; d["cull"] = m.cull_mode
		d["uv_scale"] = [m.uv1_scale.x, m.uv1_scale.y]; d["triplanar"] = m.uv1_triplanar; d["emission"] = m.emission_enabled
	elif m is ShaderMaterial:
		d["shader"] = m.shader.resource_path if m.shader else "MISSING"; var tx := {}
		if m.shader:
			for u in m.shader.get_shader_uniform_list():
				if u.hint_string.contains("Texture"): var v = m.get_shader_parameter(u.name); tx[u.name] = tex_info(v) if v is Texture2D else {}
			d["alpha"] = 1 if m.shader.code.contains("ALPHA") else 0; d["cull"] = 2 if m.shader.code.contains("cull_disabled") else 0
		d["textures"] = tx
	return d

func mesh_id(m: Mesh) -> int:
	if mesh_ids.has(m): return mesh_ids[m]
	var surf := []
	for i in m.get_surface_count():
		if m is ArrayMesh and m.surface_get_primitive_type(i) != Mesh.PRIMITIVE_TRIANGLES: surf.append(null); continue
		var a := m.surface_get_arrays(i); var v: PackedVector3Array = a[Mesh.ARRAY_VERTEX]; var e := {"v": v.size(), "vo": meshes_file.get_position()}
		meshes_file.store_buffer(v.to_byte_array())
		if a[Mesh.ARRAY_INDEX] != null: var ix: PackedInt32Array = a[Mesh.ARRAY_INDEX]; e["i"] = ix.size(); e["io"] = meshes_file.get_position(); meshes_file.store_buffer(ix.to_byte_array())
		if a[Mesh.ARRAY_TEX_UV] != null: e["uo"] = meshes_file.get_position(); meshes_file.store_buffer((a[Mesh.ARRAY_TEX_UV] as PackedVector2Array).to_byte_array())
		surf.append(e)
	mesh_index.append({"id": mesh_index.size(), "name": m.resource_name, "path": m.resource_path, "surfaces": surf}); mesh_ids[m] = mesh_index.size() - 1; return mesh_index.size() - 1

func agent_of(n: Node) -> String:
	while n and n != root:
		if n.is_in_group("agents"): return str(n.name)
		n = n.get_parent()
	return ""

func dump_geometry(s: Dictionary) -> String:
	var radius: float = s.get("radius", 600.0); var c := cam.global_position; var inst := []
	for n in visuals(root):
		var m: Mesh = n.mesh if n is MeshInstance3D else (n.multimesh.mesh if n.multimesh else null)
		if m == null: inst.append({"path": str(n.get_path()), "mesh": -1, "xf": [xf(n.global_transform)]}); continue
		var bb: AABB = n.global_transform * n.get_aabb(); var near := Vector3(clampf(c.x, bb.position.x, bb.end.x), clampf(c.y, bb.position.y, bb.end.y), clampf(c.z, bb.position.z, bb.end.z))
		if near.distance_to(c) > radius: continue
		var dist := bb.get_center().distance_to(c); var shown: bool = not ((n.visibility_range_end > 0 and dist > n.visibility_range_end) or dist < n.visibility_range_begin)
		var x := []
		if n is MeshInstance3D: x.append(xf(n.global_transform))
		else:
			var mm: MultiMesh = n.multimesh; var cnt := mm.visible_instance_count if mm.visible_instance_count >= 0 else mm.instance_count
			for i in cnt:
				var tt: Transform3D = n.global_transform * mm.get_instance_transform(i)
				if tt.origin.distance_to(c) < radius: x.append(xf(tt))
		var ms := []
		for i in m.get_surface_count(): ms.append(mat_info(n.get_active_material(i) if n is MeshInstance3D else (n.material_override if n.material_override else m.surface_get_material(i))))
		inst.append({"path": str(n.get_path()), "agent": agent_of(n), "mesh": mesh_id(m), "xf": x, "mats": ms, "shown": shown, "range": [n.visibility_range_begin, n.visibility_range_end], "layers": n.layers})
	write_json(s.id + "_geometry.json", inst); return s.id + "_geometry.json"
