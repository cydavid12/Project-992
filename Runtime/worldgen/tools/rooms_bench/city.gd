extends SceneTree
## Windows of the REAL packed city in a small slice: only the tiles round the eye, with the window shaders of any checkout put in, so before and after need no new pack.
##   Tools/draw --path Runtime/app --resolution 1280x720 -s <abs>/city.gd -- <world folder> <checkout with the shaders> <out prefix> <shots.json> [reach, metres]
## Shots: [{name, time (local), eye [x, y, z], at [x, y, z], fov, level (0..3: this level only)}], Godot axes. Never writes into the world folder.
const CITY := ["pane", "facade", "wyn_glass"]; const KIT := ["window", "tower_face", "tower_rail", "vitrine"]
var shaders := {}; var seen := {}; var from := ""
func _init() -> void: _run.call_deferred()
func _text(n: String, lod: int) -> String:
	var wg := from + "/Runtime/worldgen/godot/shaders/"; var s := FileAccess.get_file_as_string((from + "/Runtime/places/miami/shaders/" if n == "wyn_glass" else wg) + n + ".gdshader")
	for i in ["common", "wallfn", "roomfn", "bounce"]: s = s.replace("#include " + i, FileAccess.get_file_as_string(wg + i + ".inc"))
	var k := s.find("shader_type spatial;") + 20; return s.substr(0, k) + "\n#define P992_LOD %d\n#define P992_KIND -1\n" % lod + s.substr(k)
func _swap(m: Material) -> void:
	if not m is ShaderMaterial or seen.has(m) or (m as ShaderMaterial).shader == null: return
	seen[m] = true; var p := (m as ShaderMaterial).shader.resource_path.get_file()
	if not shaders.has(p):
		var sh: Shader = null; var n := p.trim_suffix("_shader.res"); var lod := 0
		if p.begins_with("s_") and p.get_basename().substr(2) in KIT: sh = Shader.new(); sh.code = FileAccess.get_file_as_string(from + "/Runtime/facades/godot/shaders/" + p.get_basename().substr(2) + ".gdshader")
		else:
			for l in [1, 2, 3]: if n.ends_with("_l%d" % l): lod = l; n = n.trim_suffix("_l%d" % l)
			if n in CITY: sh = Shader.new(); sh.code = _text(n, lod)
		if sh != null: print("shader ", p, " uniforms ", sh.get_shader_uniform_list().size())
		shaders[p] = sh
	if shaders[p] != null: (m as ShaderMaterial).shader = shaders[p]
func _run() -> void:
	var a := OS.get_cmdline_user_args(); var dir := a[0]; from = a[1]; var reach := float(a[4]) if a.size() > 4 else 230.0
	var info: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(dir.path_join("world.json"))); var ts := float(info.tile_size)
	var world := Node3D.new(); root.add_child(world); var tiles := {}
	var rig := SkyRig.new(); root.add_child(rig); var cam := Camera3D.new(); root.add_child(cam); cam.current = true; cam.near = 0.15; cam.far = 9000.0; cam.keep_aspect = Camera3D.KEEP_WIDTH
	Presets.apply("high", root, rig, Streamer.new(), "taa"); root.scaling_3d_mode = Viewport.SCALING_3D_MODE_BILINEAR; root.scaling_3d_scale = 1.0; root.use_taa = false; root.msaa_3d = Viewport.MSAA_2X
	rig.env.sdfgi_enabled = false; rig.env.volumetric_fog_enabled = false
	for s: Dictionary in JSON.parse_string(FileAccess.get_file_as_string(a[3])):
		var eye := Vector3(s.eye[0], s.eye[1], s.eye[2]); var to := Vector3(s.at[0], s.at[1], s.at[2])
		for k: Dictionary in info.tiles:
			var x := float(k.x) * ts; var z := float(k.y) * ts; var c := Vector2i(int(k.x), int(k.y)); var f := ""
			var d := Vector2(maxf(maxf(x - eye.x, eye.x - x - ts), 0.0), maxf(maxf(z - eye.z, eye.z - z - ts), 0.0)).length()
			if d <= float(s.get("reach", reach)):
				for l: Dictionary in k.lods:
					if s.has("level"):
						if String(l.file).ends_with("lod%d.scn" % int(s.level)): f = l.file
					elif f == "" and d <= float(l.max_distance): f = l.file
			if tiles.has(c) and tiles[c][0] != f: tiles[c][1].free(); tiles.erase(c)
			if f != "" and not tiles.has(c):
				var n: Node3D = (ResourceLoader.load(dir.path_join(f)) as PackedScene).instantiate(); n.position = Vector3(x, 0, z); world.add_child(n); tiles[c] = [f, n]
				for g: Node in n.find_children("*", "GeometryInstance3D", true, false):
					_swap(g.material_override); var me: Mesh = g.mesh if g is MeshInstance3D else g.multimesh.mesh if g is MultiMeshInstance3D and g.multimesh else null
					if me: for i in me.get_surface_count(): _swap(me.surface_get_material(i)); if g is MeshInstance3D: _swap(g.get_surface_override_material(i))
		cam.fov = s.get("fov", 54.0); cam.look_at_from_position(eye, to)
		var utc := Time.get_unix_time_from_datetime_string(String(s.time) + ":00") - float(info.utc_offset_hours) * 3600.0
		for i in 10: rig.update(utc, info.lat, info.lon, {"cloud": 0.3}, 6.0)
		for i in 4: rig.update(utc, info.lat, info.lon, {"cloud": 0.3}, 0.03); await RenderingServer.frame_post_draw
		root.get_texture().get_image().save_png(a[2] + s.name + ".png")
		print(s.name, " tiles ", tiles.size(), " home ", RenderingServer.global_shader_parameter_get("p992_lit_home"), " office ", RenderingServer.global_shader_parameter_get("p992_lit_office"), " night ", RenderingServer.global_shader_parameter_get("p992_night"), " ev ", snappedf(rig.ev, 0.1))
	quit()
