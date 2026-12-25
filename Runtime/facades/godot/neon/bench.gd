extends SceneTree
## Pictures of the test street (bench.py) with the app's sky, night exposure and tone curve.
##   godot --headless --path Runtime/app --script <abs>/bench.gd -- <bench folder> --prepare      then pack.gd -- bench <folder>/src <folder>/worlds
##   Tools/draw --path Runtime/app --script <abs>/bench.gd -- <bench folder> <out prefix> [--wet] [--time=2026-03-21T21:00] [--shots=drive,walk] [--size=1280x720] [--frames=8] [--no-signs-light]
const SHOTS := {      # eye, target, opening angle; x east, y up, z south (the houses stand at x < -10)
	"drive": [Vector3(-2.2, 1.75, -62.0), Vector3(-3.6, 2.5, -20.0), 58.0], "walk": [Vector3(-3.6, 1.65, -14.0), Vector3(-13.0, 4.6, 0.0), 62.0], "across": [Vector3(9.0, 1.7, -14.0), Vector3(-13.0, 6.0, -2.0), 70.0],
	"letters": [Vector3(-3.0, 2.2, 1.0), Vector3(-9.8, 4.4, 0.5), 30.0], "blade": [Vector3(-4.0, 2.0, -42.0), Vector3(-12.0, 8.5, -31.0), 42.0], "low": [Vector3(1.2, 1.1, -26.0), Vector3(-5.0, 1.6, -8.0), 58.0]}
var a: PackedStringArray; var o := {}
func _init() -> void: _run.call_deferred()
func _mesh(st: SurfaceTool, parent: Node, m: Material, at := Vector3.ZERO, yaw := 0.0) -> MeshInstance3D:
	var n := MeshInstance3D.new(); n.mesh = st.commit(); n.material_override = m; n.position = at; n.rotation.y = yaw; parent.add_child(n); return n

func _car(at: Vector3, tone: Color) -> void:      # a plain body in the size of a car: only there to take light
	var side := [Vector2(-2.2, .35), Vector2(-2.25, .8), Vector2(-1.9, 1.0), Vector2(-1.2, 1.08), Vector2(-.5, 1.42), Vector2(.7, 1.42), Vector2(1.5, 1.05), Vector2(2.15, .95), Vector2(2.25, .6), Vector2(2.2, .35)]; var st := SurfaceTool.new(); st.begin(Mesh.PRIMITIVE_TRIANGLES)
	for i in side.size() - 1:
		for k in 8:
			var row := []
			for q: Vector2 in [side[i], side[i + 1]]: for j: int in [k, k + 1]: var u := j / 4.0 - 1.0; var w := 0.9 - 0.22 * maxf(q.y - 0.9, 0.0); row.append(Vector3(signf(u) * pow(absf(u), 0.7) * w, q.y * (1.0 - 0.10 * pow(absf(u), 4.0)), q.x * (1.0 - 0.05 * u * u)))
			for t: int in [0, 1, 2, 1, 3, 2]: st.set_smooth_group(0); st.add_vertex(row[t])
	for s: float in [-1.0, 1.0]:
		for i in range(1, side.size() - 1):
			for q: Vector2 in ([side[0], side[i], side[i + 1]] if s > 0 else [side[0], side[i + 1], side[i]]): st.set_smooth_group(1); st.add_vertex(Vector3(s * (0.9 - 0.22 * maxf(q.y - 0.9, 0.0)), q.y * 0.9, q.x * 0.95))
	st.generate_normals(); var m := ShaderMaterial.new(); m.shader = _shader("bench_car"); m.set_shader_parameter("paint", tone); _mesh(st, root, m, at)

func _shader(n: String) -> Shader:
	var here := (get_script() as Script).resource_path.get_base_dir(); var s := Shader.new(); var c := FileAccess.get_file_as_string(here.path_join(n + ".gdshader")); var inc := here.path_join("neon_light.gdshaderinc")
	s.code = c.replace("#include \"neon_light.gdshaderinc\"", FileAccess.get_file_as_string(inc) if FileAccess.file_exists(inc) else ""); return s

func _prepare(dir: String) -> void:
	for n: String in ["noise_a", "plaster_a", "plaster_n", "grime_a"]:
		var im := Image.load_from_file(dir.path_join("src/bench/%s.png" % n)); im.generate_mipmaps(n == "plaster_n"); ResourceSaver.save(ImageTexture.create_from_image(im), dir.path_join("worlds/bench/shared/%s.res" % n))
	quit()

func _run() -> void:
	a = OS.get_cmdline_user_args(); var dir := a[0]
	for x in a: if x.begins_with("--"): var k := x.trim_prefix("--").split("=", true, 1); o[k[0]] = k[1] if k.size() > 1 else "1"
	if o.has("prepare"): _prepare(dir); return
	var fx := dir.path_join("worlds/bench/facades"); var src := dir.path_join("src/bench"); var size: PackedStringArray = o.get("size", "1280x720").split("x"); var frames := int(o.get("frames", "8"))
	var rig := SkyRig.new(); root.add_child(rig); var cam := Camera3D.new(); root.add_child(cam); cam.current = true; cam.near = 0.15; cam.far = 9000.0; cam.keep_aspect = Camera3D.KEEP_WIDTH
	Presets.apply("high", root, rig, Streamer.new(), "taa"); root.scaling_3d_mode = Viewport.SCALING_3D_MODE_BILINEAR; root.scaling_3d_scale = 1.0; root.use_taa = false; root.msaa_3d = Viewport.MSAA_2X
	DisplayServer.window_set_size(Vector2i(int(size[0]), int(size[1]))); rig.env.sdfgi_enabled = false; rig.env.volumetric_fog_enabled = false; Engine.max_fps = 0
	for f in DirAccess.get_files_at(src):
		if not f.ends_with(".json"): continue
		var i: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(src.path_join(f)))
		if not i.has("origin"): continue
		var n: Node3D = (load(fx.path_join(String(i.id) + "_lod0.scn")) as PackedScene).instantiate(); n.position = Vector3(i.origin[0], i.origin[1], i.origin[2]); n.rotation.y = i.yaw; root.add_child(n)
	var g := MeshInstance3D.new(); var pm := PlaneMesh.new(); pm.size = Vector2(400, 700); g.mesh = pm; var gm := ShaderMaterial.new(); gm.shader = _shader("bench_ground"); gm.set_shader_parameter("noise_t", load(dir.path_join("worlds/bench/shared/noise_a.res"))); g.material_override = gm; root.add_child(g)
	var k := BoxMesh.new(); k.size = Vector3(40, 0.12, 700); var kn := MeshInstance3D.new(); kn.mesh = k; kn.position = Vector3(-5.65 - 20.0, 0.06, 0); kn.material_override = gm; root.add_child(kn)
	for c: Array in [[Vector3(-2.0, 0, -54.0), Color(.62, .66, .70)], [Vector3(-4.6, 0, -30.0), Color(.75, .75, .74)], [Vector3(-4.6, 0, -23.5), Color(.03, .03, .035)], [Vector3(-4.6, 0, -9.0), Color(.45, .03, .02)], [Vector3(-4.6, 0, 6.0), Color(.6, .62, .6)], [Vector3(-4.6, 0, 13.0), Color(.05, .08, .16)]]: _car(c[0], c[1])
	var lit: Array[SpotLight3D] = []
	for i in 7:      # street lamps as on Ocean Drive: warm, about 9 m apart in pairs of rows; only a stand-in for Runtime/light's
		for s: float in [-6.3, 6.5]:
			var l := SpotLight3D.new(); l.position = Vector3(s, 4.6, -70.0 + i * 24.0 + (12.0 if s > 0 else 0.0)); l.rotation.x = -PI / 2.0; l.spot_angle = 72.0; l.spot_range = 16.0; l.spot_attenuation = 2.0; l.light_color = Color(1.0, .72, .42); root.add_child(l); lit.append(l)
	var city: Node = null; var here := (get_script() as Script).resource_path.get_base_dir()
	if FileAccess.file_exists(here.path_join("neon_city.gd")) and not o.has("no-signs-light"):
		city = (load(here.path_join("neon_city.gd")) as GDScript).new(); root.add_child(city); print("neon city ", city.call("open", dir.path_join("worlds/bench")))
	var utc := Time.get_unix_time_from_datetime_string(String(o.get("time", "2026-03-21T21:00")) + ":00") + 4.0 * 3600.0; var wet := 1.0 if o.has("wet") else 0.0
	var w := {"cloud": 0.35 if wet == 0.0 else 0.95, "wetness": wet, "humidity": 0.6}; RenderingServer.global_shader_parameter_set("p992_time", float(o.get("clock", "20.0")))
	for i in 12: rig.update(utc, 25.78, -80.13, w, 6.0)
	for l in lit: l.light_energy = 420.0 * rig.kcd_to_picture() / 1000.0 / PI if not rig.physical else 1.0; if rig.physical: l.light_intensity_lumens = 420.0 * PI
	for s in String(o.get("shots", "drive,walk,across")).split(","):
		cam.fov = SHOTS[s][2]; cam.look_at_from_position(SHOTS[s][0], SHOTS[s][1])
		for i in frames:
			rig.update(utc, 25.78, -80.13, w, 0.03)
			if city: city.call("follow", cam.global_position, -cam.global_basis.z, PackedFloat64Array([0.0, 0.0, 0.0]), rig.night, 0.03)
			await RenderingServer.frame_post_draw
		root.get_texture().get_image().save_jpg(a[1] + s + ".jpg", 0.93); print(s, " ev ", snappedf(rig.ev, 0.1), " night ", snappedf(rig.night, 0.01), " triangles ", RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_PRIMITIVES_IN_FRAME), " draw calls ", RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_DRAW_CALLS_IN_FRAME))
	quit()
