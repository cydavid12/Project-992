extends SceneTree
## Pictures of the street of pave_bench.py from the app's chase camera and from close by, with the materials pack.gd would give it. No city, cars or plants; the lawn and the houses are plain stand-ins.
##   Tools/draw --path Runtime/streets/godot --resolution 1280x720 -s pave_shot.gd -- glb=<abs> pack=<abs cache/streets/pack> out=<abs prefix> [shots=drive,kerb,..] [size=1920x1080] [wet=0..1] [detail=0]
const SHOTS := {   # eye x, y up, z; looks at; field of view (width); sun height, side, energy; night
	"drive": [[135.0, 3.4, 60.0], [134.0, 1.9, 74.0], 62.0, [38.0, -60.0, 2.6], 0.0], "low": [[135.0, 3.4, 60.0], [134.0, 1.9, 74.0], 62.0, [11.0, -35.0, 2.0], 0.0],
	"median": [[133.0, 3.4, 124.0], [128.5, 1.4, 131.0], 62.0, [38.0, -60.0, 2.6], 0.0], "corner": [[134.0, 3.4, 82.0], [143.0, 1.2, 90.5], 62.0, [38.0, -60.0, 2.6], 0.0],
	"kerb": [[137.2, 2.4, 70.0], [140.4, 1.35, 74.0], 50.0, [24.0, -50.0, 2.4], 0.0], "grass": [[132.6, 2.3, 60.0], [130.2, 1.35, 63.0], 50.0, [24.0, -50.0, 2.4], 0.0], "drain": [[137.0, 2.3, 0.0], [140.0, 1.3, 2.6], 50.0, [38.0, -60.0, 2.6], 0.0],
	"night": [[135.0, 3.4, 60.0], [134.0, 1.9, 74.0], 62.0, [0.0, 0.0, 0.0], 1.0]}
func _initialize() -> void:
	var a := {}
	for s in OS.get_cmdline_user_args(): var k := s.split("=", true, 1); a[k[0]] = k[1]
	var z: PackedStringArray = a.get("size", "1280x720").split("x"); var vp := SubViewport.new(); vp.size = Vector2i(int(z[0]), int(z[1])); vp.render_target_update_mode = SubViewport.UPDATE_ALWAYS; vp.msaa_3d = Viewport.MSAA_4X; root.add_child(vp)
	var cfg: Dictionary = JSON.parse_string(FileAccess.get_file_as_string("res://streets/regions.json")).miami; var kit: GDScript = load("res://streets/street_kit.gd"); var new_ := FileAccess.file_exists("res://streets/verge_wg.gdshader"); var mats := {}
	for r: Array in [["asphalt", "road_wg", "road", {}], ["road_concrete", "road_wg", "concrete", {}], ["paint", "paint_wg", "road", {}], ["pavement", "pave_wg", "pave", {"surface": 1}], ["plaza", "pave_wg", "pave", {"surface": 1}], ["kerb", "pave_wg", "pave", {"surface": 0}], ["gutter", "pave_wg", "pave", {"surface": 6 if new_ else 4}], ["verge", "verge_wg", "verge", {}]]:
		if r[0] == "verge" and not new_: continue
		var m := ShaderMaterial.new(); m.shader = load("res://streets/%s.gdshader" % r[1]); var names := m.shader.get_shader_uniform_list().map(func(u: Dictionary) -> String: return u.name)
		for t in ["road_ah", "road_nra", "pave_ah", "pave_nra", "macro_ah", "decal_ah", "decal_nra", "wear"]: if t + ("_tex" if t == "wear" else "") in names: m.set_shader_parameter(t + ("_tex" if t == "wear" else ""), _tex(t, a.pack))
		var p: Dictionary = cfg.get(r[2], {}).duplicate(); p.merge(r[3], true)
		if a.has("reach"): p["tint_reach"] = float(a.reach)
		for k: String in p: if k in names: m.set_shader_parameter(k, kit.conv(k, p[k], m.shader))
		if r[1] == "road_wg": var im := Image.create(4, 4, false, Image.FORMAT_RGBA8); im.fill(Color(.35, .1, 1., 0.)); m.set_shader_parameter("wear_t", ImageTexture.create_from_image(im))
		if r[0] == "paint": m.render_priority = 1
		mats[r[0]] = m
	var g := Shader.new(); g.code = "shader_type spatial; varying vec3 w; float h(vec2 p) { vec3 q = fract(vec3(p.xyx) * .1031); q += dot(q, q.yzx + 33.33); return fract((q.x + q.y) * q.z); } float v(vec2 p) { vec2 i = floor(p), f = fract(p); f = f * f * (3. - 2. * f); return mix(mix(h(i), h(i + vec2(1, 0)), f.x), mix(h(i + vec2(0, 1)), h(i + vec2(1, 1)), f.x), f.y); } void vertex() { w = (MODEL_MATRIX * vec4(VERTEX, 1.)).xyz; } void fragment() { vec2 p = w.xz; float n = .5 * v(p * 47.) + .5 * v(p * vec2(21., 27.)); ALBEDO = mix(vec3(.085, .125, .028), vec3(.19, .165, .072), smoothstep(.45, .85, .75 * v(p * .45) + .5 * v(p * 3.1) - .1)) * (.45 + .9 * n); ROUGHNESS = .92; SPECULAR = .25; }"
	mats["grass"] = ShaderMaterial.new(); mats.grass.shader = g
	if a.has("nature"): mats["grass"] = _lawn(a.nature, a.pack.path_join("../pave_bench/lawn.png").simplify_path())
	var plain := StandardMaterial3D.new(); plain.albedo_color = Color(.72, .69, .63); plain.vertex_color_use_as_albedo = false
	var scene := _street(a.glb, mats, plain); vp.add_child(scene)
	for b: Array in [[157., 9., 100., 20., 16., 90.], [98., 6., 30., 14., 9., 90.], [160., 6., 215., 24., 12., 50.]]:      # houses that shade a part of the pavement
		var h := MeshInstance3D.new(); var bm := BoxMesh.new(); bm.size = Vector3(b[3], b[4], b[5]); h.mesh = bm; h.position = Vector3(b[0], b[1], b[2] - 40.); var sm := StandardMaterial3D.new(); sm.albedo_color = Color(.80, .74, .64); h.material_override = sm; vp.add_child(h)
	for y in range(8, 200, 13): for x: float in [141.2, 114.8]:                                                       # posts: shade across kerb and slabs
		var h := MeshInstance3D.new(); var c := CylinderMesh.new(); c.top_radius = .12; c.bottom_radius = .17; c.height = 7.; h.mesh = c; h.position = Vector3(x, 4.7, y); var sm := StandardMaterial3D.new(); sm.albedo_color = Color(.35, .30, .24); h.material_override = sm; vp.add_child(h)
	var e := Environment.new(); var sky := Sky.new(); var pm := ProceduralSkyMaterial.new(); pm.sky_top_color = Color(.25, .46, .78); pm.sky_horizon_color = Color(.72, .80, .88); pm.ground_horizon_color = Color(.62, .62, .60); pm.ground_bottom_color = Color(.35, .33, .30); sky.sky_material = pm; e.sky = sky; e.background_mode = Environment.BG_SKY
	e.ambient_light_source = Environment.AMBIENT_SOURCE_SKY; e.tonemap_mode = Environment.TONE_MAPPER_AGX; e.ssao_enabled = true; e.ssao_radius = .6; e.ssao_intensity = 2.; var we := WorldEnvironment.new(); we.environment = e; vp.add_child(we)
	var sun := DirectionalLight3D.new(); sun.shadow_enabled = true; sun.directional_shadow_max_distance = 90.; sun.light_angular_distance = .5; vp.add_child(sun); RenderingServer.directional_shadow_atlas_set_size(4096, true); var lamps := []
	for y in range(30, 160, 24): var l := OmniLight3D.new(); l.position = Vector3(138., 8.5, y); l.omni_range = 22.; l.light_color = Color(1., .80, .58); l.light_energy = 14.; l.visible = false; vp.add_child(l); lamps.append(l)
	var wet := float(a.get("wet", "0")); RenderingServer.global_shader_parameter_set("p992_wetness", wet); RenderingServer.global_shader_parameter_set("p992_rain", 1. if wet > .8 else 0.)
	var shots := SHOTS.duplicate(true)
	var cam := Camera3D.new(); cam.keep_aspect = Camera3D.KEEP_WIDTH; cam.near = .1; vp.add_child(cam); cam.current = true
	var todo: Array = Array(a.get("shots", "drive,low,median,corner,kerb,grass,drain,night").split(",")).map(func(s: String) -> Array: return [s, s, a.glb])
	if a.has("town"):          # tiles of the real town, made with wg_ground.py: JSON list of {name, glb, org: [x, z], eye, at, sun: [height, side, energy], fov}
		todo = []; for h: Node in vp.get_children(): if h is MeshInstance3D: h.visible = false
		for t: Dictionary in JSON.parse_string(FileAccess.get_file_as_string(a.town)): shots[t.name] = [t.eye, t.at, t.get("fov", 62.), t.get("sun", [38., -60., 2.6]), 0.]; todo.append([t.name, t.name, t.glb, t.org, float(t.get("wet", 0.))])
	var shown: String = a.glb
	for job: Array in todo:
		var s: String = job[0]
		if job[2] != shown: scene.free(); shown = job[2]; scene = _street(shown, mats, plain); vp.add_child(scene)
		if job.size() > 4: wet = job[4]; RenderingServer.global_shader_parameter_set("p992_wetness", wet); RenderingServer.global_shader_parameter_set("p992_rain", 1. if wet > .8 else 0.)
		mats.grass.set_shader_parameter("has_mask", shown == a.glb)
		if job.size() > 3: scene.position = Vector3(job[3][0], 0, job[3][1])
		var q: Array = shots[s].duplicate(true)
		if s == "drain": var c: PackedStringArray = a.get("drain", "140,60").split(","); q[0][2] = float(c[1]) - 3.; q[1][2] = float(c[1])
		cam.look_at_from_position(Vector3(q[0][0], q[0][1], q[0][2]), Vector3(q[1][0], q[1][1], q[1][2])); cam.fov = q[2]; var n: bool = q[4] > .5
		sun.visible = not n; sun.rotation_degrees = Vector3(-q[3][0], q[3][1], 0); sun.light_energy = q[3][2]; sun.light_color = Color(1., .80, .58) if q[3][0] < 15. else Color(1., .95, .87); pm.energy_multiplier = .03 if n else 1.; e.background_energy_multiplier = 1.
		for l: OmniLight3D in lamps: l.visible = n
		RenderingServer.global_shader_parameter_set("p992_night", q[4])
		RenderingServer.render_loop_enabled = false; await process_frame; await process_frame; RenderingServer.render_loop_enabled = true
		for f in 2: await process_frame
		vp.get_texture().get_image().save_png("%s%s.png" % [a.out, s]); print(s, " saved")
	quit()
func _street(path: String, mats: Dictionary, plain: Material) -> Node3D:
	var d := GLTFDocument.new(); var st := GLTFState.new(); if d.append_from_file(path, st) != OK: printerr("ERROR: no street ", path); quit(1); return Node3D.new()
	var scene: Node3D = d.generate_scene(st); var tri := 0
	for n: MeshInstance3D in scene.find_children("*", "MeshInstance3D", true, false):
		if n.name.begins_with("verge"): n.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		for i in n.mesh.get_surface_count():
			var q: String = n.mesh.surface_get_material(i).resource_name; tri += n.mesh.surface_get_array_index_len(i) / 3; n.set_surface_override_material(i, mats.get(q, plain if n.name.begins_with("houses") or q in ["wall", "barrier", "concrete", "sand", "pool"] else mats.grass))
	print(path.get_file(), " triangles ", tri); return scene
## The lawn the app really shows (rt/nature), from its scans in cache/nature/tex. Without the standing blades.
func _lawn(dir: String, mask: String) -> ShaderMaterial:
	var home := ProjectSettings.globalize_path("res://").path_join("../../nature/godot/shaders"); var c := FileAccess.get_file_as_string(home.path_join("ground.gdshader"))
	for i in ["nature", "ground"]: c = c.replace('#include "%s.gdshaderinc"' % i, FileAccess.get_file_as_string(home.path_join(i + ".gdshaderinc")))
	for q: Array in [["p992_drift", RenderingServer.GLOBAL_VAR_TYPE_VEC2, Vector2.ZERO], ["nature_lod", RenderingServer.GLOBAL_VAR_TYPE_FLOAT, 1.], ["nature_reach", RenderingServer.GLOBAL_VAR_TYPE_FLOAT, 1.]]: RenderingServer.global_shader_parameter_add(q[0], q[1], q[2])
	var m := ShaderMaterial.new(); m.shader = Shader.new(); m.shader.code = c
	for k in ["a", "n"]:
		var L: Array[Image] = []
		for n in ["lawn", "lawn_dry", "soil"]: L.append(Image.create_from_data(1024, 1024, true, Image.FORMAT_RGBA8, FileAccess.get_file_as_bytes("%s/ground_%s_%s.rgba" % [dir, n, k]).slice(12)))
		var t := Texture2DArray.new(); t.create_from_images(L); m.set_shader_parameter("ground_" + k, t)
	for q: Array in [["tiles", Vector3(1.6, 2., 1.8)], ["wear", .6], ["litter", 0.], ["has_mask", true], ["mask", ImageTexture.create_from_image(Image.load_from_file(mask))], ["tile_rect", Vector4(0, 0, 256, 256)]]: m.set_shader_parameter(q[0], q[1])
	return m
var _have := {}
## Straight from the packed scans: no bake needed for a test picture.
func _tex(n: String, dir: String) -> Texture:
	if _have.has(n): return _have[n]
	var kept := dir.path_join("../pave_bench/%s.res" % n).simplify_path(); if FileAccess.file_exists(kept): _have[n] = load(kept); return _have[n]      # decoding the scans takes a minute, once
	var L: Array[Image] = []; var i := 0
	if n == "wear": _have[n] = _img("%s/wear.png" % dir, 1024); ResourceSaver.save(_have[n], kept); return _have[n]
	var c := n.split("_")
	while FileAccess.file_exists("%s/%s_%02d_%s.png" % [dir, c[0], i, c[1]]): L.append(_img("%s/%s_%02d_%s.png" % [dir, c[0], i, c[1]], 1024).get_image()); i += 1
	var t := Texture2DArray.new(); t.create_from_images(L); _have[n] = t; ResourceSaver.save(t, kept); return t
func _img(p: String, size: int) -> ImageTexture:
	var im := Image.load_from_file(p); im.convert(Image.FORMAT_RGBA8)
	if im.get_width() != size: im.resize(size, size, Image.INTERPOLATE_BILINEAR)
	im.generate_mipmaps(); return ImageTexture.create_from_image(im)
