extends SceneTree
## Real packed tiles, the app's light rig (street probes, lamps, neon) at the preset the Mac uses and at the Mac's pixels: a cut-out of its 2940 x 1912 picture, 0.67 with FSR 2.
## Shaders of the houses are read from this checkout (set new) or from <set>=<checkout> and put into the packed materials, so no pack is needed to compare two versions.
##   XDG_DATA_HOME=<folder with worlds> Tools/draw --path Runtime/app --resolution 1100x620 -s <abs>/surface_bench.gd -- out=<prefix> views=ocean,collins times=day,low,night sets=old,new old=<checkout>
const VIEW := {
	"sixth": [Vector3(2983.0, 1.70, 123.4), Vector3(-1, 0, 0), 24.0, 5.0, 34.0], "lilac": [Vector3(2983.0, 1.70, 123.4), Vector3(-1, 0, 0), -32.0, 5.0, 34.0],   # car on the drive (x, y, z), heading, looks this many degrees to the right of it, up, zoom angle
	"ocean": [Vector3(3027.4, 1.83, 77.1), Vector3(-0.195, 0, 0.98), 24.0, 5.0, 30.0], "collins": [Vector3(3446.0, 0.95, -2571.0), Vector3(0, 0, 1), 22.0, 6.0, 34.0],
	"brickell": [Vector3(-2984.1, 1.27, 1492.7), Vector3(-0.15, 0, 0.98), 14.0, 9.0, 34.0], "biscayne": [Vector3(-2606.2, 2.39, 169.4), Vector3(0, 0, 1), 16.0, 6.0, 34.0], "wynwood": [Vector3(-3747.4, 4.39, -2934.9), Vector3(0, 0, -1), 20.0, 4.0, 34.0]}
const TEST := "wall|facade|pane|trim|deck_inside|tower_solid|coast|shopglass|wyn_glass|stucco|window|tower_face|vitrine|keystone|mural"
var _flat := {}
## Everything that is not under test gets a plain material and small things leave: the software renderer compiles each program for minutes and holds 30 MB for it.
func _strip(n: Node) -> void:
	var re := RegEx.create_from_string(TEST)
	for m in n.find_children("*", "GeometryInstance3D", true, false):
		var called := String(m.name)
		if called.begins_with("f_") and not called.begins_with("f_lamp") or called.begins_with("post-") or not (m is MeshInstance3D or m is MultiMeshInstance3D): m.free(); continue
		if called.begins_with("f_lamp"): m.layers = P992Light.LAYER_EYE; continue      # as app_rig.gd does: a globe in a probe lights the street a second time (night pictures came out white)
		var me: Mesh = m.mesh if m is MeshInstance3D else m.multimesh.mesh if m.multimesh else null
		if me == null: continue
		if m.cast_shadow == GeometryInstance3D.SHADOW_CASTING_SETTING_SHADOWS_ONLY: continue
		var fix := func(q: Material) -> Material:
			if q == null: return null
			var path: String = q.shader.resource_path if q is ShaderMaterial and q.shader else ""
			if path != "" and re.search(path.get_file()) and not "window_" in path: return null
			var k := "tint"; var c := Color.WHITE; var id := q.resource_name + path
			if "asphalt" in id or "road" in id: k = "road"; c = Color(0.36, 0.36, 0.35)
			elif "grass" in id or "verge" in id: k = "grass"; c = Color(0.33, 0.38, 0.2)
			elif "pave" in id or "plaza" in id or "kerb" in id or "gutter" in id or "concrete" in id: k = "pave"; c = Color(0.62, 0.56, 0.52)
			elif "grime" in id or "paint" in id or "s_shade" in id or "glow" in id or "leaf" in id or "rail_glass" in id or "glass_" in id: k = "none"; c = Color(0, 0, 0, 0)
			if not _flat.has(k):
				var f := StandardMaterial3D.new(); f.albedo_color = c; f.roughness = 0.85; f.vertex_color_use_as_albedo = k == "tint"
				if k == "none": f.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA_SCISSOR; f.alpha_scissor_threshold = 0.5
				_flat[k] = f
			return _flat[k]
		if m.material_override: var g: Material = fix.call(m.material_override); if g: m.material_override = g; continue
		if m is MeshInstance3D: for i in me.get_surface_count(): var g2: Material = fix.call(m.get_active_material(i)); if g2: m.set_surface_override_material(i, g2)
const TIME := {"day": "2026-03-21T10:30", "low": "2026-12-21T16:50", "noon": "2026-03-21T13:20", "night": "2026-12-21T21:40", "wet": "2026-12-21T21:40"}
var a := {"out": "/tmp/s", "views": "ocean", "times": "day", "sets": "new", "old": "", "frames": "3", "scale": "0.67", "reach": "150"}
var here := ""
func _init() -> void: _run.call_deferred()
func _code(root_: String, path: String) -> String:
	var f := path.get_file().get_basename()      # wall_l1_shader, ground_k3_shader, window ...
	var dir := root_.path_join("Runtime/worldgen/godot/shaders"); var lod := 0; var kind := -1
	if f.ends_with("_shader"):
		var parts := f.trim_suffix("_shader").split("_"); var n: Array[String] = []
		for p in parts:
			if p.length() == 2 and p[0] == "l" and p[1].is_valid_int(): lod = int(p[1])
			elif p.length() == 2 and p[0] == "k" and p[1].is_valid_int(): kind = int(p[1])
			else: n.append(p)
		f = "_".join(n)
		var own := root_.path_join("Runtime/places/miami/shaders/%s.gdshader" % f); var file := own if FileAccess.file_exists(own) else dir.path_join(f + ".gdshader")
		if not FileAccess.file_exists(file): return ""
		var s := FileAccess.get_file_as_string(file)
		for i in ["common", "wallfn", "roomfn", "bounce"]: s = s.replace("#include " + i, FileAccess.get_file_as_string(dir.path_join(i + ".inc")))
		var first := s.find("shader_type spatial;") + 20
		return s.substr(0, first) + "\n#define P992_LOD %d\n#define P992_KIND %d\n" % [lod, kind] + s.substr(first)
	return ""
var _made := {}                      # set and path -> shader. New ones beside the packed ones, nothing is compiled over a program in use
var _orig := {}                      # material -> the shader it was packed with
var _skins: Texture2DArray; var _skin0 := {}      # skins=<folder with wall_0_p.png ...>: new wall scans for the set new
func _swap(n: Node, set_: String, root_: String) -> void:
	for m in n.find_children("*", "GeometryInstance3D", true, false):
		var all: Array = [m.material_override]
		var me: Mesh = m.mesh if m is MeshInstance3D else m.multimesh.mesh if m is MultiMeshInstance3D and m.multimesh else null
		if me: for i in me.get_surface_count(): all.append(me.surface_get_material(i))
		if m is MeshInstance3D: for i in m.get_surface_override_material_count(): all.append(m.get_surface_override_material(i))
		for q: Variant in all: if q is ShaderMaterial and q.shader and not _orig.has(q): _orig[q] = q.shader
	for q: ShaderMaterial in _orig:
		var path: String = _orig[q].resource_path; var k := set_ + path
		if not _made.has(k):
			var c := _code(root_, path)
			if c == "" and "/facades/s_" in path:
				for d in ["Runtime/facades/godot/shaders/", "Runtime/facades/godot/neon/"]:
					var w := root_.path_join(d + path.get_file().trim_suffix(".res").trim_prefix("s_") + ".gdshader")
					if FileAccess.file_exists(w): c = _inline(w); break
			if c == "" or not RegEx.create_from_string(TEST).search(path.get_file()): _made[k] = _orig[q]
			else: var sh := Shader.new(); sh.code = c; _made[k] = sh
		if q.shader != _made[k]:      # the parameters belong to the material, but a new program must be told them again
			var keep := {}; for u: Dictionary in (_orig[q] as Shader).get_shader_uniform_list(): keep[u.name] = q.get_shader_parameter(u.name)
			q.shader = _made[k]; for u: String in keep: if keep[u] != null: q.set_shader_parameter(u, keep[u])
			if not _skin0.has(q): _skin0[q] = keep.get("p_t")
			q.set_shader_parameter("p_t", _skins if _skins and set_ == "new" else _skin0[q])
func _inline(f: String) -> String:
	var s := FileAccess.get_file_as_string(f); var re := RegEx.create_from_string("#include \"([^\"]+)\"")
	for m in re.search_all(s): var g := f.get_base_dir().path_join(m.get_string(1).get_file()); g = g if FileAccess.file_exists(g) else f.get_base_dir().get_base_dir().path_join("neon").path_join(m.get_string(1).get_file()); if FileAccess.file_exists(g): s = s.replace(m.get_string(0), FileAccess.get_file_as_string(g))
	return s
## The light meter is off here: while the probes are drawn the eye sees nothing, and it would open the exposure.
## The glare and the air as they were before job surface
func _drawn() -> void:
	if DisplayServer.get_name() == "headless": await process_frame
	else: await RenderingServer.frame_post_draw
func _light(rig: Node3D, old: bool) -> void:
	var e: Environment = rig.env; e.ssr_enabled = a.has("ssr")
	e.ssao_enabled = old      # the app runs without it (presets.gd, bare): the new walls carry their shade themselves; the old picture keeps it
	if rig.night > 0.9: e.ssao_enabled = false      # as speed_plan.gd (dark_plain, dry_ssr) in balanced
	if not "lit_air" in rig: return      # this checkout has only the new glass
	rig.lit_air = not old
	if old: e.glow_blend_mode = Environment.GLOW_BLEND_MODE_MIX; e.glow_bloom = 1.0; e.glow_hdr_threshold = 1.0; e.glow_mix = e.glow_intensity / 3.0; e.glow_intensity = 1.0
	else: e.glow_blend_mode = Environment.GLOW_BLEND_MODE_ADDITIVE; e.glow_bloom = (load("res://light/presets.gd") as GDScript).get_script_constant_map().get("BLOOM", 1.0); e.glow_hdr_threshold = 1.5
	for i in 7: e.set("glow_levels/%d" % (i + 1), ([0.0, 0.6, 0.8, 1.0, 1.0, 0.8, 0.6] if old else [0.0, 1.0, 0.8, 0.62, 0.48, 0.36, 0.0])[i])
## Any other place: name:x:y:z:heading x:heading z:degrees to the right:up:zoom angle[:reach in metres:narrowness of the far cone]
func _view(s: String) -> Array:
	var p := s.split_floats(":"); return [Vector3(p[1], p[2], p[3]), Vector3(p[4], 0, p[5]), p[6], p[7], p[8]] + (Array(p.slice(9, 11)) if p.size() > 10 else [])
func _run() -> void:
	here = (get_script() as Script).resource_path.get_base_dir().get_base_dir().get_base_dir()
	for s in OS.get_cmdline_user_args(): var k := s.trim_prefix("--").split("=", true, 1); a[k[0]] = k[1] if k.size() > 1 else "1"
	var dir := "user://worlds/miami"; var info: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(dir.path_join("world.json")))
	var world := Node3D.new(); var tiles := {}; root.add_child(world); var cam := Camera3D.new(); root.add_child(cam); cam.current = true; cam.near = 0.15; cam.far = 14000.0; cam.keep_aspect = Camera3D.KEEP_WIDTH
	if a.has("skins"):
		var l: Array[Image] = []; var packed: Texture2DArray = load("user://worlds/miami/shared/walls_p.res")
		for i in packed.get_layers():
			var f := "%s/wall_%d_p.png" % [a.skins, i]; var im: Image = Image.load_from_file(f) if FileAccess.file_exists(f) else packed.get_layer_data(i)
			if im.is_compressed(): im.decompress()
			im.convert(Image.FORMAT_RGBA8); im.generate_mipmaps(); l.append(im)
		_skins = Texture2DArray.new(); _skins.create_from_images(l)
	for view: String in a.views.split(","):
		for c in world.get_children(): c.free()
		tiles.clear(); _orig.clear()
		var v: Array = VIEW[view] if VIEW.has(view) else _view(view); var car: Vector3 = v[0]; var way: Vector3 = (v[1] as Vector3).normalized(); var ts := float(info.tile_size)
		var org := Vector3(floorf(car.x / 256.0) * 256.0, 0, floorf(car.z / 256.0) * 256.0); var o64 := PackedFloat64Array([org.x, 0.0, org.z])
		for t: Dictionary in info.tiles:
			var d := Vector2(maxf(maxf(t.x * ts - car.x, car.x - t.x * ts - ts), 0.0), maxf(maxf(t.y * ts - car.z, car.z - t.y * ts - ts), 0.0)).length(); var f := ""
			for l: Dictionary in t.lods: if d <= float(l.max_distance): f = l.file; break
			if f == "" or d > (float(v[5]) if v.size() > 5 else float(a.reach)) and not (d < 1400.0 and (way.rotated(Vector3.UP, -deg_to_rad(float(v[2]))) if v.size() > 5 else way).dot((Vector3((t.x + 0.5) * ts, 0, (t.y + 0.5) * ts) - car).normalized()) > (float(v[6]) if v.size() > 6 else 0.8)): continue
			var n: Node3D = (load(dir.path_join(f)) as PackedScene).instantiate(); n.position = Vector3(t.x * ts, 0, t.y * ts) - org; world.add_child(n); _strip(n)
		print("SURF ", view, " tiles ", world.get_child_count(), " ", Time.get_ticks_msec())
		RenderingServer.global_shader_parameter_set("p992_origin", org)
		var eye := car - org - way * 5.6 + Vector3.UP * 1.75; var right := way.cross(Vector3.UP); var y := deg_to_rad(float(v[2])); var look := (way * cos(y) + right * sin(y)); cam.fov = v[4]; cam.look_at_from_position(eye, eye + look * cos(deg_to_rad(v[3])) + Vector3.UP * sin(deg_to_rad(v[3])))
		var route := PackedFloat64Array()
		for i in 30: var p := car + way * (i + 1) * 10.0; route.append_array([p.x, p.y, p.z])
		for time: String in a.times.split(","):
			var rig: Node3D = SkyRig.new(); root.add_child(rig); Presets.apply("balanced", root, rig, Streamer.new(), "fsr2"); rig.apply_quality("test")      # small cloud maps, or the processor works at the sky alone for minutes; house light is the same
			P992Presets.shadows(rig, 220.0); root.scaling_3d_scale = float(a.scale); root.msaa_3d = Viewport.MSAA_DISABLED; Engine.max_fps = 0
			rig.use_meter = false; rig.probes.ahead = 2; if a.has("probe"): rig.probes.spread = true
			var utc := Time.get_unix_time_from_datetime_string(TIME[time] + ":00") - float(info.utc_offset_hours) * 3600.0; var w: Dictionary = load("res://core/lab.gd").sky_for("clear"); if time == "wet": w.wetness = 0.9
			for i in 12: rig.update(utc, info.lat, info.lon, w, 6.0)
			for set_: String in a.sets.split(","):
				if ("%s_%s_%s" % [view, time, set_]) in String(a.get("skip", "")): continue
				_swap(world, set_, a[set_] if a.has(set_) else here)
				rig.probes.cut(); if rig.probes.get_parent(): rig.probes._last = Vector3.INF
				var n := 0; var t0 := Time.get_ticks_msec(); var most := int(a.frames)
				while n < most or not a.has("noprobes") and not rig.probes.settled() and n < 160:      # noprobes: mirrors show the sky map alone; for walls and shade
					for c in rig.probes.get_children(): if c is ReflectionProbe: c.layers = 1 | 1 << 15
					cam.cull_mask = 0xFFFFF if rig.probes.settled() or n < 2 else 1 << 15      # the probes take their pictures one after another; the eye need not look on
					rig.update(utc, info.lat, info.lon, w, 0.03); rig.travel(car - org, route, o64, 0.4); _light(rig, set_ != "new")
					await _drawn(); n += 1; if n % 8 == 1: print("SURF   ", n, " probes ", rig.probes._live.size(), " ", Time.get_ticks_msec() - t0, " ms")
				cam.cull_mask = 0xFFFFF
				root.scaling_3d_scale = 0.6; await _drawn(); root.scaling_3d_scale = float(a.scale)      # new buffers: otherwise FSR 2 remembers the bare sky of the frames before and leaves dots of it on edges and chips
				for i in 9: rig.update(utc, info.lat, info.lon, w, 0.03); rig.travel(car - org, route, o64, 0.03); _light(rig, set_ != "new"); await _drawn()
				var out := "%s%s_%s_%s.png" % [a.out, view.get_slice(":", 0), time, set_]; var pic := root.get_texture().get_image()
				if pic: pic.save_png(out)
				var from_ := cam.position
				for i in int(a.get("drive", "0")):      # a slow drive, half a metre a picture: what crawls or flickers shows only here
					cam.position += way * 0.45; rig.update(utc, info.lat, info.lon, w, 0.03); await _drawn(); root.get_texture().get_image().save_png(out.replace(".png", "_%02d.png" % i))
				cam.position = from_
				if a.has("why"):
					for q in ["lamps", "probes", "neon", "moon"]:
						var was: Variant = rig.get(q).visible if q != "neon" else rig.neon.most
						if q == "neon": rig.neon.most = 0
						else: rig.get(q).visible = false
						for i in 4: rig.update(utc, info.lat, info.lon, w, 0.03); if q != "moon": rig.travel(car - org, route, o64, 0.03)
						if q != "neon": rig.get(q).visible = false
						await _drawn(); await _drawn(); root.get_texture().get_image().save_png(out.replace(".png", "_no_%s.png" % q))
						if q == "neon": rig.neon.most = was
						else: rig.get(q).visible = was
				print("SURF ", out, " frames ", n, " probes ", rig.probes._live.size(), " settled ", rig.probes.settled(), " night ", snappedf(rig.night, 0.01), " ev ", snappedf(rig.ev, 0.1), " sun ", snappedf(rad_to_deg(asin(rig.sun_dir.y)), 0.1), " exp ", rig.kcd_to_picture(), " ms ", (Time.get_ticks_msec() - t0) / (n + 9), " draws ", RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_DRAW_CALLS_IN_FRAME))
			rig.queue_free(); await process_frame
	quit()
