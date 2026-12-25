extends SceneTree
## cache/venue/build/tunnels -> res://venue/assets/tunnels (materials, meshes). godot --headless --path Runtime/app -s <abs>/pack_tunnels.gd -- <build dir>
const IO := preload("mesh_io.gd")
const OUT := "res://venue/assets/tunnels/"
var mats := {}
func _init() -> void: _run.call_deferred()
func _run() -> void:
	var src: String = OS.get_cmdline_user_args()[0]; var dir := src + "/tunnels/"; DirAccess.make_dir_recursive_absolute(ProjectSettings.globalize_path(OUT))
	var spec: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(dir + "materials.json")); var sh: Shader = load("res://venue/shaders/tunnel.gdshader")
	var macro := IO.texture(src + "/tex/macro.png", OUT + "macro.res", false); var bytes := 0; var tris := {}
	var need := {}
	for f in DirAccess.get_files_at(dir):
		if f.ends_with(".json") and "_" in f:
			for s: Dictionary in JSON.parse_string(FileAccess.get_file_as_string(dir + f)).surfaces: need[s.material] = true
	for n: String in need:
		var m := ShaderMaterial.new(); m.shader = sh; m.set_shader_parameter("macro_t", macro); var k := n.trim_suffix("_OUT"); var g: Variant = spec.glow.get(k)
		if g != null: m.set_shader_parameter("glow", Vector3(g[0][0], g[0][1], g[0][2]) * float(g[1]) * 60.0)
		if k == "ROAD" or spec.surfaces.has(k):
			var o: Dictionary = spec.surfaces.get(k, {"set": "road", "size": [4, 4]}); m.set_shader_parameter("kind", 2 if k == "ROAD" else 0)
			m.set_shader_parameter("a_t", IO.texture(src + "/tex/%s_a.png" % o.set, OUT + o.set + "_a.res", true)); m.set_shader_parameter("d_t", IO.texture(src + "/tex/%s_d.png" % o.set, OUT + o.set + "_d.res", false))
			m.set_shader_parameter("size", Vector2(o.size[0], o.size[1])); m.set_shader_parameter("outdoor", o.get("open", false) or n.ends_with("_OUT"))
			for q: String in ["tint", "warm", "cloud", "splash", "soot", "runs", "damp", "wetrough", "bump", "rust", "metal"]:
				if o.has(q): m.set_shader_parameter(q, float(o[q]))
		elif n.begins_with("TL_Lens_"):
			var l: Dictionary = spec.lens[n.substr(8)]; m.set_shader_parameter("kind", 3); m.set_shader_parameter("glow", Vector3(l.rgb[0], l.rgb[1], l.rgb[2]) * float(l.lens) * 90.0)
		elif spec.solids.has(k):
			var s: Array = spec.solids[k]; m.set_shader_parameter("kind", 1); m.set_shader_parameter("solid", Color(s[0][0], s[0][1], s[0][2]).linear_to_srgb())
			m.set_shader_parameter("rough", float(s[1])); m.set_shader_parameter("metal", float(s[2])); m.set_shader_parameter("dirt", float(s[3])); m.set_shader_parameter("outdoor", k.begins_with("TO_"))
		elif n == "Reflector": m.set_shader_parameter("kind", 1); m.set_shader_parameter("solid", Color(0.85, 0.85, 0.83)); m.set_shader_parameter("rough", 0.25); m.set_shader_parameter("glow", Vector3(6, 6, 5.8))
		elif g != null: m.set_shader_parameter("kind", 1); m.set_shader_parameter("solid", Color(0.2, 0.2, 0.2))
		else: print("no material: ", n); m.set_shader_parameter("kind", 1)
		ResourceSaver.save(m, OUT + n + ".material.res"); m.take_over_path(OUT + n + ".material.res"); mats[n] = m
	for f in DirAccess.get_files_at(dir):
		if not f.ends_with(".json") or f == "materials.json" or (OS.get_cmdline_user_args().size() > 1 and not f.begins_with(OS.get_cmdline_user_args()[1])): continue
		if not "_" in f: DirAccess.copy_absolute(dir + f, ProjectSettings.globalize_path(OUT + f)); continue
		var b := f.get_basename(); var a := IO.read(dir + b); var m := IO.mesh(a, mats, not b.begins_with("sign"))
		ResourceSaver.save(m, OUT + b + ".res", ResourceSaver.FLAG_COMPRESS); bytes += FileAccess.get_file_as_bytes(OUT + b + ".res").size()
		if not b.begins_with("sign"): tris[b] = "%d faces %d surfaces" % [a.values().reduce(func(n: int, x: Array) -> int: return n + x[Mesh.ARRAY_INDEX].size() / 3, 0), a.size()]
	print("packed ", tris.size(), " pieces, meshes ", bytes / 1048576, " MB, materials ", mats.size()); quit()
