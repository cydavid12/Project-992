extends SceneTree
## Windows of the REAL packed city in a small slice (strip.gd), with the window shaders of any checkout put in: before and after need no new pack.
##   Tools/draw --path Runtime/app -s <abs>/city.gd -- <slice folder> <checkout with the shaders>[,<another>] <out folder>[,<another>] <shots.json> [width]      then grade.py <out folder>
## Shots: [{name, time "e" 20:15, "l" 23:30, "n" noon, eye [x, y, z], at [x, y, z], fov, level (0..3: this level only)}], Godot axes.
## One lamp for the sky, no clouds, no street lamps; all but the windows and walls in one plain material: the app's rig and its shaders need 3 GB. Light in nits / 1.2 / 2^ev, as in the app.
const CITY := ["pane", "facade", "wyn_glass"]; const KIT := ["window", "tower_face", "tower_rail", "vitrine"]
const HOUR := {"e": [0.43, 0.35, 1.0, 1.0, 3.7], "l": [0.22, 0.10, 1.0, 1.0, 3.7], "n": [0.0, 0.25, 1.0, 0.0, 14.0]}      # share home, office, shop, night, ev (Runtime/places/miami/light.json, ocean_night.log)
var shaders := {}; var seen := {}; var trees: PackedStringArray; var from := ""; var put := {}; var plain := StandardMaterial3D.new()
func _init() -> void: _run.call_deferred()
func _text(n: String, lod: int) -> String:
	var wg := from + "/Runtime/worldgen/godot/shaders/"; var s := FileAccess.get_file_as_string((from + "/Runtime/places/miami/shaders/" if n == "wyn_glass" else wg) + n + ".gdshader")
	for i in ["common", "wallfn", "roomfn", "bounce"]: s = s.replace("#include " + i, FileAccess.get_file_as_string(wg + i + ".inc"))
	var k := s.find("shader_type spatial;") + 20; return s.substr(0, k) + "\n#define P992_LOD %d\n#define P992_KIND -1\n" % lod + s.substr(k)
func _swap(m: Material) -> Material:
	if not m is ShaderMaterial or (m as ShaderMaterial).shader == null: return plain
	if seen.has(m.resource_path): return seen[m.resource_path]
	var p := (m as ShaderMaterial).shader.resource_path.get_file()
	if not shaders.has(p):
		var row: Array[Shader] = []; var n := p.trim_suffix("_shader.res"); var lod := 0
		for t in trees:
			from = t
			if p.begins_with("s_") and p.get_basename().substr(2) in KIT: row.append(Shader.new()); row[-1].code = FileAccess.get_file_as_string(from + "/Runtime/facades/godot/shaders/" + p.get_basename().substr(2) + ".gdshader")
			else:
				for l in [1, 2, 3]: if n.ends_with("_l%d" % l): lod = l; n = n.trim_suffix("_l%d" % l)
				if n in CITY: row.append(Shader.new()); row[-1].code = _text(n, lod)
		if row: print("shader ", p, " uniforms ", row[-1].get_shader_uniform_list().size())
		shaders[p] = row
	seen[m.resource_path] = m if shaders[p] else plain
	if shaders[p]: put[m] = shaders[p]
	return seen[m.resource_path]
func _run() -> void:
	var a := OS.get_cmdline_user_args(); var dir := a[0]; trees = a[1].split(","); var wide := int(a[4]) if a.size() > 4 else 1280
	var info: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(dir.path_join("world.json"))); var ts := float(info.tile_size)
	var world := Node3D.new(); root.add_child(world); var tiles := {}; var spare := []; plain.albedo_color = Color(0.72, 0.70, 0.66); plain.roughness = 0.9; plain.vertex_color_use_as_albedo = true
	var cam := Camera3D.new(); root.add_child(cam); cam.current = true; var eye_ := CameraAttributesPhysical.new(); eye_.exposure_aperture = 4.0; eye_.exposure_shutter_speed = 60.0; eye_.frustum_far = 9000.0; cam.attributes = eye_; cam.near = 0.15; cam.far = 9000.0; cam.keep_aspect = Camera3D.KEEP_WIDTH
	root.size = Vector2i(wide, wide * 9 / 16); root.use_hdr_2d = true; root.msaa_3d = Viewport.MSAA_DISABLED; root.positional_shadow_atlas_size = 0
	var env := Environment.new(); var we := WorldEnvironment.new(); we.environment = env; root.add_child(we); env.background_mode = Environment.BG_SKY; env.sky = Sky.new(); var sk := ProceduralSkyMaterial.new(); env.sky.sky_material = sk; env.sky.radiance_size = Sky.RADIANCE_SIZE_128
	env.ambient_light_source = Environment.AMBIENT_SOURCE_SKY; env.tonemap_mode = Environment.TONE_MAPPER_LINEAR; sk.sun_angle_max = 0.0
	var sun := DirectionalLight3D.new(); root.add_child(sun); sun.rotation_degrees = Vector3(-41, 200, 0); sun.light_color = Color(1, 0.95, 0.87); sun.shadow_enabled = false
	for s: Dictionary in JSON.parse_string(FileAccess.get_file_as_string(a[3])):
		var eye := Vector3(s.eye[0], s.eye[1], s.eye[2]); var to := Vector3(s.at[0], s.at[1], s.at[2])
		for k: Dictionary in info.tiles:
			var x := float(k.x) * ts; var z := float(k.y) * ts; var c := Vector2i(int(k.x), int(k.y)); var f := ""
			var d := Vector2(maxf(maxf(x - eye.x, eye.x - x - ts), 0.0), maxf(maxf(z - eye.z, eye.z - z - ts), 0.0)).length()
			for l: Dictionary in k.lods:
				if s.has("level"):
					if String(l.file).ends_with("lod%d.scn" % int(s.level)): f = l.file
				elif f == "" and d <= float(l.max_distance): f = l.file
			if f != "" and not FileAccess.file_exists(dir.path_join(f)): f = ""
			if tiles.has(c) and tiles[c][0] != f: tiles[c][1].free(); tiles.erase(c)
			if f != "" and not tiles.has(c):
				var n: Node3D = (ResourceLoader.load(dir.path_join(f)) as PackedScene).instantiate(); n.position = Vector3(x, 0, z); world.add_child(n); tiles[c] = [f, n]
				for g: Node in n.find_children("*", "GeometryInstance3D", true, false):
					if not g is MeshInstance3D or String(g.name).ends_with("_far") or g.global_position.distance_to(eye) > float(s.get("cut", 1e9)): g.visible = false; continue
					if s.has("level"): g.visibility_range_begin = 0.0; g.visibility_range_end = 0.0
					if g.material_override: g.material_override = _swap(g.material_override); continue
					for i in g.mesh.get_surface_count():
						var m := _swap(g.get_active_material(i)); g.set_surface_override_material(i, m)
						if m == plain: spare.append([g.mesh, i])
				for q: Array in spare: q[0].surface_set_material(q[1], plain)      # lets go of the textures nobody shows here
				spare.clear()
		cam.fov = s.get("fov", 54.0); cam.look_at_from_position(eye, to)
		var h: Array = HOUR[s.time]; var night: float = h[3]
		for kv: Array in [["p992_lit_home", h[0]], ["p992_lit_office", h[1]], ["p992_lit_shop", h[2]], ["p992_night", night], ["p992_once", 1.0], ["p992_time", 40.0]]: RenderingServer.global_shader_parameter_set(kv[0], kv[1])
		sk.sky_top_color = Color(0.30, 0.28, 0.27) if night > 0.5 else Color(0.16, 0.32, 0.66); sk.sky_horizon_color = Color(0.75, 0.55, 0.40) if night > 0.5 else Color(0.62, 0.72, 0.84); sk.ground_bottom_color = Color(0.30, 0.22, 0.15); sk.ground_horizon_color = Color(0.45, 0.38, 0.30)
		var norm := 1.0 / (1.2 * pow(2.0, h[4])); env.background_intensity = 1.0 / norm; sk.energy_multiplier = (3.0 if night > 0.5 else 6000.0) * norm;      # the sky exposes itself, as in light_rig.gd
		sun.visible = night < 0.5; sun.light_intensity_lux = 80000.0; eye_.exposure_sensitivity = 100.0 * 16.0 * 60.0 / pow(2.0, h[4])      # everything in nits
		for k in trees.size():
			for m: ShaderMaterial in put: m.shader = put[m][k]
			for i in 3: await RenderingServer.frame_post_draw
			var g := root.get_texture().get_image(); g.convert(Image.FORMAT_RGBAF); g.save_exr(a[2].split(",")[k].path_join(s.name + ("_day" if night < 0.5 else "") + ".exr")); print(s.name, " ", k, " tiles ", tiles.size(), " materials ", put.size())
	quit()
